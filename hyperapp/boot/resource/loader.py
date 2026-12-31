import logging
from collections import namedtuple
from dataclasses import dataclass

from ..htypes.python_module import python_module_t
from .workspace import BUILTIN_PROJECT_NAME
from .source import DataSource, TextSource
from .resource_module import ResourceModuleLoader
from .type_module import TypeModuleLoader
from .builtin_service import builtin_service_name_to_piece

log = logging.getLogger(__name__)


_builtin_type_path = ('type',)
_builtin_service_path = ('service',)


ResourceName = tuple[str, tuple[str, ...], str]  # Global project, module path, local key.


@dataclass(frozen=True)
class LoadedDefinition:
    value: object  # Decoded YAML value, with reference spellings still in its fields.
    # Only references in the value, not its type header or source filenames.
    # Keep distinct spellings even when aliases resolve to the same resource.
    references: dict[str, ResourceName]


@dataclass(frozen=True)
class LoadedResources:
    resources: dict[ResourceName, object]
    sources: dict  # Piece -> (project name, path, source).
    # Equal pieces can come from different definitions. Follow references
    # by the defining resource's name, never by reversing sources.
    definitions: dict[ResourceName, LoadedDefinition]


class _Project:

    def __init__(self, name, project, path_to_bytes):
        self.local_name = project.local_name
        self.path_to_bytes = path_to_bytes
        self.aliases = project.implicit_aliases(name) | project.imports


def _name_to_builtin_type_piece(pyobj_creg, name_to_type):
    return {
        (BUILTIN_PROJECT_NAME, _builtin_type_path, name): pyobj_creg.actor_to_piece(t)
        for name, t in name_to_type.items()
        }


def _name_to_builtin_service_piece(builtin_name_to_service):
    return {
        (BUILTIN_PROJECT_NAME, _builtin_service_path, name): builtin_service_name_to_piece(name)
        for name in builtin_name_to_service
        }


def _split_path(path):
    assert type(path) is str
    if path == '':
        return ()
    else:
        return tuple(path.split('/'))


class MissingResourceInput(RuntimeError):

    def __init__(self, ctx, project, local_project, path, name=None):
        # Callers identify the missing module or source file by its global path,
        # but diagnostics use the project alias visible to the referrer.
        self.project = project
        self.path = path
        self.name = name
        self.referrer = repr(ctx)
        self.reference = f"{local_project}:{'/'.join(path)}"
        if name is not None:
            self.reference += f":{name}"
        super().__init__(f"{self.referrer}: Missing: {self.reference}")


class _Context:

    @classmethod
    def from_name_tuple(cls, loader, name_tuple):
        project_name, path, _ = name_tuple
        return cls(loader, project_name, path)

    def __init__(self, loader, project_name, path):
        self._loader = loader
        self._project_name = project_name
        self._path = path
        self._project = loader._projects[project_name]
        self.definition = None

    def __repr__(self):
        return f"@{self._project_name}:{'/'.join(self._path)}"

    def __str__(self):
        return f"{self._project_name}: {'/'.join(self._path)}"

    @property
    def project_name(self):
        return self._project_name

    @property
    def path(self):
        return self._path

    def resource_type(self, name):
        resource_t = self._loader._pyobj_creg.animate(self.resolve_name(name))
        return self._loader._resource_type_producer(resource_t)

    def resolve_value(self, resource_type, value):
        self.definition = LoadedDefinition(value, {})
        return resource_type.resolve(value, self)

    def resolve_to_ref(self, name):
        key = self._qualified_name(self._resolve_parts(name.split(':'), description=name))
        # A content ref cannot distinguish two equal pieces selected by different names.
        self.definition.references[name] = key
        return self._loader._mosaic.put(self._loader._resolve(key))

    def resolve_to_ref_opt(self, name):
        if name is None:
            return None
        return self.resolve_to_ref(name)

    def resolve_name(self, name):
        parts = name.split(':')
        return self.resolve(self._resolve_parts(parts, description=name))

    def resolve(self, local_name_tuple):
        return self._loader._resolve(self._qualified_name(local_name_tuple))

    def _qualified_name(self, local_name_tuple):
        local_project, path, resource = local_name_tuple
        project = self._resolve_project(local_project)
        key = (project, path, resource)
        if not self._loader._has_name(key):
            raise MissingResourceInput(self, project, local_project, path, resource)
        return key

    def _resolve_project(self, local_project_name):
        try:
            return self._project.aliases[local_project_name]
        except KeyError:
            raise RuntimeError(f"{self!r}: Project not imported: {local_project_name!r}")

    def find_nearest_module(self, sub_path, name):
        definitions = self._loader._name_tuple_to_definition
        idx = len(self._path)
        while idx > 0:
            idx -= 1
            path = (*self._path[:idx], *sub_path)
            if (self._project_name, path, name) in definitions:
                return (self._project.local_name, path)
        if len(sub_path) > 1:
            alias, path = sub_path[0], sub_path[1:]
            project_name = self._project.aliases[alias]
            if (project_name, path, name) in definitions:
                return (alias, path)
        raise KeyError(sub_path)

    def _resolve_parts(self, parts, description):
        if len(parts) > 3:
            raise RuntimeError(f"{self}: Malformed name: More than two colons: {description!r}")
        if len(parts) == 1:
            # No colons, module-local name.
            return (self._project.local_name, self._path, parts[0])
        if len(parts) == 2:
            # 1 colon, project-local relative name.
            rel_path = _split_path(parts[0])
            path = (*self._path[:-1], *rel_path)
            return (self._project.local_name, path, parts[1])
        if len(parts) == 3:  # 2 colons.
            path = _split_path(parts[1])
            if parts[0]:  # Full name.
                return (parts[0], path, parts[2])
            else:  # Project-local absolute name.
                return (self._project.local_name, path, parts[2])

    def _get_bytes(self, full_name):
        parts = full_name.split(':')
        local_project_name, path, _ = self._resolve_parts((*parts, ''), description=full_name)
        project_name = self._resolve_project(local_project_name)
        try:
            data = self._loader._projects[project_name].path_to_bytes[path]
        except KeyError as x:
            raise MissingResourceInput(self, project_name, local_project_name, path) from x
        return (data, project_name, path)

    def get_bytes(self, full_name):
        data, project_name, path = self._get_bytes(full_name)
        sources = {
            data: (project_name, path, DataSource(data))
            }
        return (data, project_name, path, sources)

    def get_text(self, full_name):
        data, project_name, path = self._get_bytes(full_name)
        text = data.decode()
        sources = {
            text: (project_name, path, TextSource(text))
            }
        return (text, project_name, path, sources)


