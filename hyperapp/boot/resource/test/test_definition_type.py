from uuid import uuid4

import pytest

from hyperapp.boot.htypes import TList, TOptional, tString
from hyperapp.boot.htypes.nominal import TException, TRecord, builtin_record, ref_t
from hyperapp.boot.resource.definition_type import resource_definition_type


@pytest.mark.parametrize('kind', [TRecord, TException])
def test_empty_projection(kind):
    identity = '8fae8637-15f8-4c7a-9532-6404f3af928b'
    source = kind(identity, 'widget')
    definition = resource_definition_type(source)
    copy = resource_definition_type(kind(identity, 'widget'))
    assert definition.identity == f'resource_def:{identity}'
    assert resource_definition_type(definition) is definition
    assert definition.name == 'widget_def'
    assert definition == copy
    assert definition() == copy()
    assert definition() != source()
    assert definition != resource_definition_type(kind(str(uuid4()), 'widget'))
    assert definition != builtin_record('widget_def', {})
    assert definition != kind(str(uuid4()), 'widget_def')
    assert type(definition()).__qualname__ == f'widget_def_resource_def:{identity}'
    assert type(definition()).__name__ == type(copy()).__name__ == 'widget_def_e32d'
    assert type(definition()) is not type(copy())


def test_projection_preserves_ancestry_and_nested_references():
    base = TRecord(str(uuid4()), 'base', {'link': TOptional(ref_t)})
    leaf = TRecord(str(uuid4()), 'leaf', {'links': TList(ref_t)}, base)
    outer = TRecord(str(uuid4()), 'outer', {'items': TList(TOptional(leaf)), 'single': leaf}, base)

    definition = resource_definition_type(outer)
    nested = definition.fields['single']
    assert nested is definition.fields['items'].element_t.base_t
    assert nested == resource_definition_type(leaf)
    assert nested.base is definition.base
    assert nested.base == resource_definition_type(base)
    assert issubclass(nested, definition.base)
    assert not issubclass(nested, base)
    assert nested.declared_fields == {'links': TList(tString)}
    assert nested.base.declared_fields == {'link': TOptional(tString)}
    assert list(definition.fields) == ['link', 'items', 'single']
    value = nested('root', ('a', 'b'))
    assert definition(None, (value, None), value).single == value
