# test types serialization

import subprocess
import sys
from textwrap import dedent

import pytest
import yaml

from hyperapp.boot.boot import boot_services
from hyperapp.boot.dict_decoder import DictDecoder
from hyperapp.boot.dict_encoder import DictEncoder
from hyperapp.boot.htypes import (
    bundle_t,
    tString,
    tInt,
    tBool,
    tDateTime,
    TOptional,
    TRecord,
    TException,
    TList,
    builtin_mt,
    optional_mt,
    list_mt,
    field_mt,
    record_mt,
    exception_mt,
    )
from hyperapp.boot.htypes.packet_coders import DecodeError, packet_coders


@pytest.fixture
def services():
    return boot_services()


@pytest.fixture
def mosaic(services):
    return services.mosaic


@pytest.fixture
def pyobj_creg(services):
    return services.pyobj_creg


def test_optional(mosaic, pyobj_creg):
    base_ref = mosaic.put(builtin_mt('string'))
    piece = optional_mt(base_ref)
    t = pyobj_creg.animate(piece)
    assert t == TOptional(tString)
    assert t.base_t is tString


def test_list(mosaic, pyobj_creg):
    element_ref = mosaic.put(builtin_mt('int'))
    piece = list_mt(element_ref)
    t = pyobj_creg.animate(piece)
    assert t == TList(tInt)


def test_list_opt(mosaic, pyobj_creg):
    base_ref = mosaic.put(builtin_mt('datetime'))
    element_ref = mosaic.put(optional_mt(base_ref))
    piece = list_mt(element_ref)
    t = pyobj_creg.animate(piece)
    assert t == TList(TOptional(tDateTime))


EMPTY = '8fae8637-15f8-4c7a-9532-6404f3af928b'
OTHER = 'Widget-B'
BASE = 'ab9f3191-4291-4c43-b2c1-f30b27bb470c'
DERIVED = 'edb422aa-e43a-4a56-b726-1625d487bba8'


@pytest.mark.parametrize('meta', [record_mt, exception_mt])
@pytest.mark.parametrize('identity', [
    '', 'builtin:ref', f'resource_def:{EMPTY}',
    ])
def test_invalid_identity(pyobj_creg, meta, identity):
    with pytest.raises(ValueError, match='Invalid declaration identity'):
        pyobj_creg.animate(meta(identity, 'widget', None, ()))


@pytest.mark.parametrize('meta', [record_mt, exception_mt])
def test_missing_uuid(meta):
    with pytest.raises(DecodeError, match="field 'uuid' is missing"):
        DictDecoder().decode_dict({'name': 'widget', 'base': None, 'fields': []}, meta)


@pytest.mark.parametrize('meta, kind', [(record_mt, TRecord), (exception_mt, TException)])
def test_empty(mosaic, pyobj_creg, meta, kind):
    first = meta(EMPTY, 'widget', None, ())
    second = meta(OTHER, 'widget', None, ())
    t = pyobj_creg.animate(first)
    other = pyobj_creg.animate(second)
    assert type(t) is kind
    assert t.identity == EMPTY
    assert other.identity == OTHER
    assert t.fields == {}
    assert t.base is None
    assert t != other
    assert mosaic.put(first) != mosaic.put(second)
    assert mosaic.put(t()) != mosaic.put(other())
    assert mosaic.put_for_rec(t()).capsule.encoded_object == b''
    assert packet_coders.decode('cdr', b'', t)._t is t
    assert DictDecoder().decode_dict({}, other)._t is other


@pytest.mark.parametrize('meta', [record_mt, exception_mt])
def test_class_names_are_not_serialized(pyobj_creg, meta):
    piece = meta(EMPTY, 'widget', None, ())
    t = pyobj_creg.animate(piece)
    value = t()
    before = packet_coders.encode('cdr', piece)
    instance = packet_coders.encode('cdr', value)
    type(value).__name__ = 'another_label'
    type(value).__qualname__ = 'another_qualified_name'
    description = pyobj_creg.actor_to_piece(t)
    assert packet_coders.encode('cdr', value) == instance
    assert packet_coders.encode('cdr', description) == before
    assert before.count(EMPTY.encode()) == 1
    data = {'uuid': EMPTY, 'name': 'widget', 'base': None, 'fields': []}
    assert DictEncoder().encode_dict(description) == data
    assert DictDecoder().decode_dict(data, meta) == piece
    assert yaml.safe_load(packet_coders.encode('yaml', description)) == data
    assert yaml.safe_load(packet_coders.encode('yaml', value)) == {}


