import datetime
from keyword import iskeyword


BUILTIN_MODULE_NAME = 'builtin'


class TypeError(Exception): pass


def join_path(*args):
    return '.'.join([_f for _f in args if _f])


class Type:

    def __init__(self, name):
        assert name is None or type(name) is str, repr(name)
        self._name = name

    @property
    def name(self):
        return self._name

    def make_default_value(self):
        raise NotImplementedError(self.__class__)

    def __instancecheck__(self, value):
        raise NotImplementedError(self.__class__)


class ModuleNamedType(Type):

    def __init__(self, module_name, name):
        super().__init__(name)
        assert module_name is None or type(module_name) is str, repr(module_name)
        self._module_name = module_name

    @property
    def module_name(self):
        return self._module_name

    @property
    def full_name(self):
        return f'{self.module_name}.{self.name}'


# Derived records and exceptions never redeclare inherited fields, so
# the base's field names suffice to recover the declaration in order.
# Callers treat input and returned field dictionaries as read-only after
# construction: the value class and cached keys depend on this layout.
class StructuredType:

    _reserved_fields = ()

    def _init_fields(self, fields, base):
        fields = fields or {}
        for name, t in fields.items():
            if not name.isidentifier() or iskeyword(name) or name.startswith('_') or name in self._reserved_fields:
                raise ValueError(f'Invalid field name for {self.name}: {name!r}')
            assert isinstance(t, Type), repr(t)
        self.base = base
        self.fields = fields if base is None else {**base.fields, **fields}

    @property
    def declared_fields(self):
        if self.base is None:
            return self.fields
        inherited = self.base.fields
        return {name: t for name, t in self.fields.items() if name not in inherited}

    def __call__(self, /, *args, **kw):
        for (name, t), value in zip(self.fields.items(), args):
            if not isinstance(value, t):
                raise RuntimeError(f"{name}: expected {t}, but got: {value!r}")
        for name, value in kw.items():
            if name not in self.fields:
                raise RuntimeError(f"Unexpected field for {self.name}: {name}")
            t = self.fields[name]
            if not isinstance(value, t):
                raise RuntimeError(f"{name}: expected {t}, but got: {value!r}")
        return self._value_class(*args, _t=self, **kw)

    def _make_value_class(self, label):
        if not label.isidentifier() or iskeyword(label):
            raise ValueError(f'Invalid value class name: {label!r}')
        names = tuple(self.fields)
        source = self._class_template.format(
            typename=label,
            field_names=names,
            num_fields=len(names),
            arg_list=', '.join(names),
            arg_list_with_comma=''.join(f'{name}, ' for name in names),
            attr_list=''.join(f'self.{name}, ' for name in names),
            str_fmt=self._str_fmt(),
            repr_fmt=self._repr_fmt(),
            field_defs=self._field_defs((*names, '_t')),
            )
        namespace = {'__name__': type(self).__module__}
        exec(source, namespace)
        return namespace[label]


class TPrimitive(ModuleNamedType):

    # type - defined in children.

    def __repr__(self):
        return '%s' % self.get_type().__name__

    def __hash__(self):
        return hash(('primitive', self._name))

    def __eq__(self, rhs):
        return rhs is self or isinstance(rhs, TPrimitive) and rhs._name == self._name

    def __instancecheck__(self, value):
        return isinstance(value, self.get_type())

    def __call__(self, value):
        return self.type(value)

    def get_type(self):
        return self.type

    def make_default_value(self):
        return self.type()


class TNone(TPrimitive):
    type = type(None)

class TString(TPrimitive):
    type = str

class TBinary(TPrimitive):
    type = bytes

class TInt(TPrimitive):
    type = int

class TBool(TPrimitive):
    type = bool

class TDateTime(TPrimitive):
    type = datetime.datetime


tNone = TNone(BUILTIN_MODULE_NAME, 'none')
tString = TString(BUILTIN_MODULE_NAME, 'string')
tBinary = TBinary(BUILTIN_MODULE_NAME, 'binary')
tInt = TInt(BUILTIN_MODULE_NAME, 'int')
tBool = TBool(BUILTIN_MODULE_NAME, 'bool')
tDateTime = TDateTime(BUILTIN_MODULE_NAME, 'datetime')


class TOptional(ModuleNamedType):

    def __init__(self, base_t, module_name=None, name=None):
        assert isinstance(base_t, Type), repr(base_t)
        super().__init__(module_name, name)
        self.base_t = base_t

    def __str__(self):
        return '%s opt' % self.base_t

    def __repr__(self):
        return '%r opt' % self.base_t

    def __hash__(self):
        return hash(('optional', self.base_t))

    def __eq__(self, rhs):
        return rhs is self or isinstance(rhs, TOptional) and rhs.base_t == self.base_t

    def __instancecheck__(self, value):
        return value is None or isinstance(value, self.base_t)

    def make_default_value(self):
        return None


class RecordBase(tuple):
    pass


class TList(ModuleNamedType):

    def __init__(self, element_t, module_name=None, name=None):
        assert isinstance(element_t, Type), repr(element_t)
        super().__init__(module_name, name)
        self.element_t = element_t

    def __str__(self):
        return '%s list' % self.element_t

    def __repr__(self):
        return '%r list' % self.element_t

    def __hash__(self):
        return hash(('list', self.element_t))

    def __eq__(self, rhs):
        return rhs is self or isinstance(rhs, TList) and rhs.element_t == self.element_t

    def __instancecheck__(self, value):
        # A record's tuple length counts its hidden type, but iteration omits it.
        return (isinstance(value, (list, tuple)) and not isinstance(value, RecordBase)
                and all(isinstance(item, self.element_t) for item in value))

    def make_default_value(self):
        return ()
