import codecs
import itertools
from functools import cached_property

from .htypes import BUILTIN_MODULE_NAME, ModuleNamedType, RecordBase, StructuredType, tString, tBinary


def ref_repr(ref):
    if ref is None:
        return 'none'
    if ref.hash_algorithm == 'phony':
        return '%s:%s' % (ref.hash_algorithm, ref.hash.decode())
    else:
        hash_hex = codecs.encode(ref.hash[:4], 'hex').decode()
        return '%s:%s' % (ref.hash_algorithm, hash_hex)


def ref_str(ref):
    if ref is None:
        return 'none'
    if ref.hash_algorithm == 'phony':
        return '%s:%s' % (ref.hash_algorithm, ref.hash.decode())
    else:
        hash_hex = codecs.encode(ref.hash, 'hex').decode()
        return '%s:%s' % (ref.hash_algorithm, hash_hex)


# This is copied and adjusted namedtuple implementation from collections module.

# We want record instances have '_t' member, excluded from _asdict() results.
# namedtuple from collections forbids members started from underscores.

_record_template = """\
from builtins import property as _property, tuple as _tuple
from operator import itemgetter as _itemgetter

from hyperapp.boot.htypes.record import RecordBase, ref_repr


class {typename}(RecordBase):
    '{typename}({arg_list})'

    __slots__ = ()

    _fields = {field_names!r}

    def __new__(_cls, {arg_list_with_comma} _t):
        'Create new instance of {typename}({arg_list})'
        return _tuple.__new__(_cls, ({arg_list_with_comma} _t,))

    @classmethod
    def _make(cls, _t, iterable, new=tuple.__new__, len=len):
        'Make a new {typename} object from a sequence or iterable'
        result = new(cls, (*iterable, _t))
        if len(result) != {num_fields:d} + 1:
            raise TypeError('Expected {num_fields:d} arguments, got %d' % len(result))
        return result

    def _replace(_self, **kwds):
        'Return a new {typename} object replacing specified fields with new values'
        result = _self._make(_self._t, map(kwds.pop, {field_names!r}, _self))
        if kwds:
            raise ValueError('Got unexpected field names: %r' % list(kwds))
        return result

    def __str__(self):
        return {str_fmt}

    def __repr__(self):
        'Return a nicely formatted representation string'
        return {repr_fmt}

    def __lt__(self, rhs):
        if type(rhs) is self.__class__ or isinstance(rhs, RecordBase):
            return self[:-1] < rhs[:-1]
        else:
            return self[:-1] < tuple((rhs,))

    def __iter__(self):
        return iter(({attr_list}))

    def _asdict(self):
        'Return a new dict which maps field names to their values.'
        return dict(zip(self._fields, self[:-1]))

    def __getnewargs__(self):
        'Return self as a plain tuple.  Used by copy and pickle.'
        return tuple((*self, self._t))

{field_defs}
"""

_repr_template = '{name}=%r'


class RecordTypeMixin(StructuredType):

    _class_template = _record_template

    def _field_defs(self, names):
        return '\n'.join(
            f'    {name} = _property(_itemgetter({index}))'
            for index, name in enumerate(names))

    def make_default_value(self):
        kw = {
            name: t.make_default_value()
            for name, t in self.fields.items()
            }
        return self(**kw)


class TRecord(RecordTypeMixin, ModuleNamedType):

    _used_type_names = {}  # type name -> module_name

    def __init__(self, module_name, name, fields=None, base=None):
        assert module_name
        assert name
        assert base is None or isinstance(base, TRecord), repr(base)
        super().__init__(module_name, name)
        self._init_fields(fields, base)
        self._eq_key = (self._module_name, self._name, *self.fields.items())
        self._hash = hash(self._eq_key)

    def __str__(self):
        return f'{self.module_name}.{self.name}'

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
        return f'"{self.module_name}.{self.name}({fields_format})" % self[:-1]'

    def __hash__(self):
        return self._hash

    def __eq__(self, rhs):
        return (rhs is self
                or (isinstance(rhs, TRecord) and rhs._eq_key == self._eq_key))

    def __lt__(self, rhs):
        return self._eq_key < rhs._eq_key

    def __subclasscheck__(self, cls):
        ## print('__subclasscheck__', self, cls)
        if cls is self:
            return True
        if not isinstance(cls, TRecord):
            return False
        return issubclass(cls.base, self)

    def __instancecheck__(self, rec):
        ## print '__instancecheck__', self, rec
        return issubclass(getattr(rec, '_t', None), self)

    @cached_property
    def _value_class(self):
        type_name = f'{self._module_name}_{self._name}'
        for idx in itertools.count(1):
            try:
                _used_module_name = self._used_type_names[type_name]
            except KeyError:
                break
            type_name = f'{self._module_name}_{self._name}_{idx}'
        self._used_type_names[type_name] = self._module_name
        return self._make_value_class(type_name)


class RefFormat:

    def _repr_fmt(self):
        return 'f"ref({ref_repr(self)})"'

    def _str_fmt(self):
        return 'f"{ref_repr(self)}"'


class TRef(RefFormat, TRecord):
    pass


def builtin_record(symbol, fields):
    return TRecord(BUILTIN_MODULE_NAME, symbol, fields)


hash_t = tBinary

ref_t = TRef(BUILTIN_MODULE_NAME, 'ref', {
    'hash_algorithm': tString,
    'hash': hash_t,
    })