@pytest.mark.parametrize('meta, kind', [(record_mt, TRecord), (exception_mt, TException)])
def test_derived(mosaic, pyobj_creg, meta, kind):
    base = meta(BASE, 'parent', None, (
        field_mt('number', mosaic.put(builtin_mt('int'))),
        ))
    strings = list_mt(mosaic.put(builtin_mt('string')))
    flag = optional_mt(mosaic.put(builtin_mt('bool')))
    piece = meta(DERIVED, 'child', mosaic.put(base), (
        field_mt('strings', mosaic.put(strings)),
        field_mt('flag', mosaic.put(flag)),
        ))
    t = pyobj_creg.animate(piece)
    assert type(t) is kind
    assert t.identity == DERIVED
    assert t.name == 'child'
    assert t.base is pyobj_creg.animate(base)
    assert t.base.identity == BASE
    assert t.base.declared_fields == {'number': tInt}
    assert list(t.declared_fields.items()) == [('strings', TList(tString)), ('flag', TOptional(tBool))]
    assert list(t.fields) == ['number', 'strings', 'flag']
    value = t(42, ('one', 'two'), True)
    assert DictEncoder().encode_dict(value) == {'number': 42, 'strings': ['one', 'two'], 'flag': True}
    for encoding in ['cdr', 'json', 'yaml']:
        encoded = packet_coders.encode(encoding, piece)
        assert packet_coders.decode(encoding, encoded, meta) == piece
        encoded = packet_coders.encode(encoding, value)
        decoded = packet_coders.decode(encoding, encoded, t)
        assert decoded == value
        assert decoded._t is t


@pytest.mark.parametrize('meta, kind', [(record_mt, 'record'), (exception_mt, 'exception')])
def test_bundle_in_fresh_interpreter(mosaic, pyobj_creg, meta, kind):
    empty = mosaic.put(record_mt(EMPTY, 'widget', None, ()))
    items = mosaic.put(list_mt(empty))
    base = mosaic.put(meta(BASE, 'parent', None, (
        field_mt('number', mosaic.put(builtin_mt('int'))),
        )))
    child = mosaic.put(meta(DERIVED, 'child', base, (field_mt('items', items),)))
    t = pyobj_creg.invite(child)
    root = mosaic.put(t(42, (pyobj_creg.invite(empty)(),)))
    refs = (
        mosaic.put(builtin_mt('record_mt')), mosaic.put(builtin_mt('exception_mt')),
        mosaic.put(builtin_mt('list_mt')), mosaic.put(builtin_mt('int')),
        child, base, items, empty, root,
        )
    bundle = bundle_t(root, (), tuple(mosaic.get(ref) for ref in refs))
    receiver = dedent('''\
        import sys
        from hyperapp.boot.boot import boot_services
        from hyperapp.boot.htypes import TRecord, TException, bundle_t
        from hyperapp.boot.htypes.packet_coders import packet_coders

        services = boot_services()
        bundle = packet_coders.decode('cdr', sys.stdin.buffer.read(), bundle_t)
        services.unbundler.register_bundle(bundle)
        rec = services.mosaic.resolve_ref(bundle.root)
        assert rec.value._t is rec.t
        assert rec.value.number == 42
        assert type(rec.t) is {'record': TRecord, 'exception': TException}[sys.argv[1]]
        assert rec.t.identity == 'edb422aa-e43a-4a56-b726-1625d487bba8'
        assert rec.t.base.identity == 'ab9f3191-4291-4c43-b2c1-f30b27bb470c'
        item, = rec.value.items
        assert item._t is rec.t.fields['items'].element_t
        assert item._t.identity == '8fae8637-15f8-4c7a-9532-6404f3af928b'
        ''')
    subprocess.run([sys.executable, '-c', receiver, kind],
                   input=packet_coders.encode('cdr', bundle), check=True)
