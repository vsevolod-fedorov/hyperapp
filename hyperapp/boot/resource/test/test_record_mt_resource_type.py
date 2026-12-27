import logging
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from hyperapp.boot.htypes import tInt, field_mt, record_mt
from hyperapp.boot.resource.record_mt_resource_type import field_def_mt, record_def_mt

log = logging.getLogger(__name__)


pytest_plugins = [
    'hyperapp.boot.test.services',
    'hyperapp.boot.resource.test.services',
    ]


def test_definition_type(resource_type_producer, init):
    resource_t = record_mt
    resource_type = resource_type_producer(resource_t)
    assert resource_type.definition_t is record_def_mt


def test_from_dict_without_base(resource_type_producer, init):
    resource_t = record_mt
    resource_type = resource_type_producer(resource_t)
    definition_dict = {
        'name': 'sample_name',
        'base': None,
        'fields': {
            'an_int': 'legacy_type.builtin:int',
            },
        }
    definition = resource_type.from_dict(definition_dict)
    log.info("definition: %r", definition)
    assert definition == record_def_mt(
        name='sample_name',
        base=None,
        fields=(
            field_def_mt('an_int', 'legacy_type.builtin:int'),
            ),
        )


def test_from_dict_with_base(resource_type_producer, init):
    resource_t = record_mt
    resource_type = resource_type_producer(resource_t)
    definition_dict = {
        'name': 'sample_name',
        'base': 'sample_base',
        'fields': {
            'an_int': 'legacy_type.builtin:int',
            },
        }
    definition = resource_type.from_dict(definition_dict)
    log.info("definition: %r", definition)
    assert definition == record_def_mt(
        name='sample_name',
        base='sample_base',
        fields=(
            field_def_mt('an_int', 'legacy_type.builtin:int'),
            ),
        )


def mock_ctx(names):
    def resolve_to_ref(name):
        return names[name]

    return Mock(
        path=('sample_module',),
        resolve_to_ref=resolve_to_ref,
        resolve_to_ref_opt=resolve_to_ref,
        )


def test_resolve(mosaic, pyobj_creg, resource_type_producer, init):
    resource_t = record_mt
    resource_type = resource_type_producer(resource_t)

    sample_base = record_mt(
        uuid=str(uuid4()),
        name='sample_base_name',
        base=None,
        fields=(),
        )

    names = {
        'legacy_type.builtin:int': pyobj_creg.actor_to_ref(tInt),
        'sample_base': mosaic.put(sample_base),
        }
    ctx = mock_ctx(names)

    definition = resource_type.definition_t(
        name='sample_name',
        base='sample_base',
        fields=(
            field_def_mt('an_int', 'legacy_type.builtin:int'),
            ),
        )

    resource, sources = resource_type.resolve(definition, ctx)
    log.info('Resolved resource: %r', resource)

    assert resource == record_mt(
        module_name='sample_module',
        name='sample_name',
        base=mosaic.put(sample_base),
        fields=(
            field_mt('an_int', pyobj_creg.actor_to_ref(tInt)),
            ),
        )


def test_reverse_resolve(mosaic, pyobj_creg, resource_type_producer, init):
    resource_type = resource_type_producer(record_mt)
    names = {
        'base.t': mosaic.put(record_mt(str(uuid4()), 'base', None, ())),
        'builtin:type:int': pyobj_creg.actor_to_ref(tInt),
        None: None,
        }
    refs = {ref: name for name, ref in names.items()}
    for data in [
            {'name': 'sample', 'base': 'base.t', 'fields': {'count': 'builtin:type:int'}},
            {'name': 'service', 'base': None, 'fields': {}},
            ]:
        piece, _ = resource_type.resolve(resource_type.from_dict(data), mock_ctx(names))
        definition = resource_type.reverse_resolve(piece, refs.__getitem__, None)
        assert resource_type.to_dict(definition) == data
