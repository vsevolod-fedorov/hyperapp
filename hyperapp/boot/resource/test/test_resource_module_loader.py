import logging
from textwrap import dedent

import pytest

from hyperapp.boot.htypes import validate_declared_identity
from hyperapp.boot.resource.loader import LoadedDefinition
from hyperapp.boot.resource.resource_module import InvalidModuleName
from hyperapp.boot.resource.resource_type import ResourceType
from hyperapp.boot.resource.source import ResourceModuleSource
from hyperapp.boot.resource.workspace import Project, Workspace

log = logging.getLogger(__name__)


pytest_plugins = [
    'hyperapp.boot.test.services',
    'hyperapp.boot.resource.test.services',
    'hyperapp.boot.resource.test.loader',
    ]


@pytest.fixture
def resources_dir(test_dir):
    return test_dir / 'resources' / 'resource_module'


def test_primitive_types(loader):
    loaded = loader({'primitive': 'primitive'})
    assert loaded.definitions['primitive', ('sample',), 'an_int'] == LoadedDefinition(123, {})
    assert loaded.sources[123] == ('primitive', ('sample',), ResourceModuleSource('an_int'))


def test_service_before_its_type(loader, pyobj_creg):
    resources = loader({'proj': 'forward_type'}).resources
    service_t = pyobj_creg.animate(resources['proj', ('sample',), 'clock.service.t'])
    assert resources['proj', ('sample',), 'clock.service'] == service_t()


def test_preserve_declaration_identity():
    identity = 'Widget-A'
    assert validate_declared_identity(identity) == identity


@pytest.mark.parametrize('uuid', [
    'builtin:ref',
    'resource_def:150dda45-85b1-4bef-8b64-f40335e8dd14',
    'other:widget',
    '""',
    'null',
    ])
def test_invalid_declaration_identity(loader, tmp_path, uuid):
    (tmp_path / 'sample.resources.yaml').write_text(dedent(f"""\
        definitions:
          ref.t:
            type: builtin:type:record_mt
            value:
              uuid: {uuid}
              name: ref
              base: null
              fields: {{}}
        """))
    with pytest.raises(RuntimeError, match='ref.t: Invalid declaration identity'):
        loader({'proj': tmp_path})


def test_resolve_local(web, loader):
    resources = loader({'a-project': 'resolve_local'}).resources
    attr = resources['a-project', ('sample',), 'an_attribute.attr']
    object = web.summon(attr.object)
    assert object == 123


def test_key_error_inside_referenced_definition(loader, monkeypatch):
    # Even a failure keyed by the very name being resolved is not a missing definition.
    error = KeyError(('a-project', ('sample',), 'an_int'))

    def fail(self, value, ctx):
        raise error

    monkeypatch.setattr(ResourceType, 'resolve', fail)
    with pytest.raises(KeyError) as caught:
        loader({'a-project': 'resolve_local'})
    assert caught.value is error


def test_type_suffix_rejected_before_reading_yaml(loader, tmp_path):
    (tmp_path / 'sub').mkdir()
    (tmp_path / 'sub/other.t.resources.yaml').write_text('definitions: [\n')
    with pytest.raises(InvalidModuleName) as error:
        loader({'a-project': tmp_path})
    assert str(error.value) == (
        'a-project:sub/other.t.resources.yaml: The .t suffix is reserved for type modules (.types)')


def test_dotted_resource_module_beside_type_module(loader, tmp_path):
    (tmp_path / 'other.types').write_text('item = record\n')
    (tmp_path / 'other.t.values.resources.yaml').write_text(
        'definitions:\n  item: {type: builtin:type:int, value: 123}\n')
    loaded = loader({'a-project': tmp_path})
    assert loaded.resources['a-project', ('other.t.values',), 'item'] == 123
    assert loaded.resources['a-project', ('other.t',), 'item'].module_name == 'other'
    assert loaded.definitions == {('a-project', ('other.t.values',), 'item'): LoadedDefinition(123, {})}


def test_resolve_in_project(web, loader):
    resources = loader({'a-project': 'resolve_in_project'}).resources
    attr = resources['a-project', ('module_2',), 'an_attribute.attr']
    object = web.summon(attr.object)
    assert object == 123
    assert resources['a-project', ('module_1',), 'an_int'] == 123


def test_resolve_between_projects(web, loader):
    projects = {
        'project-1': 'resolve_between_projects/project_1',
        'project-2': 'resolve_between_projects/project_2',
        }
    loaded = loader(projects)
    attr = loaded.resources['project-2', ('module_2',), 'an_attribute.attr']
    object = web.summon(attr.object)
    assert object == 123
    assert loaded.resources['project-1', ('subdir', 'module_1'), 'an_int'] == 123
    assert loaded.sources[attr] == ('project-2', ('module_2',), ResourceModuleSource('an_attribute.attr'))


def test_equal_references_keep_the_selected_names(loader, tmp_path):
    (tmp_path / 'sample.resources.yaml').write_text(dedent("""\
        definitions:
          pair.t:
            type: builtin:type:record_mt
            value:
              uuid: 150dda45-85b1-4bef-8b64-f40335e8dd14
              name: pair
              base: null
              fields:
                first: builtin:type:ref
                second: builtin:type:ref
          pair:
            type: pair.t
            value:
              first: other:second
              second: first
          first: {type: builtin:type:int, value: 42}
        """))
    (tmp_path / 'other.resources.yaml').write_text(dedent("""\
        definitions:
          second: {type: builtin:type:int, value: 42}
          pair:
            type: sample:pair.t
            value: {first: first, second: first}
          first: {type: builtin:type:int, value: 42}
        """))
    loaded = loader({'proj': tmp_path})
    key = ('proj', ('sample',), 'pair')
    other = ('proj', ('other',), 'pair')
    assert loaded.resources[key].first == loaded.resources[key].second
    assert loaded.resources[key] == loaded.resources[other]
    pair = loaded.definitions[key]
    assert pair.value.first == 'other:second'
    assert pair.value.second == 'first'
    assert pair.references == {
        'other:second': ('proj', ('other',), 'second'),
        'first': ('proj', ('sample',), 'first'),
        }
    assert loaded.definitions[other].references == {'first': ('proj', ('other',), 'first')}
    assert loaded.definitions['proj', ('sample',), 'pair.t'].references == {
        'builtin:type:ref': ('builtin', ('type',), 'ref'),
        }


def test_reference_spellings_keep_project_aliases(init, builtin_name_to_service, tmp_path):
    workspace = Workspace(projects={
        'library': Project(tmp_path / 'lib', 'lib'),
        'client': Project(tmp_path / 'client', 'client', {'lib': 'library', 'also': 'library'}),
        })
    tree = {
        'library': {('values.resources.yaml',): b'definitions:\n  x: {type: builtin:type:int, value: 42}\n'},
        'client': {('use.resources.yaml',): dedent("""\
            definitions:
              bind:
                type: builtin:type:partial
                value:
                  function: lib:values:x
                  params:
                    arg: also:values:x
            """).encode()},
        }
    loaded = builtin_name_to_service['load_resources'](workspace.projects, tree)
    bind = loaded.definitions['client', ('use',), 'bind']
    assert bind.value.function == 'lib:values:x'
    assert bind.value.params[0].value == 'also:values:x'
    assert bind.references == {
        'lib:values:x': ('library', ('values',), 'x'),
        'also:values:x': ('library', ('values',), 'x'),
        }
