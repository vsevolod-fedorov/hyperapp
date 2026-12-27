from hashlib import sha256

from .exception import ExceptionTypeMixin
from .htypes import Type, tBinary, tString
from .record import RecordTypeMixin, RefFormat


# Colons distinguish internal identities such as builtin:ref from declarations.
def validate_declared_identity(value):
    if not isinstance(value, str) or not value or ':' in value:
        raise ValueError(f'Invalid declaration identity: {value!r}')
    return value


# Records and exceptions are nominal: equality depends on kind and identity,
# so matching names and fields alone don't make two types equal.
class NominalType(Type):

    def __init__(self, identity, name, fields=None, base=None, *, label=None):
        super().__init__(name)
        if not name or not name.isidentifier():
            raise ValueError(f'Invalid type name: {name!r}')
        if base is not None and (not isinstance(base, NominalType) or base._kind != self._kind):
            raise TypeError(f'Invalid base for {name}: {base!r}')
        self._init_fields(fields, base)
        self._identity_key = (self._kind, identity)
        self._label = label or f'{name}_{sha256(identity.encode()).hexdigest()[:4]}'
        self._value_class = self._make_value_class(self._label)
        self._value_class.__qualname__ = f'{name}_{identity}'

    @property
    def identity(self):
        return self._identity_key[1]

    @property
    def is_reserved(self):
        return ':' in self.identity

    def __str__(self):
        return self._label

    def __repr__(self):
        return f'{self.name}<{self.identity}>'

    def __hash__(self):
        return hash(self._identity_key)

    def __eq__(self, other):
        return isinstance(other, NominalType) and self._identity_key == other._identity_key

    def __lt__(self, other):
        if not isinstance(other, NominalType):
            return NotImplemented
        return self._identity_key < other._identity_key

    def __subclasscheck__(self, cls):
        while isinstance(cls, NominalType):
            if cls == self:
                return True
            cls = cls.base
        return False

    def __instancecheck__(self, value):
        return issubclass(getattr(value, '_t', None), self)

    def _str_fmt(self):
        return self._repr_fmt()

    def _repr_fmt(self):
        fields = ', '.join(f'{name}=%r' for name in self.fields)
        return f'"{self._label}({fields})" % tuple(self)'


class TRecord(RecordTypeMixin, NominalType):
    _kind = 'record'


class TException(ExceptionTypeMixin, NominalType):
    _kind = 'exception'


class TRef(RefFormat, TRecord):
    pass


def builtin_record(symbol, fields):
    return TRecord(f'builtin:{symbol}', symbol, fields, label=symbol)


ref_t = TRef('builtin:ref', 'ref', {
    'hash_algorithm': tString,
    'hash': tBinary,
    }, label='ref')
