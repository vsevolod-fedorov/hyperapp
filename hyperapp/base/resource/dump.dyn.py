import yaml

from .services import (
    deduce_t,
    pyobj_creg,
    resource_type_producer,
    web,
    )


def _path_str(path):
    return '/'.join(path)


# Make shortest reference string to a name from resource file at location, as resource loader resolves it.
def _name_ref(projects, location, name_tuple):
    project_name, path = location
    target_project_name, target_path, name = name_tuple
    if target_project_name == 'builtin':
        return f'builtin:{_path_str(target_path)}:{name}'
    if target_project_name != project_name:
        imports = projects[project_name].imports
        try:
            local_name = next(local for local, global_name in imports.items() if global_name == target_project_name)
        except StopIteration:
            raise RuntimeError(
                f"{project_name}:{_path_str(path)}: Project {target_project_name!r} is not imported, but referred:"
                f" {target_project_name}:{_path_str(target_path)}:{name}")
        return f'{local_name}:{_path_str(target_path)}:{name}'
    if target_path == path:
        return name
    dir = path[:-1]
    if target_path[:len(dir)] == dir:
        # Relative to the directory of the resource file.
        return f'{_path_str(target_path[len(dir):])}:{name}'
    return f':{_path_str(target_path)}:{name}'


def _definition(projects, location, name_of, piece):

    def resolver(ref, *, import_name=None):
        return _name_ref(projects, location, name_of(web.summon(ref), import_name))

    t = deduce_t(piece)
    resource_type = resource_type_producer(t)
    definition = resource_type.reverse_resolve(piece, resolver, None)
    type_name = name_of(pyobj_creg.actor_to_piece(t), None)
    return {
        'type': _name_ref(projects, location, type_name),
        'value': resource_type.to_dict(definition),
        }


# definitions: local name -> piece. name_of(piece, import_name) returns the
# qualified name of a reference, with the binding for a Python import if any.
def dump_resource_module(projects, location, definitions, name_of):
    blocks = []
    for name, piece in sorted(definitions.items()):
        data = {name: _definition(projects, location, name_of, piece)}
        text = yaml.dump(data, sort_keys=False)
        blocks.append(''.join(f'  {line}' for line in text.splitlines(keepends=True)))
    # Blank lines between definitions, like in manually written files.
    return 'definitions:\n\n' + '\n'.join(blocks)
