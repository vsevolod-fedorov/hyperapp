from pathlib import Path

import yaml
from pydantic.dataclasses import dataclass as pydantic_dataclass, Field

BUILTIN_PROJECT_NAME = 'builtin'


class WorkspaceError(Exception):
    pass


@pydantic_dataclass
class Project:
    path: Path
    local_name: str
    imports: dict[str, str] = Field(default_factory=dict)

    def implicit_aliases(self, name):
        return {'': name, self.local_name: name, BUILTIN_PROJECT_NAME: BUILTIN_PROJECT_NAME}


@pydantic_dataclass
class Workspace:
    projects: dict[str, Project]

    def __post_init__(self):
        for name, project in self.projects.items():
            if BUILTIN_PROJECT_NAME in (name, project.local_name):
                raise WorkspaceError(f"Project {name!r}: 'builtin' is reserved for builtin resources")
            # Boot paths use global names; resource references use aliases, even ones unused by Python.
            for project_name in (name, *project.imports.values()):
                if ':' in project_name:
                    raise WorkspaceError(f"Project {name!r}: Project name {project_name!r} cannot contain ':'")
            for alias in (project.local_name, *project.imports):
                if ':' in alias:
                    raise WorkspaceError(f"Project {name!r}: Project alias {alias!r} cannot contain ':'")
            # A generated reference must select the same project as the import that produced it.
            for alias, provider in project.implicit_aliases(name).items():
                imported = project.imports.get(alias)
                if imported is not None and imported != provider:
                    raise WorkspaceError(
                        f"Project {name!r}: Ambiguous project alias {alias!r}: {provider!r} and {imported!r}")

    @classmethod
    def from_yaml_file(cls, path):
        data = yaml.safe_load(path.read_text())
        self = cls(**data)
        base_dir = path.parent
        for project in self.projects.values():
            project.path = base_dir / project.path
        return self

    @classmethod
    def from_simple_dict(cls, dir, name_to_path):
        imports = {}
        projects = {}
        for name, path in name_to_path.items():
            projects[name] = Project(dir / path, name, imports)
            imports[name] = name
        return cls(projects)

    def load_file_tree(self):
        return {
            name: load_file_tree(project.path)
            for name, project
            in self.projects.items()
            }


# Returns dict: parts tuple -> bytes
def load_file_tree(dir):
    path_to_bytes = {}
    for path in dir.rglob('*'):
        if path.is_dir():
            continue
        if path.suffix == '.pyc':
            continue
        rel_path = path.relative_to(dir)
        if 'test' in rel_path.parts:
            continue  # Skip pytest subdirectories.
        path_to_bytes[tuple(rel_path.parts)] = path.read_bytes()
    return path_to_bytes
