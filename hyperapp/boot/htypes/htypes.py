import datetime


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

    def _init_fields(self, fields, base):
        fields = fields or {}
        assert all(isinstance(k, str) and isinstance(v, Type) for k, v in fields.items())
        self.base = base
        self.fields = fields if base is None else {**base.fields, **fields}

    @property
    def declared_fields(self):
        if self.base is None:
            return self.fields
        inherited = self.base.fields
        return {name: t for name, t in self.fields.items() if name not in inherited}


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
