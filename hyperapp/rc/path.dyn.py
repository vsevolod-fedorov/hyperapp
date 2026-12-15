from dataclasses import dataclass

from . import htypes


@dataclass(frozen=True)
class Path:
    project: str
    path: tuple[str]

    @classmethod
    def from_piece(cls, piece):
        return cls(piece.project, piece.path)

    def __str__(self):
        path_str = "/".join(self.path)
        return f"{self.project}:{path_str}"

    @property
    def location(self):
        return (self.project, self.path)

    @property
    def module_resource_name(self):
        return (*self.location, f'{self.path[-1]}.module')

    @property
    def piece(self):
        return htypes.path.path(
            project=self.project,
            path=self.path,
            )
