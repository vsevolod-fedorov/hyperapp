import logging

import pytest

from hyperapp.boot.resource.resource_type import ResourceType
from hyperapp.boot.resource.source import ResourceModuleSource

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
    _, sources = loader({'primitive': 'primitive'})
    assert sources[123] == ('primitive', ('sample',), ResourceModuleSource('an_int'))


def test_service_before_its_type(loader, pyobj_creg):
    resources, _ = loader({'proj': 'forward_type'})
    service_t = pyobj_creg.animate(resources['proj', ('sample',), 'clock.service.t'])
    assert resources['proj', ('sample',), 'clock.service'] == service_t()


def test_resolve_local(web, loader):
    resources, sources = loader({'a-project': 'resolve_local'})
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


def test_resolve_in_project(web, loader):
    resources, sources = loader({'a-project': 'resolve_in_project'})
    attr = resources['a-project', ('module_2',), 'an_attribute.attr']
    object = web.summon(attr.object)
    assert object == 123
    assert resources['a-project', ('module_1',), 'an_int'] == 123


def test_resolve_between_projects(web, loader):
    projects = {
        'project-1': 'resolve_between_projects/project_1',
        'project-2': 'resolve_between_projects/project_2',
        }
    resources, sources = loader(projects)
    attr = resources['project-2', ('module_2',), 'an_attribute.attr']
    object = web.summon(attr.object)
    assert object == 123
    assert resources['project-1', ('subdir', 'module_1'), 'an_int'] == 123
    assert sources[attr] == ('project-2', ('module_2',), ResourceModuleSource('an_attribute.attr'))