class _ResourceLoader:

    _LoaderRec = namedtuple('_LoaderRec', 'loader file_path')

    def __init__(self, pyobj_creg, mosaic, builtin_name_to_type, builtin_name_to_service, resource_type_producer, projects):
        self._pyobj_creg = pyobj_creg
        self._mosaic = mosaic
        self._builtin_name_to_type = builtin_name_to_type
        self._resource_type_producer = resource_type_producer
        self._projects = projects  # project_name -> _Project
        self._project_and_path_to_loader = {}  # (project_name, path) -> _LoaderRec
        self._name_tuple_to_definition = {}
        self._name_tuple_to_piece = {
            **_name_to_builtin_type_piece(pyobj_creg, builtin_name_to_type),
            **_name_to_builtin_service_piece(builtin_name_to_service),
            }
        self._piece_to_source = {}  # piece -> (project_name, path, source)
        self._loaded_definitions = {}

    def load(self):
        for project_name, project in self._projects.items():
            for file_path in project.path_to_bytes:
                self._discover_loader(project_name, file_path)
        for (project_name, path), rec in self._project_and_path_to_loader.items():
            self._load_definitions(project_name, path, rec)
        for name_tuple in self._name_tuple_to_definition:
            self._resolve(name_tuple)
        # Builtins included, so every loaded piece can be named back, like types of resources.
        return LoadedResources(self._name_tuple_to_piece, self._piece_to_source, self._loaded_definitions)

    def _has_name(self, key):
        # Builtins have pieces but no definitions; forward references may have only definitions.
        return key in self._name_tuple_to_piece or key in self._name_tuple_to_definition

    _loaders = {
        ResourceModuleLoader(),
        TypeModuleLoader(),
        }

    def _discover_loader(self, project_name, file_path):
        for loader in self._loaders:
            if not loader.applicable(file_path):
                continue
            path = loader.file_path_to_path(project_name, file_path)
            self._project_and_path_to_loader[project_name, path] = self._LoaderRec(
                loader=loader,
                file_path=file_path,
                )

    def _resolve(self, name_tuple):
        try:
            return self._name_tuple_to_piece[name_tuple]
        except KeyError:
            pass
        definition = self._name_tuple_to_definition[name_tuple]
        ctx = _Context.from_name_tuple(self, name_tuple)
        piece, sources = definition.resolve(ctx)
        if ctx.definition is not None:
            self._loaded_definitions[name_tuple] = ctx.definition
        self._name_tuple_to_piece[name_tuple] = piece
        self._piece_to_source.update(sources)
        return piece

    def _load_definitions(self, project_name, path, rec):
        source_path = '/'.join(rec.file_path)
        bytes = self._projects[project_name].path_to_bytes[rec.file_path]
        ctx = _Context(self, project_name, path)
        for name, definition in rec.loader.load_definitions(
                self._pyobj_creg, self._mosaic, self._builtin_name_to_type, ctx, bytes, source_path):
            self._name_tuple_to_definition[(project_name, path, name)] = definition


# Retain only YAML definitions. Their references belong to the value, not its type header.
def load_resources(pyobj_creg, mosaic, builtin_name_to_type, builtin_name_to_service, resource_type_producer,
                   projects, project_to_tree):
    loader_projects = {
        name: _Project(name, proj, project_to_tree[name])
        for name, proj in projects.items()
        }
    loader = _ResourceLoader(
        pyobj_creg, mosaic, builtin_name_to_type, builtin_name_to_service, resource_type_producer, loader_projects)
    return loader.load()


def add_source_paths(projects, sources, source_path):
    for piece in sources:
        if not isinstance(piece, python_module_t):
            continue
        project_name, path, src = sources[piece.source]
        project_path = projects[project_name].path
        full_path = project_path.joinpath(*path)
        source_path[piece] = full_path
