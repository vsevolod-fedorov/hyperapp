import inspect

from . import htypes
from .services import (
    mosaic,
    pyobj_creg,
    )
from .code.constructor import Constructor
from .code.marker_utils import check_is_function, check_method_decorator_order
from .code.path import Path
from .code.resource_name import NamedRoot
from .data import service_object_adapter


class ServiceConstructor(Constructor):

    @classmethod
    def from_piece(cls, piece):
        return cls(Path.from_piece(piece.path), piece.name)

    def __init__(self, path, name):
        super().__init__(path, f'service:{name}')
        self.name = name

    @property
    def piece(self):
        return htypes.service_constructor.service(self.path.piece, self.name)

    @property
    def service_type(self):
        # The loader restores module_name from the file stem, not the project or directory.
        return htypes.builtin.record_mt(self.path.path[-1], self.name, None, ())

    def implementation(self, module):
        attr = htypes.builtin.attribute(mosaic.put(module), self.name)
        actor = htypes.system.service_actor(mosaic.put(attr), (mosaic.put(service_object_adapter),))
        return attr, actor

    def resource_roots(self, module):
        attr, actor = self.implementation(module)
        service_type = self.service_type
        service = pyobj_creg.animate(service_type)()
        return (
            attr, service_type,
            NamedRoot(f'{self.name}.service', service),
            NamedRoot(f'{self.name}.service-actor', actor),
            )


def service_marker(*args, path, collector, **kw):
    def declare(fn):
        check_method_decorator_order(fn)
        function = check_is_function(fn)
        if not inspect.isfunction(function) or '.' in function.__qualname__:
            raise ValueError(f"{path}: @mark.service requires a free function: {function.__qualname__}")
        if (inspect.iscoroutinefunction(function) or inspect.isasyncgenfunction(function)
                or inspect.isgeneratorfunction(function) or inspect.signature(function).parameters):
            raise ValueError(
                f"{path}: @mark.service requires a synchronous zero-argument non-generator function:"
                f" {function.__name__}")
        collector.declare(ServiceConstructor(path, function.__name__), fn)
        return fn

    if kw or len(args) > 1:
        raise ValueError(f"{path}: @mark.service does not support options")
    return declare(*args) if args else declare


# RC generates record definitions for service types. Loaded types keep their own names.
def service_type_resource_name(piece, name_of):
    return f'{piece.name}.service.t'
