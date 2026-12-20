import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from textwrap import dedent
from threading import Barrier
from uuid import uuid4

import pytest

from hyperapp.boot.boot import boot_services
from hyperapp.boot.htypes import TList, TOptional, tInt, tString
from hyperapp.boot.htypes.declared import TException, TRecord, builtin_record, ref_t
from hyperapp.boot.htypes.deduce_value_type import is_record


WIDGET = '8fae8637-15f8-4c7a-9532-6404f3af928b'
COLLISION = '186b12f8-e33e-42ce-b437-3fa6efd74caa'


@pytest.mark.parametrize('kind', [TRecord, TException])
def test_independent_registries(kind):
    base_id = str(uuid4())
    middle_id = str(uuid4())

    def load():
        registry = boot_services().pyobj_creg
        # Use a local factory so the test exercises real boot caches without
        # depending on the wire representation of a declaration.
        registry.register_actor(tString, lambda name: kind(base_id, name, {'key': tInt}))
        base = registry.animate('base')
        middle = kind(middle_id, 'middle', base=base)
        registry.register_actor(tInt, lambda _: kind(WIDGET, 'widget', {'value': tString}, middle))
        return base, registry.animate(1)

    base, first = load()
    other_base, second = load()
    assert first is not second
    assert first == second
    assert {first: 'found'}[second] == 'found'
    assert first.identity == WIDGET
    assert not hasattr(first, 'module_name')
    assert first.declared_fields == {'value': tString}
    assert list(first.fields.items()) == [('key', tInt), ('value', tString)]
    assert issubclass(first, second)
    assert issubclass(first, other_base)
    assert not issubclass(base, second)
    assert not issubclass(first, kind(str(uuid4()), 'base', {'key': tInt}))
    left = first(1, 'a')
    right = second(1, 'a')
    assert type(left) is not type(right)
    assert type(left).__name__ == type(right).__name__ == 'widget_28b5'
    assert repr(left) == str(right) == "widget_28b5(key=1, value='a')"
    assert {left: 'found'}[right] == 'found'
    assert left != second(1, 'b')
    assert left != object()
    assert isinstance(left, second)
    assert isinstance(left, other_base)
    assert is_record(left, first)
    assert not is_record(left, second)
    assert not is_record(left, base)
    assert TOptional(TList(first)) == TOptional(TList(second))
    assert isinstance([right], TList(base))
    assert kind(str(uuid4()), 'box', {'item': base})(right).item is right


@pytest.mark.parametrize('kind', [TRecord, TException])
@pytest.mark.parametrize('order', [(WIDGET, COLLISION), (COLLISION, WIDGET)])
def test_short_label_collision(kind, order):
    registry = boot_services().pyobj_creg
    values = {}
    for identity in order:
        t = kind(identity, 'widget')
        value = t()
        assert repr(value) == 'widget_28b5()'
        assert type(value).__name__ == 'widget_28b5'
        assert type(value).__qualname__ == f'widget_{identity}'
        registry.register_actor(t, lambda piece, result=identity: result)
        values[identity] = value
    left, right = values[WIDGET], values[COLLISION]
    assert len({left, right}) == 2
    assert not isinstance(left, right._t)
    assert not issubclass(right._t, left._t)
    assert sorted([left._t, right._t]) == [right._t, left._t]
    assert registry.animate(left) == WIDGET
    assert registry.animate(right) == COLLISION


@pytest.mark.parametrize('kind', [TRecord, TException])
def test_concurrent_first_use(kind):
    t = kind(WIDGET, 'widget', {'number': tInt})
    ready = Barrier(8)

    def construct(i):
        ready.wait(timeout=10)
        return t(i)

    with ThreadPoolExecutor(max_workers=8) as pool:
        values = list(pool.map(construct, range(8)))
    cls = type(t(9))
    assert all(type(value) is cls for value in values)
    assert tuple(values[3]) == (3,)
    assert values[3][0] == 3
    assert repr(values[3]) == 'widget_28b5(number=3)'


def test_names_across_interpreters():
    program = dedent('''\
        from hyperapp.boot.htypes.declared import TRecord, TException

        record = TRecord('8fae8637-15f8-4c7a-9532-6404f3af928b', 'widget')
        error = TException('186b12f8-e33e-42ce-b437-3fa6efd74caa', 'widget')
        print(type(record()).__name__, type(error()).__name__)
        ''')
    for seed in ['1', '123']:
        output = subprocess.check_output(
            [sys.executable, '-c', program], env=dict(os.environ, PYTHONHASHSEED=seed), text=True)
        assert output == 'widget_28b5 widget_28b5\n'


def test_record_and_exception_have_distinct_keys():
    record = TRecord(WIDGET, 'widget')
    error = TException(WIDGET, 'widget')
    assert len({record, error}) == 2
    assert not issubclass(record, error)
    assert not isinstance(error(), record)


@pytest.mark.parametrize('name', ['args', 'self'])
def test_exception_rejects_reserved_fields(name):
    with pytest.raises(ValueError, match=f"Invalid field name for widget: '{name}'"):
        TException(WIDGET, 'widget', {name: tString})


def test_builtin_symbols():
    builtin = builtin_record('widget', {})
    assert builtin.identity == 'builtin:widget'
    assert ref_t.identity == 'builtin:ref'
    assert builtin == builtin_record('widget', {})
    assert builtin != builtin_record('other', {})
    assert builtin != TRecord(WIDGET, 'widget')
    assert type(builtin()).__name__ == 'widget'
    assert repr(builtin()) == 'widget()'
    assert repr(ref_t('test', b'3U')) == 'ref(test:3355)'
    assert str(ref_t('test', b'3U')) == 'test:3355'
    assert type(ref_t('test', b'3U')).__name__ == 'ref'
    with pytest.raises(TypeError):
        TException(str(uuid4()), 'error', base=builtin)
