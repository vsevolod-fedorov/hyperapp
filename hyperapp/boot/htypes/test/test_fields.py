from uuid import uuid4

import pytest

from hyperapp.boot.htypes import TException, TRecord, tInt, tString


@pytest.mark.parametrize('kind', [TRecord, TException])
def test_field_type_errors(kind):
    t = kind(str(uuid4()), 'item', {'number': tInt})
    with pytest.raises(RuntimeError, match='number: expected int'):
        t('wrong')
    with pytest.raises(RuntimeError, match='number: expected int'):
        t(number='wrong')


@pytest.mark.parametrize('kind', [TRecord, TException])
def test_declared_field_order(kind):
    base = kind(str(uuid4()), 'base', {'key': tInt})
    middle = kind(str(uuid4()), 'middle', base=base)
    derived = kind(str(uuid4()), 'derived', {'value': tString, 'count': tInt}, middle)

    assert base.declared_fields == {'key': tInt}
    assert middle.declared_fields == {}
    assert list(derived.declared_fields.items()) == [('value', tString), ('count', tInt)]
    assert list(derived.fields) == ['key', 'value', 'count']
    assert derived(1, 'a', 2)._asdict() == {'key': 1, 'value': 'a', 'count': 2}
