from .htypes import StructuredType


class HException(Exception):
    pass


_exception_template = """\
from hyperapp.boot.htypes.exception import HException


class {typename}(HException):
    '{typename}({arg_list})'

    __slots__ = ()

    _fields = {field_names!r}

    def __init__(self, {arg_list_with_comma} _t):
{field_defs}

    def __str__(self):
        return {str_fmt}

    def __repr__(self):
        return {repr_fmt}

    def __iter__(self):
        return iter(({attr_list}))

    def __eq__(self, rhs):
        if not isinstance(rhs, HException):
            return NotImplemented
        return self._t == rhs._t and tuple(self) == tuple(rhs)

    def __hash__(self):
        return hash((self._t, {attr_list}))

    def __getitem__(self, idx):
        return ({attr_list})[idx]

    def _asdict(self):
        'Return a new dict which maps field names to their values.'
        return dict(zip(self._fields, self))
"""


class ExceptionTypeMixin(StructuredType):

    _class_template = _exception_template
    # BaseException coerces args to a tuple; self is the initializer receiver.
    _reserved_fields = ('args', 'self')

    def _field_defs(self, names):
        return '\n'.join(f'        self.{name} = {name}' for name in names)
