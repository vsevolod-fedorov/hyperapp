from . import htypes
from .services import mosaic
from .code.ctr_collector import COLLECTOR_REF
from .code.path import Path
from .code.probe import ProbeBase, real_fn
from .code.constructor import Constructor


class TestConstructor(Constructor):

    @classmethod
    def from_piece(cls, piece):
        return cls(Path.from_piece(piece.path), piece.key, piece.value)

    def __init__(self, path, key, value):
        super().__init__(path, key)
        self.value = value

    @property
    def piece(self):
        return htypes.test_constructors.constructor(self.path.piece, self.key, self.value)

    # The test marker's return value names an optional base type. multiple_roots
    # reuses a base to check that a shared dependency is emitted only once.
    # root_collision gives only one of two same-named records a base so the
    # records are distinct and their names collide.
    def resource_roots(self, module):
        if not self.key.startswith('root:'):
            return
        attr = module
        for name in self.key.removeprefix('root:').split('.'):
            attr = htypes.builtin.attribute(mosaic.put(attr), name)
        yield attr
        base = None
        if self.value:
            base = mosaic.put(htypes.builtin.record_mt(module.module_name, self.value, None, ()))
        yield htypes.builtin.record_mt(module.module_name, attr.attr_name, base, ())


class TestConstructorProbe(ProbeBase):

    kind = 'call'

    def __call__(self, *args, **kw):
        result = self._fn(*args, **kw)
        ctr = TestConstructor(self.path, f'{self.kind}:{real_fn(self).__qualname__}', str(result))
        self.context.invite(COLLECTOR_REF).add_constructor(ctr, self)
        self.state['calls'] = self.state.get('calls', 0) + 1
        return result


class RootProbe(TestConstructorProbe):

    kind = 'root'


def root_marker(fn, path):
    return RootProbe(path, fn)


def constructor_marker(fn, path, collector):
    probe = TestConstructorProbe(path, fn)
    collector.declare(TestConstructor(path, f'declare:{real_fn(fn).__qualname__}', 'declared'), fn)
    return probe
