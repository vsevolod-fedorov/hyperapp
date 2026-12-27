import logging

import yaml

from ..htypes import exception_mt, record_mt
from .source import ResourceModuleSource


log = logging.getLogger(__name__)


RESOURCES_EXT = '.resources.yaml'


class InvalidModuleName(ValueError):
    pass


def resource_module_path(project_name, file_path, ext):
    name = file_path[-1].removesuffix(ext)
    if name.endswith('.t'):
        raise InvalidModuleName(
            f"{project_name}:{'/'.join(file_path)}: The .t suffix is reserved for type modules (.types)")
    return (*file_path[:-1], name)


# Colons distinguish internal identities such as builtin:ref from declarations.
def validate_declared_identity(value):
    if not isinstance(value, str) or not value or ':' in value:
        raise ValueError(f'Invalid declaration identity: {value!r}')
    return value


class _Definition:

    def __init__(self, name, type_name, value):
        self._name = name
        self._type_name = type_name
        self._value = value

    def resolve(self, ctx):
        # A file sorted by resource name can put a service before its own type.
        # Look up the type only after every definition has been registered.
        resource_type = ctx.resource_type(self._type_name)
        try:
            # record_def_mt does not yet include uuid, so decoding silently
            # drops it. Validate supplied identities before decoding.
            if resource_type.resource_t in (record_mt, exception_mt) and 'uuid' in self._value:
                validate_declared_identity(self._value['uuid'])
            definition = resource_type.from_dict(self._value)
        except Exception as x:
            raise RuntimeError(f"{ctx!r}: Error resolving definition {self._name}: {x}") from x
        piece, type_sources = ctx.resolve_value(resource_type, definition)
        sources = {
            **type_sources,
            piece: (ctx.project_name, ctx.path, ResourceModuleSource(self._name)),
            }
        return (piece, sources)


def _load_yaml(bytes, source_path):
    loader = yaml.SafeLoader(bytes)
    loader.name = source_path
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


class ResourceModuleLoader:

    def applicable(self, file_path):
        return file_path[-1].endswith(RESOURCES_EXT)

    def file_path_to_path(self, project_name, file_path):
        return resource_module_path(project_name, file_path, RESOURCES_EXT)

    def load_definitions(self, pyobj_creg, mosaic, builtin_name_to_type, ctx, bytes, source_path):
        data = _load_yaml(bytes, source_path)
        for name, contents in data.get('definitions', {}).items():
            log.debug("%s: Load %r: %s", ctx, name, contents)
            try:
                definition = _Definition(name, contents['type'], contents['value'])
            except KeyError as x:
                raise RuntimeError(f"{ctx!r}: definition {name!r} has no {x.args[0]!r} attribute") from x
            yield (name, definition)
