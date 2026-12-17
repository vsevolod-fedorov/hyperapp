from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from hyperapp.boot.htypes.attribute import attribute_t
from hyperapp.boot.htypes.python_module import import_rec_t, imports_t, python_module_t
from hyperapp.boot.boot import boot
from hyperapp.boot.config_key_error import ConfigKeyError

TEST_DIR = Path(__file__).parent.resolve()


@pytest.fixture
def module():
    return boot(TEST_DIR / 'projects.yaml', 'test:boot:boot.module')


@pytest.fixture
def mosaic(module):
    return module.mosaic


@pytest.fixture
def resource_namer(module):
    projects = {'proj': SimpleNamespace(imports={'base': 'base'})}
    return partial(module.make_resource_namer, projects)


def _python_module(mosaic, name, imports=()):
    return python_module_t(
        module_name=name,
        source=f'# {name}\n',
        imports=imports_t(
            pyobj=tuple(import_rec_t(full_name, mosaic.put(piece)) for full_name, piece in imports),
            raw=(),
            ),
        )


def test_located_module(mosaic, resource_namer):
    module = _python_module(mosaic, 'module_1')
    location = ('proj', ('dir', 'module_1'))
    namer = resource_namer({}, {location: [module]})
    assert namer.name_location(location) == {'module_1.module': module}


def test_located_module_replaces_known_name(mosaic, resource_namer):
    module = _python_module(mosaic, 'module_1')
    known_names = {('proj', ('old',), 'old.module'): module}
    location = ('proj', ('module_1',))
    namer = resource_namer(known_names, {location: [module]})
    assert namer.name_location(location) == {'module_1.module': module}


def test_elements(mosaic, resource_namer):
    known_module = _python_module(mosaic, 'known')
    other_module = _python_module(mosaic, 'other')
    cls = attribute_t(object=mosaic.put(other_module), attr_name='SomeClass')
    method = attribute_t(object=mosaic.put(cls), attr_name='some_method')
    module = _python_module(mosaic, 'module_1', imports=[
        ('code.known', known_module),
        ('code.other.some_method', method),
        ])
    known_names = {('base', ('known',), 'known.module'): known_module}
    location = ('proj', ('module_1',))
    namer = resource_namer(known_names, {location: [module]})
    assert namer.name_of(known_module, location) == ('base', ('known',), 'known.module')
    assert namer.name_location(location) == {
        'module_1.module': module,
        'other.module': other_module,
        'other.SomeClass.attr': cls,
        'other.SomeClass.some_method.attr': method,
        }


def test_element_of_other_location(mosaic, resource_namer):
    module_1 = _python_module(mosaic, 'module_1')
    module_2 = _python_module(mosaic, 'module_2', imports=[('code.module_1', module_1)])
    # Referring module goes first, element still gets its own location.
    resource_locations = {
        ('proj', ('module_2',)): [module_2],
        ('proj', ('module_1',)): [module_1],
        }
    namer = resource_namer({}, resource_locations)
    location = ('proj', ('module_2',))
    assert namer.name_location(location) == {'module_2.module': module_2}
    assert namer.name_of(module_1, location) == ('proj', ('module_1',), 'module_1.module')


def test_shared_children_and_equal_roots(mosaic, resource_namer):
    child = _python_module(mosaic, 'shared')
    cls = attribute_t(mosaic.put(child), 'Class')
    method = attribute_t(mosaic.put(cls), 'method')
    other = attribute_t(mosaic.put(cls), 'other')
    a = ('proj', ('a',))
    b = ('proj', ('b',))
    c = ('proj', ('c',))
    consumer = _python_module(mosaic, 'c', [('code.method', method)])
    namer = resource_namer({}, {b: [method, other], c: [consumer], a: [method, method]})
    assert namer.name_location(b) == {
        'shared.module': child,
        'shared.Class.attr': cls,
        'shared.Class.method.attr': method,
        'shared.Class.other.attr': other,
        }
    assert namer.name_location(a) == {
        'shared.module': child,
        'shared.Class.attr': cls,
        'shared.Class.method.attr': method,
        }
    assert namer.name_location(c) == {'c.module': consumer}
    assert namer.name_of(method, c) == (*a, 'shared.Class.method.attr')


def test_visible_manual_name(mosaic, resource_namer):
    child = _python_module(mosaic, 'shared')
    attr = attribute_t(mosaic.put(child), 'attr')
    location = ('proj', ('a',))
    known = {
        ('absent', ('first',), 'wrong.module'): child,
        ('base', ('visible',), 'custom.module'): child,
        }
    namer = resource_namer(known, {location: [attr], ('absent', ('other',)): [child]})
    assert namer.name_of(child, location) == ('base', ('visible',), 'custom.module')
    assert namer.name_location(location) == {'custom.attr.attr': attr}


def test_name_clash(mosaic, resource_namer):
    module_1 = _python_module(mosaic, 'same')
    module_2 = python_module_t(module_name='same', source='# Other\n', imports=imports_t(pyobj=(), raw=()))
    module = _python_module(mosaic, 'module', imports=[('code.a', module_1), ('code.b', module_2)])
    location = ('proj', ('module',))
    namer = resource_namer({}, {location: [module]})
    with pytest.raises(RuntimeError) as excinfo:
        namer.name_location(location)
    assert 'proj:module:same.module is derived for two pieces' in str(excinfo.value)


def test_unknown_type(mosaic, resource_namer):
    location = ('proj', ('module',))
    namer = resource_namer({}, {location: [import_rec_t('code.x', mosaic.put('x'))]})
    with pytest.raises(ConfigKeyError):
        namer.name_location(location)


def test_root_name_is_local(module, mosaic, resource_namer):
    a = ('proj', ('a',))
    b = ('proj', ('b',))
    piece = import_rec_t('code.x', mosaic.put(_python_module(mosaic, 'x')))
    first = module.resource_name.NamedRoot('first', piece)
    second = module.resource_name.NamedRoot('second', piece)
    namer = resource_namer({}, {a: [first], b: [second]})
    assert namer.name_location(a)['first'] == piece
    assert namer.name_location(b)['second'] == piece
    with pytest.raises(ValueError, match='Conflicting root names'):
        resource_namer({}, {a: [first, second]}).name_location(a)
