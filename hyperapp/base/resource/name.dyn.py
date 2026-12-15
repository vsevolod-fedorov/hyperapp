from .services import (
    web,
    )


def resource_name_creg(config, system_code_registry_factory):
    return system_code_registry_factory('resource_name_creg', config)


# known_names: (project, path, name) -> loaded piece.
class ResourceNamer:

    def __init__(self, resource_name_creg, pick_refs, projects, known_names, roots):
        self._resource_name_creg = resource_name_creg
        self._pick_refs = pick_refs
        self._projects = projects  # project name -> workspace project
        self._roots = roots  # (project, path) -> pieces explicitly requested in that file
        self._known = {}  # project -> piece -> (project, path, name) from a loaded file
        self._locations = {}  # project -> piece -> first explicit root location (project, path)
        self._derived = {}  # ((project, path), piece) -> (project, path, derived name)
        for name, piece in sorted(known_names.items()):
            if name[:2] not in roots:
                self._known.setdefault(name[0], {}).setdefault(piece, name)
        for location, pieces in sorted(roots.items()):
            for piece in pieces:
                self._locations.setdefault(location[0], {}).setdefault(piece, location)

    def _visible(self, project):
        yield project
        yield 'builtin'
        yield from sorted(set(self._projects[project].imports.values()))

    # A root always belongs at its requested location. For other references prefer
    # an existing name in the nearest visible project, then its first explicit root.
    def name_of(self, piece, location):
        if piece not in self._roots[location]:
            for project in self._visible(location[0]):
                known = self._known.get(project, {}).get(piece)
                if known:
                    return known
                owner = self._locations.get(project, {}).get(piece)
                if owner:
                    location = owner
                    break

        return self._derived_name(piece, location)

    # A foreign root's derived name depends on names visible to its owner.
    def _derived_name(self, piece, location):
        key = (location, piece)
        if key not in self._derived:
            def child_name(child):
                return self.name_of(child, location)[2]
            name = self._resource_name_creg.animate(piece, child_name)
            self._derived[key] = (*location, name)
        return self._derived[key]

    # Only definitions belong in the file. References (including types) are
    # looked up individually by the dumper, without copying the loaded registry.
    def name_location(self, location):
        definitions = {}

        def visit(piece):
            project, path, name = self.name_of(piece, location)
            if (project, path) != location:
                return
            if name in definitions:
                other = definitions[name]
                if other == piece:
                    return
                raise RuntimeError(
                    f"Name {project}:{'/'.join(path)}:{name} is derived for two pieces:"
                    f" {other!r} and {piece!r}")
            definitions[name] = piece
            # Traverse all children, even those not needed to derive the name.
            for ref in self._pick_refs(piece):
                visit(web.summon(ref))

        for root in self._roots[location]:
            visit(root)
        return definitions
