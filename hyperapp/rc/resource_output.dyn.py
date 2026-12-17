import logging

from hyperapp.boot.resource.resource_module import RESOURCES_EXT

from .services import mosaic
from .code.target.state import TargetState

log = logging.getLogger(__name__)


AUTO_GEN_LINE = '# Automatically generated file. Do not edit.'


def resource_file(path):
    return (*path[:-1], path[-1] + RESOURCES_EXT)


def is_generated(data):
    first_line = data.partition(b'\n')[0].removesuffix(b'\r')
    return first_line == AUTO_GEN_LINE.encode()


def build_resource_tree(resource_namer, dump_resource_module, projects, resources, project_tgts):
    # All placements must be known before naming the first file.
    roots = {}
    for project in project_tgts:
        roots.update(_project_roots(project))
    namer = resource_namer(projects, resources, roots)

    output = {}
    dependencies = {}  # Project target -> projects whose generated files its output references.
    for project in project_tgts:
        if not project.compiled_modules or project.state != TargetState.RESOLVED:
            continue
        tree = {}
        deps = set()
        try:
            for tgt in project.compiled_modules:
                path = resource_file(tgt.path.path)
                tree[path] = _dump_resource_file(dump_resource_module, projects, namer, roots, tgt, deps)
        except Exception as x:
            project.output_failed(x)
            continue
        output[project.project_name] = tree
        dependencies[project] = deps
    _propagate_output_failures(output, dependencies)
    return output


def _project_roots(project):
    if project.state == TargetState.RESOLVED:
        try:
            return {tgt.path.location: tgt.build_resource_roots() for tgt in project.compiled_modules}
        except Exception as x:
            project.output_failed(x)
    # Discard partial constructor contributions, but reserve completed modules:
    # copying one to an importer would make the loader look for its source there.
    return {
        tgt.path.location: (tgt.result,)
        for tgt in project.compiled_modules if tgt.state == TargetState.RESOLVED
        }


def _dump_resource_file(dump_resource_module, projects, namer, roots, tgt, deps):
    location = tgt.path.location
    module_imports = tgt.module_imports
    definitions = namer.name_location(location)

    # Track only references the dumper writes. The namer can visit an equal
    # piece in a different project while finding the local definitions.
    def name_of(piece, import_name):
        provider = module_imports.get(import_name)
        if provider and provider.location not in roots:
            return provider.module_resource_name
        name = namer.name_of(piece, provider.location if provider else location)
        project, path, _ = name
        if project != tgt.path.project and (project, path) in roots:
            deps.add(project)
        return name

    for name, piece in sorted(definitions.items()):
        log.info("Named %s:%s: %s %s", tgt.path, name, mosaic.put(piece), piece)
    text = dump_resource_module(projects, location, definitions, name_of)
    return f'{AUTO_GEN_LINE}\n\n{text}'.encode()


# Check a whole round against the same available files so the diagnostic
# doesn't depend on whether a provider was visited before its consumer.
def _propagate_output_failures(output, dependencies):
    while True:
        available = set(output)
        for project, deps in dependencies.items():
            if project.project_name in available and (missing := deps - available):
                project.output_failed(RuntimeError(f"Unavailable generated resources from {sorted(missing)}"))
                del output[project.project_name]
        if len(output) == len(available):
            return
