from uuid import uuid4

import pytest

from hyperapp.boot.htypes import (
    tString,
    tInt,
    tBool,
    TOptional,
    TList,
    TRecord,
    ref_t,
    )
from hyperapp.boot.htypes.meta_type import add_types_to_pyobj_creg_cache, register_builtin_mt
from hyperapp.boot.register_coders import register_coders


pytest_plugins = [
    'hyperapp.boot.test.services',
    ]


@pytest.fixture
def init(mosaic, web, pyobj_creg, builtin_name_to_type):
    pyobj_creg.init(mosaic, web)
    add_types_to_pyobj_creg_cache(pyobj_creg, builtin_name_to_type)
    register_builtin_mt(mosaic, pyobj_creg)
    register_coders()


def test_instantiate():
    t = TRecord(str(uuid4()), 'test_record', {
        'some_str': tString,
        'some_int': tInt,
        })
    rec_1 = t(some_str='foo', some_int=123)
    assert rec_1.some_str == 'foo'
    assert rec_1.some_int == 123
    assert rec_1[0] == 'foo'
    assert rec_1[1] == 123
    assert list(rec_1) == ['foo', 123]
    assert rec_1._asdict() == {
        'some_str': 'foo',
        'some_int': 123,
        }
    assert repr(rec_1) == f"{t}(some_str='foo', some_int=123)"
    assert rec_1._replace(some_int=456) == t(some_str='foo', some_int=456)

    rec_2 = t('foo', 123)
    assert rec_1 == rec_2
    # should omit '_t' member


def test_instantiate_empty():
    t = TRecord(str(uuid4()), 'test_record', {})
    rec_1 = t()
    assert list(rec_1) == []
    assert rec_1._asdict() == {}
    assert repr(rec_1) == f"{t}()"

    rec_2 = t()
    assert rec_1 == rec_2


def test_record_repr():
    t = TRecord(str(uuid4()), 'test', {
        'field_1': tString,
        'field_2': tInt,
        })
    assert repr(t('abc', 123)) == f"{t}(field_1='abc', field_2=123)"


def test_empty_record_repr():
    empty_t = TRecord(str(uuid4()), 'empty')
    assert repr(empty_t()) == f"{empty_t}()"


def test_ref_str():
    ref = ref_t('test_algorithm', b'3U')
    assert str(ref) == 'test_algorithm:3355'


def test_ref_repr():
    ref = ref_t('test_algorithm', b'3U')
    assert repr(ref) == 'ref(test_algorithm:3355)'


def test_is_instance_primitives():
    t = TRecord(str(uuid4()), 'test_record', {
        'str_field': tString,
        'int_field': tInt,
        })
    assert isinstance(t('abc', 123), t)


def test_is_instance_ref_opt():
    t = TRecord(str(uuid4()), 'test_record', {
        'str_field': tString,
        'ref_field': TOptional(ref_t),
        })
    assert isinstance(t('abc', None), t)


def test_is_instance_list():
    element_t = TRecord(str(uuid4()), 'test_element', {
        'str_field': tString,
        'ref_field': TOptional(ref_t),
        })
    t = TRecord(str(uuid4()), 'test_record', {
        'element_list': TList(element_t),
        })
    element = element_t('abc', None)
    value = t(element_list=(element,))
    assert isinstance(value, t)


def test_record_is_not_a_list():
    item = TRecord(str(uuid4()), 'item', {'number': tInt})(3)
    items = TList(tInt)
    box = TRecord(str(uuid4()), 'box', {'items': items})

    assert not isinstance(item, items)
    with pytest.raises(RuntimeError, match='items: expected int list'):
        box(item)


def test_is_instance_base_list():
    element_t = TRecord(str(uuid4()), 'test_element', {
        'str_field': tString,
        'ref_field': TOptional(ref_t),
        })
    base_t = TRecord(str(uuid4()), 'test_base', {
        'element_list': TList(element_t),
        })
    t = TRecord(str(uuid4()), 'test_record', base=base_t)
    element = element_t('abc', None)
    value = t(element_list=(element,))
    assert isinstance(value, t)


def test_comparison_with_ref_field(mosaic, init):
    simple_t = TRecord(str(uuid4()), 'simple', {})
    complex_t = TRecord(str(uuid4()), 'complex', {
        'some_ref': ref_t,
        })
    simple = simple_t()
    complex = complex_t(some_ref=mosaic.put(123))
    simple < complex  # Should not raise TypeError


def test_comparison_with_ref_field_reverse(mosaic, init):
    simple_t = TRecord(str(uuid4()), 'simple', {})
    complex_t = TRecord(str(uuid4()), 'complex', {
        'some_ref': ref_t,
        })
    simple = simple_t()
    complex = complex_t(some_ref=mosaic.put(123))
    complex < simple  # Should not raise TypeError


def test_comparison_with_str_field():
    simple_t = TRecord(str(uuid4()), 'simple', {})
    complex_t = TRecord(str(uuid4()), 'complex', {
        'some_str': tString,
        })
    simple = simple_t()
    complex = complex_t(some_str='Some string')
    simple < complex  # Should not raise TypeError


def test_comparison_with_inner_rec():
    simple_t = TRecord(str(uuid4()), 'simple', {})
    inner_t = TRecord(str(uuid4()), 'inner', {
        'some_int': tInt,
        })
    complex_t = TRecord(str(uuid4()), 'complex', {
        'some_rec': inner_t,
        })
    simple = simple_t()
    complex = complex_t(some_rec=inner_t(some_int=123))
    simple < complex  # Should not raise TypeError


def test_comparison_with_int():
    record_t = TRecord(str(uuid4()), 'some_rec', {})
    rec = record_t()
    rec < 123  # Should not raise TypeError


def test_default_value():
    t = TRecord(str(uuid4()), 'sample', {
        'some_str': tString,
        'some_int': tInt,
        'some_bool': tBool,
        'some_int_opt': TOptional(tInt),
        'some_int_list': TList(tInt),
        })
    value = t.make_default_value()
    assert value == t(
        some_str='',
        some_int=0,
        some_bool=False,
        some_int_opt=None,
        some_int_list=(),
        )
