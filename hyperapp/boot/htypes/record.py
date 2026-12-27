import codecs

from .htypes import RecordBase, StructuredType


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


class RefFormat:

    def _repr_fmt(self):
        return 'f"ref({ref_repr(self)})"'

    def _str_fmt(self):
        return 'f"{ref_repr(self)}"'
