from .htypes import ModuleNamedType, StructuredType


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

_repr_template = '{name}=%r'


class ExceptionTypeMixin(StructuredType):

    _class_template = _exception_template
    # BaseException coerces args to a tuple; self is the initializer receiver.
    _reserved_fields = ('args', 'self')

    def _field_defs(self, names):
        return '\n'.join(f'        self.{name} = {name}' for name in names)


class TException(ExceptionTypeMixin, ModuleNamedType):

    def __init__(self, module_name, name, fields=None, base=None):
        assert name
        assert base is None or isinstance(base, TException), repr(base)
        super().__init__(module_name, name)
        self._init_fields(fields, base)
        self._value_class = self._make_value_class(name)
        self._eq_key = (self._name, *self.fields.items())

    def __str__(self):
        return f'TException({self.name!r})'

    def __repr__(self):
        fields = ', '.join("%s: %r" % (name, t) for name, t in self.fields.items())
        return f"{self.module_name}.{self.name}({fields or ('(no fields)')})"

    def _str_fmt(self):
        return self._repr_fmt()

    def _repr_fmt(self):
        fields_format = ', '.join(
            _repr_template.format(name=name)
            for name in self.fields
            )
        return f'self.__class__.__name__ + "({fields_format})" % tuple(self)'

    def __hash__(self):
        return hash(self._eq_key)

    def __eq__(self, rhs):
        return (rhs is self
                or (isinstance(rhs, TException) and rhs._eq_key == self._eq_key))

    def __subclasscheck__(self, cls):
        ## print('__subclasscheck__', self, cls)
        if cls is self:
            return True
        if not isinstance(cls, TException):
            return False
        return issubclass(cls.base, self)

    def __instancecheck__(self, rec):
        ## print '__instancecheck__', self, rec
        return issubclass(getattr(rec, '_t', None), self)
