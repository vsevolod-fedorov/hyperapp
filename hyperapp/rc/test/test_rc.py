import logging
import multiprocessing
from pathlib import Path
from textwrap import dedent

import pytest

from hyperapp.boot.boot import boot, boot_services
from hyperapp.boot.resource.resource_module import InvalidModuleName
from hyperapp.boot.resource.workspace import Workspace

from worker_job_support import worker
import service_runtime

TEST_DIR = Path(__file__).parent.resolve()
RESOURCES_ROOT = TEST_DIR / 'resources'
# Expected resource files lie beside sources. Not named *.resources.yaml:
# rc_test project would load them as its own resources, and compiler would take them as manual.
EXPECTED_SUFFIX = '.resources.expected.yaml'
RESOURCES_SUFFIX = '.resources.yaml'
PROJECTS_PATH = TEST_DIR / 'projects.yaml'
# Faster for these small workspaces: starting workers takes longer than their jobs.
DEFAULT_WORKER_COUNT = 1
BASE_SUPPORT_PATHS = {
    ('mark.dyn.py',),
    ('mark.resources.yaml',),
    }


def _expected_tree(project_to_tree):
    project_to_expected = {}
    for project_name, tree in project_to_tree.items():
        expected = {
            (*file_path[:-1], file_path[-1][:-len(EXPECTED_SUFFIX)] + RESOURCES_SUFFIX): data
            for file_path, data in tree.items()
            if file_path[-1].endswith(EXPECTED_SUFFIX)
            }
        if expected:
            project_to_expected[project_name] = expected
    return project_to_expected


# Test alias target names have no run index suffix, unlike test run ones.
def _is_test_alias(name):
    return name.startswith('test/') and not name.rsplit('/', 1)[-1].isdigit()


# Test aliases must be just expected ones; other targets are checked only when expected.
# Errors and cycles must be just the expected ones. An error string matches a substring;
# a list checks all diagnostic lines for that target, in order.
def _check_result(result, expected_states, expected_errors, expected_cycles):
    states = {name: state.name.lower() for name, state in result.target_states.items()}
    assert states['all'] == ('failed' if expected_errors or expected_cycles else 'resolved')
    assert result.succeeded == (states['all'] == 'resolved')
    assert {name: states.get(name) for name in expected_states} == expected_states
    test_names = {name for name in states if _is_test_alias(name)}
    assert test_names == {name for name in expected_states if _is_test_alias(name)}
    assert result.errors.keys() == expected_errors.keys(), result.errors
    for name, expected in expected_errors.items():
        if isinstance(expected, str):
            assert expected in result.errors[name], (name, result.errors[name])
        else:
            assert result.errors[name].splitlines() == expected, name
    assert result.cycles == expected_cycles


def _workspace(workspace_name, *, full_base=False):
    workspace = Workspace.from_yaml_file(RESOURCES_ROOT / workspace_name / 'workspace.yaml')
    project_to_tree = workspace.load_file_tree()
    if full_base:
        # Include the actual runtime and all its registrations, without running base's own tests.
        project_to_tree['base'] = {
            path: data for path, data in project_to_tree['base'].items()
            if not path[-1].endswith('.tests.dyn.py')
            }
    elif 'base' in project_to_tree:
        # Marker workspaces need only code.mark from the host base project; compiling the whole
        # project would pull in features unrelated to these focused workspaces.
        project_to_tree['base'] = {
            path: data
            for path, data in project_to_tree['base'].items()
            if path in BASE_SUPPORT_PATHS
            }
    return workspace, project_to_tree


def _with_output(project_to_tree, result):
    return {
        project: {**tree, **result.resource_tree.get(project, {})}
        for project, tree in project_to_tree.items()
        }


def _load_resources(workspace, tree):
    # Only the runtime loader reads the generated definitions.
    services = boot_services().builtin_name_to_service
    loaded = services['load_resources'](workspace.projects, tree)
    return loaded.resources, services['web']


def _compile_and_check(
        workspace_name, expected_states=None, expected_errors=None, expected_cycles=None,
        worker_count=DEFAULT_WORKER_COUNT, expected_constructors=None, runtime_check=None):
    expected_states = expected_states or {}
    expected_errors = expected_errors or {}
    expected_cycles = expected_cycles or []
    workspace, project_to_tree = _workspace(workspace_name, full_base=runtime_check is not None)
    expected_tree = _expected_tree(project_to_tree)
    # Single boot: dyn modules from one boot can not be imported again by another in the same process.
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, project_to_tree, worker_count)
    assert result.resource_tree == expected_tree, result.errors
    _check_result(result, expected_states, expected_errors, expected_cycles)
    _check_constructors(result, expected_constructors)
    updated_tree = _with_output(project_to_tree, result)
    _load_resources(workspace, updated_tree)
    providers = result.service_providers
    result = compile_resources(workspace.projects, updated_tree, worker_count)
    assert result.resource_tree == expected_tree, result.errors
    assert result.service_providers == providers
    _check_result(result, expected_states, expected_errors, expected_cycles)
    _check_constructors(result, expected_constructors)
    if runtime_check:
        process = multiprocessing.get_context('spawn').Process(
            target=runtime_check, args=(workspace.projects, updated_tree))
        process.start()
        process.join()
        assert process.exitcode == 0
    return result


def _check_constructors(result, expected):
    if expected is None:
        return
    assert {
        str(path): {piece.key: piece.value for piece in pieces}
        for path, pieces in result.constructors.items()
        } == expected


@pytest.mark.parametrize('worker_count', [1, 4])
def test_object_services(worker_count):
    states = {'test/sample/observed.tests/test_observed': 'resolved'}
    result = _compile_and_check(
        'object_services', states, worker_count=worker_count, runtime_check=service_runtime.check_objects)
    providers = result.service_providers
    primary = providers.lookup('sample', 'primary')
    secondary = providers.lookup('sample', 'secondary')
    assert str(primary.path) == str(secondary.path) == 'sample:objects'
    assert primary.key == 'service:primary'
    assert secondary.key == 'service:secondary'
    assert providers.registrations('sample')[primary.service_t] == primary
    manual = providers.lookup('sample', 'pick_refs')
    assert str(manual.path) == 'base:pick_refs'
    assert manual == providers.lookup('base', 'pick_refs')
    with pytest.raises(LookupError, match="base: Missing service 'primary'"):
        providers.lookup('base', 'primary')


def test_unsupported_services():
    errors = {
        'import/sample/params/1': 'synchronous zero-argument non-generator function: params',
        'import/sample/coroutine/1': 'synchronous zero-argument non-generator function: coroutine',
        'import/sample/generator/1': 'synchronous zero-argument non-generator function: generator',
        'import/sample/async_generator/1': 'synchronous zero-argument non-generator function: async_generator',
        'import/sample/method/1': 'requires a free function: Example.method',
        'import/sample/options/1': '@mark.service does not support options',
        }
    _compile_and_check('unsupported_services', expected_errors=errors, expected_constructors={})


@pytest.mark.parametrize('worker_count', [1, 4])
def test_service_identity(worker_count):
    result = _compile_and_check(
        'service_identity', worker_count=worker_count, runtime_check=service_runtime.check_identity)
    assert 'module/manual/manual/config' not in result.target_states
    assert 'module/manual/manual/tools' not in result.target_states
    providers = result.service_providers
    workspace, tree = _workspace('service_identity', full_base=True)
    resources, _ = _load_resources(workspace, _with_output(tree, result))
    manual = providers.lookup('manual', 'widget')
    assert str(manual.path) == 'manual:tools'
    assert manual.key == 'interface.t'
    assert manual.actor == resources['manual', ('impl',), 'make_tool.service-actor']
    with pytest.raises(LookupError, match="Missing service 'unused'"):
        providers.lookup('manual', 'unused')
    original = providers.lookup('base', 'pick_refs_cache')
    override = providers.lookup('manual', 'pick_refs_cache')
    assert original.identity == override.identity
    assert original.actor == resources['base', ('pick_refs',), 'pick_refs_cache.service-actor']
    assert override.actor == resources['manual', ('impl',), 'replacement.service-actor']

    left = providers.lookup('left', 'widget')
    right = providers.lookup('right', 'widget')
    assert left.actor == resources['left', ('widget',), 'widget.service-actor']
    assert right.actor == resources['right', ('widget',), 'widget.service-actor']
    assert left.service_t == right.service_t
    assert left.identity != right.identity
    assert providers.lookup('aliases', 'widget') == left
    with pytest.raises(LookupError, match="Missing service 'pick_refs'"):
        providers.lookup('aliases', 'pick_refs')
    with pytest.raises(LookupError) as error:
        providers.lookup('ambiguous', 'widget')
    assert str(error.value) == (
        "ambiguous: Ambiguous service 'widget': left:widget:service:widget, manual:tools:interface.t")
    registrations = providers.registrations('ambiguous')
    assert registrations[manual.service_t] == manual
    assert registrations[left.service_t] == left
    for consumer in ('forward', 'reverse'):
        with pytest.raises(ValueError) as error:
            providers.registrations(consumer)
        assert str(error.value) == (
            'Conflicting runtime service key widget.widget: left:widget:service:widget and right:widget:service:widget')
        with pytest.raises(ValueError, match='Conflicting runtime service key'):
            providers.lookup(consumer, 'widget')


@pytest.mark.parametrize('worker_count', [1, 4])
def test_manual_provider_uses_the_selected_registry_context(worker_count):
    workspace, tree = _workspace('service_identity', full_base=True)
    manual = tree['manual']
    manual['other', 'tools.resources.yaml'] = dedent('''\
        definitions:
          interface.t:
            type: builtin:type:record_mt
            value: {name: widget, base: null, fields: {}}
        ''').encode()
    manual['config.resources.yaml',] = dedent('''\
        definitions:
          config:
            type: base:system/system.t:system_config
            value:
              services:
                base:system/system:service_creg.service: other/services:registrations
        ''').encode()
    # Identical registries resolve to the same piece, but their relative type names select different owners.
    registrations = dedent('''\
        definitions:
          registrations:
            type: base:system/system.t:typed_item_list
            value:
              items:
                tools:interface.t: :impl:make_tool.service-actor
                base:pick_refs:pick_refs_cache.service.t: :impl:make_tool.service-actor
        ''').encode()
    manual['services.resources.yaml',] = registrations
    manual['other', 'services.resources.yaml'] = registrations
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, worker_count)
    assert result.succeeded, result.errors
    resources, _ = _load_resources(workspace, _with_output(tree, result))
    assert (resources['manual', ('services',), 'registrations']
            == resources['manual', ('other', 'services'), 'registrations'])
    providers = result.service_providers
    widget = providers.lookup('manual', 'widget')
    cache = providers.lookup('manual', 'pick_refs_cache')
    assert str(widget.path) == 'manual:other/tools'
    assert widget.key == 'interface.t'
    assert cache.identity == providers.lookup('base', 'pick_refs_cache').identity
    assert widget.actor == cache.actor == resources['manual', ('impl',), 'make_tool.service-actor']


@pytest.mark.parametrize('worker_count', [1, 4])
def test_manual_registration_does_not_import_a_module_as_a_type(worker_count):
    workspace, tree = _workspace('service_identity', full_base=True)
    manual = tree['manual']
    manual['impl.dyn.py',] = b'raise AssertionError("manual implementation imported by RC")\n'
    manual['config.resources.yaml',] = dedent('''\
        definitions:
          config:
            type: base:system/system.t:system_config
            value:
              services:
                base:system/system:service_creg.service: registrations
          registrations:
            type: base:system/system.t:typed_item_list
            value:
              items:
                impl:impl.module: impl:make_tool.service-actor
        ''').encode()
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, worker_count)
    assert result.errors == {
        'project/manual': 'ValueError: manual:config: Expected a record service type: manual:impl:impl.module',
        }
    assert result.resource_tree == _expected_tree(tree)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_duplicate_manual_providers(worker_count):
    workspace, tree = _workspace('service_identity', full_base=True)
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    manual = tree['manual']
    manual['config.resources.yaml',] = dedent('''\
        definitions:
          config:
            type: base:system/system.t:system_config
            value:
              services:
                base:system/system:service_creg.service: registrations
          registrations:
            type: base:system/system.t:typed_item_list
            value:
              items:
                tools:interface.t: impl:make_tool.service-actor
                :tools:interface.t: impl:replacement.service-actor
        ''').encode()
    result = compile_resources(workspace.projects, tree, worker_count)
    assert result.errors == {
        'project/manual': 'ValueError: manual:config: Duplicate service registration for manual:tools:interface.t',
        }
    assert result.resource_tree == _expected_tree(tree)
    with pytest.raises(LookupError, match="Missing service 'widget'"):
        result.service_providers.lookup('manual', 'widget')


@pytest.mark.parametrize('worker_count', [1, 4])
def test_independent_manual_types_with_equal_runtime_keys(worker_count):
    workspace, tree = _workspace('service_identity', full_base=True)
    manual = tree['manual']
    manual['other', 'tools.resources.yaml'] = dedent('''\
        definitions:
          interface.t:
            type: builtin:type:record_mt
            value: {name: widget, base: null, fields: {}}
        ''').encode()
    manual['config.resources.yaml',] = dedent('''\
        definitions:
          config:
            type: base:system/system.t:system_config
            value:
              services:
                base:system/system:service_creg.service: registrations
          registrations:
            type: base:system/system.t:typed_item_list
            value:
              items:
                tools:interface.t: impl:make_tool.service-actor
                other/tools:interface.t: impl:replacement.service-actor
        ''').encode()
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, worker_count)
    assert result.errors == {
        'project/manual': 'ValueError: Conflicting runtime service key tools.widget:'
                          ' manual:other/tools:interface.t and manual:tools:interface.t',
        }
    assert result.resource_tree == _expected_tree(tree)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_equal_roots(worker_count):
    _compile_and_check('equal_roots', worker_count=worker_count)


def test_import_aliases_select_their_providers_on_reload():
    workspace, tree = _workspace('equal_roots')
    # Give all three same-named modules distinguishable pieces.
    tree['consumer']['shared.dyn.py',] = b'value = 0\n'
    tree['right']['shared.dyn.py',] = b'value = 1\n'
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert result.succeeded, result.errors
    resources, web = _load_resources(workspace, _with_output(tree, result))
    user = resources['consumer', ('use',), 'use.module']
    assert {rec.full_name: web.summon(rec.resource) for rec in user.imports.pyobj} == {
        'code.also_lib.shared': resources['right', ('shared',), 'shared.module'],
        'code.lib.shared': resources['right', ('shared',), 'shared.module'],
        'code.other.shared': resources['left', ('shared',), 'shared.module'],
        }
    assert resources['consumer', ('shared',), 'shared.module'].source == 'value = 0\n'


@pytest.mark.parametrize('project', ['sample', 'library'])
def test_type_suffix_rejected_on_clean_build_and_rebuild(project):
    workspace, tree = _workspace('type_import_projects')
    # Only library has sub/palette.types.
    tree[project]['sub', 'palette.t.dyn.py'] = b'value = 1\n'
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    message = f'{project}:sub/palette.t.dyn.py: The .t suffix is reserved for type modules (.types)'
    with pytest.raises(InvalidModuleName) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == message

    tree[project]['sub', 'palette.t.resources.yaml'] = b'# Automatically generated file. Do not edit.'
    with pytest.raises(InvalidModuleName) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == message


def test_dotted_module_beside_type_module():
    workspace, tree = _workspace('type_import_projects')
    tree['library']['sub', 'palette.t.preview.dyn.py'] = b'value = 1\n'
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert result.succeeded, result.errors
    updated = _with_output(tree, result)
    resources, web = _load_resources(workspace, updated)
    assert resources['library', ('sub', 'palette.t.preview'), 'palette.t.preview.module'].source == 'value = 1\n'
    drawing = resources['sample', ('drawing',), 'drawing.module']
    imports = {rec.full_name: web.summon(rec.resource) for rec in drawing.imports.pyobj}
    assert imports['htypes.lib.sub.palette.color'] == resources['library', ('sub', 'palette.t'), 'color']
    rebuilt = compile_resources(workspace.projects, updated, DEFAULT_WORKER_COUNT)
    assert rebuilt.succeeded, rebuilt.errors
    assert rebuilt.resource_tree == result.resource_tree


@pytest.mark.parametrize('worker_count', [1, 4])
def test_multiple_roots(worker_count):
    states = {'test/sample/subject.tests/test_second': 'resolved'}
    constructors = {'sample:subject': {'root:Group.first': 'common', 'root:Group.second': 'common'}}
    _compile_and_check('multiple_roots', states, worker_count=worker_count, expected_constructors=constructors)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_broken_previous_output(worker_count):
    workspace, tree = _workspace('multiple_roots')
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    clean = compile_resources(workspace.projects, tree, worker_count)
    assert clean.succeeded, clean.errors
    assert clean.resource_tree == _expected_tree(tree)

    # Keep invalid YAML out of the rc_test project's own boot resources.
    broken = b'# Automatically generated file. Do not edit.\r\n\r\ndefinitions: [\n'
    tree['sample']['subject.resources.yaml',] = broken
    rebuilt = compile_resources(workspace.projects, tree, worker_count)
    assert rebuilt == clean
    assert tree['sample']['subject.resources.yaml',] == broken
    _load_resources(workspace, _with_output(tree, rebuilt))


def test_longer_header_comment_is_manual():
    workspace, tree = _workspace('manual_module_import')
    tree['sample']['lib.resources.yaml',] = (
        b'# Automatically generated file. Do not edit. This was the old header.\n'
        + tree['sample']['lib.resources.yaml',])
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    result = compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert result.succeeded, result.errors
    assert result.resource_tree == _expected_tree(tree)
    resources, web = _load_resources(workspace, _with_output(tree, result))
    user = resources['sample', ('user',), 'user.module']
    lib, = user.imports.pyobj
    assert web.summon(lib.resource) == resources['sample', ('lib',), 'lib.module']


def test_manual_reference_to_generated_module():
    workspace, tree = _workspace('multiple_roots')
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    tree['sample']['manual.resources.yaml',] = dedent('''\
        definitions:
          module_name.attr:
            type: builtin:type:attribute
            value:
              object: subject:subject.module
              attr_name: __name__
        ''').encode()
    message = '@sample:manual: Manual resources cannot reference generated resources: sample:subject:subject.module'
    with pytest.raises(ValueError) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == message

    tree['sample']['subject.resources.yaml',] = tree['sample']['subject.resources.expected.yaml',]
    with pytest.raises(ValueError) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == message


def test_manual_reference_to_generated_type_through_alias():
    workspace, tree = _workspace('output_recovery')
    tree['sample']['manual.resources.yaml',] = dedent('''\
        definitions:
          instance:
            type: lib:subject:common.service.t
            value: {}
        ''').encode()
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    with pytest.raises(ValueError) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == (
        '@sample:manual: Manual resources cannot reference generated resources: lib:subject:common.service.t')


def test_manual_resource_cannot_read_generated_file_as_data():
    workspace, tree = _workspace('multiple_roots')
    tree['sample']['subject.resources.yaml',] = tree['sample']['subject.resources.expected.yaml',]
    tree['sample']['manual.resources.yaml',] = dedent('''\
        definitions:
          data:
            type: builtin:type:file_data
            value:
              file_name: subject.resources.yaml
        ''').encode()
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    with pytest.raises(ValueError) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == (
        '@sample:manual: Manual resources cannot reference generated resources: sample:subject.resources.yaml')


@pytest.mark.parametrize('worker_count', [1, 4])
def test_rebuild_after_provider_removes_root(worker_count):
    workspace, tree = _workspace('output_recovery')
    inputs = RESOURCES_ROOT / 'output_recovery'
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    output = ('subject.resources.yaml',)
    tests = ('subject.tests.dyn.py',)
    original_tests = tree['sample'][tests]

    first = compile_resources(workspace.projects, tree, worker_count)
    assert first.succeeded, first.errors
    tree = _with_output(tree, first)
    _load_resources(workspace, tree)
    assert b'base: lib:subject:common.service.t' in tree['sample'][output]

    tree['library']['subject.dyn.py',] = b'value = 1\n'
    tree['sample'][tests] = (inputs / 'failing.tests.dyn.py').read_bytes()
    failed = compile_resources(workspace.projects, tree, worker_count)
    assert 'test/sample/subject.tests/test_failure/0' in failed.errors
    assert set(failed.resource_tree) == {'library'}
    tree = _with_output(tree, failed)
    assert b'common.service.t' not in tree['library'][output]
    with pytest.raises(RuntimeError, match='Missing: lib:subject:common.service.t'):
        _load_resources(workspace, tree)

    tree['sample'][tests] = original_tests
    repaired = compile_resources(workspace.projects, tree, worker_count)
    assert repaired.succeeded, repaired.errors
    assert repaired.resource_tree['sample'][output] == tree['sample']['subject.resources.expected.yaml',]
    _load_resources(workspace, _with_output(tree, repaired))


@pytest.mark.parametrize('worker_count', [1, 4])
def test_constructor_failure_discards_partial_roots(worker, monkeypatch, worker_count):
    workspace, tree = _workspace('output_recovery')
    compile_resources = worker.pyobj('rc_test:boot:boot.attr')
    constructor = worker.pyobj('rc_test:test_constructors:test_constructors.module').TestConstructor
    original = constructor.resource_roots

    def roots(self, module):
        yield from original(self, module)
        if self.path.project == 'library':
            raise RuntimeError('failed after yielding common')

    monkeypatch.setattr(constructor, 'resource_roots', roots)
    result = compile_resources(workspace.projects, tree, worker_count)
    assert result.errors == {'project/library': 'RuntimeError: failed after yielding common'}
    assert result.target_states['module/compiled/library/subject'].name == 'RESOLVED'
    assert result.target_states['project/library'].name == 'FAILED'
    assert not result.succeeded
    # Without the library's partial root the sample defines common locally.
    assert result.resource_tree == _expected_tree(tree)
    _load_resources(workspace, _with_output(tree, result))


@pytest.mark.parametrize('worker_count', [1, 4])
def test_root_collision(worker_count):
    states = {
        'module/compiled/broken/subject': 'resolved',
        'project/broken': 'failed',
        'project/consumer': 'failed',
        'project/downstream': 'failed',
        'project/independent': 'resolved',
        }
    errors = {
        'project/broken': (
            "Name broken:subject:same.service.t is derived for two pieces:"
            " builtin.record_mt(module_name='subject', name='same', base=None, fields=())"
            " and builtin.record_mt(module_name='subject', name='same', base=ref("),
        'project/consumer': "Unavailable generated resources from ['broken']",
        'project/downstream': "Unavailable generated resources from ['consumer']",
        }
    _compile_and_check('root_collision', states, errors, worker_count=worker_count)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_constructors(worker_count):
    states = {
        'test/sample/constructors.tests/test_first': 'resolved',
        'test/sample/constructors.tests/test_repeat': 'resolved',
        'test/sample/constructors.tests/test_async': 'resolved',
        'test/sample/constructors.tests/test_generator': 'resolved',
        'test/sample/constructors.tests/test_async_generator': 'resolved',
        }
    expected = {
        'sample:first': {'declare:value': 'declared', 'call:value': 'first'},
        'sample:second': {'declare:value': 'declared', 'call:value': 'second'},
        }
    _compile_and_check('constructors', states, worker_count=worker_count, expected_constructors=expected)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_constructors_only_from_own_project(worker_count):
    states = {
        'import/sample/subjects.tests/1': 'resolved',
        'test/sample/subjects.tests/test_both': 'resolved',
        }
    expected = {
        'library:subject': {'declare:value': 'declared'},
        'sample:subject': {'declare:value': 'declared', 'call:value': 'local'},
        }
    _compile_and_check('constructor_projects', states, worker_count=worker_count, expected_constructors=expected)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_constructor_conflict(worker_count):
    states = {
        'import/sample/subject/1': 'failed',
        'module/compiled/sample/subject': 'failed',
        }
    errors = {'import/sample/subject/1': "Conflicting constructor sample:subject: 'call:value'"}
    _compile_and_check('constructor_conflict', states, errors, worker_count=worker_count, expected_constructors={})


@pytest.mark.parametrize('worker_count', [1, 4])
def test_constructor_import_cache(worker_count):
    states = {
        'test/sample/import_cache.tests/test_0': 'resolved',
        'test/sample/import_cache.tests/test_1': 'resolved',
        'test/sample/import_cache.tests/test_2': 'resolved',
        'test/sample/import_cache.tests/test_3': 'resolved',
        }
    expected = {
        'sample:subject': {
            'declare:import_only': 'declared',
            'call:import_only': 'ok',
            'declare:f0': 'declared',
            'declare:f1': 'declared',
            'declare:f2': 'declared',
            'declare:f3': 'declared',
            'call:f0': 'ok',
            'call:f1': 'ok',
            'call:f2': 'ok',
            'call:f3': 'ok',
            },
        'sample:other': {'declare:value': 'declared', 'call:value': 'ok'},
        }
    _compile_and_check('constructor_import_cache', states, worker_count=worker_count, expected_constructors=expected)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_markers(worker_count):
    states = {
        'test/sample/marked.tests/test_tested_module_markers': 'resolved',
        }
    _compile_and_check('markers', states, worker_count=worker_count)


def test_unknown_marker_fails_only_active_module():
    states = {
        'import/sample/unknown/0': 'resolved',
        'import/sample/unknown/1': 'failed',
        'import/sample/valid/0': 'resolved',
        }
    errors = {
        'import/sample/unknown/1': "Unknown marker 'test.missing' for module sample:unknown",
        }
    _compile_and_check('marker_unknown', states, errors)


def test_marker_state_is_cleaned_after_incomplete_import():
    states = {
        'import/sample/a_incomplete/0': 'resolved',
        'import/sample/a_incomplete/1': 'resolved',
        'import/sample/z_valid/0': 'resolved',
        'module/compiled/sample/a_incomplete': 'resolved',
        'module/compiled/sample/z_valid': 'resolved',
        }
    _compile_and_check('marker_incomplete', states)


def test_marker_state_is_cleaned_between_test_jobs():
    states = {
        'test/sample/subject.tests/test_a_incomplete': 'failed',
        'test/sample/subject.tests/test_a_incomplete/1': None,
        'test/sample/subject.tests/test_b_failure': 'failed',
        'test/sample/subject.tests/test_c_success': 'resolved',
        }
    errors = {
        'test/sample/subject.tests/test_a_incomplete/0': 'code.late while running a test. Move the import to the module header.',
        'test/sample/subject.tests/test_b_failure/0': 'Test failed: RuntimeError: expected test failure',
        }
    _compile_and_check('marker_test_isolation', states, errors)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_probes(worker_count):
    states = {
        'import/sample/subject/0': 'resolved',
        'import/sample/subject/1': 'resolved',
        'module/compiled/sample/subject': 'resolved',
        'test/sample/subject.tests/test_cached_probe': 'resolved',
        'test/sample/subject.tests/test_bound_probes': 'resolved',
        'test/sample/subject.tests/test_sync_wrapped': 'resolved',
        'test/sample/subject.tests/test_async_wrapped': 'resolved',
        'test/sample/subject.tests/test_generator_wrapped': 'resolved',
        'test/sample/subject.tests/test_async_generator_wrapped': 'resolved',
        }
    _compile_and_check('probes', states, worker_count=worker_count)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_probe_import_retries(worker_count):
    states = {
        'import/sample/provider/1': 'resolved',
        'import/sample/provider.tests/0': 'resolved',
        'import/sample/provider.tests/1': 'resolved',
        'import/sample/provider.tests/2': 'resolved',
        'test/sample/provider.tests/test_ok': 'resolved',
        }
    _compile_and_check('probe_import_retries', states, worker_count=worker_count)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_probe_job_isolation(worker_count):
    states = {
        'import/sample/a_incomplete/1': 'resolved',
        'import/sample/a_incomplete/2': 'resolved',
        'import/sample/b_failure/1': 'failed',
        'test/sample/subject.tests/test_a_incomplete': 'failed',
        'test/sample/subject.tests/test_a_incomplete/1': None,
        'test/sample/subject.tests/test_b_failure': 'failed',
        'test/sample/subject.tests/test_c_success': 'resolved',
        'test/sample/subject.tests/test_generator': 'failed',
        'test/sample/subject.tests/test_async_generator': 'failed',
        'test/sample/subject.tests/test_params': 'failed',
        }
    errors = {
        'import/sample/b_failure/1': 'expected import failure',
        'test/sample/subject.tests/test_a_incomplete/0': 'code.late while running a test. Move the import to the module header.',
        'test/sample/subject.tests/test_b_failure/0': 'RuntimeError: expected test failure',
        'test/sample/subject.tests/test_generator/0': 'RuntimeError: generator exhausted',
        'test/sample/subject.tests/test_async_generator/0': 'RuntimeError: async generator exhausted',
        'test/sample/subject.tests/test_params/0':
            'Fixtures are not supported yet; test has params: first, second, third',
        }
    _compile_and_check('probe_isolation', states, errors, worker_count=worker_count)


def test_empty_module():
    _compile_and_check('empty_module')


def test_generated_resources_without_source():
    workspace = Workspace.from_yaml_file(RESOURCES_ROOT / 'empty_module' / 'workspace.yaml')
    tree = workspace.load_file_tree()
    tree['sample']['old', 'a_module.resources.yaml'] = tree['sample']['a_module.resources.expected.yaml',]
    compile_resources = boot(PROJECTS_PATH, 'rc_test:boot:boot.attr')
    with pytest.raises(ValueError) as error:
        compile_resources(workspace.projects, tree, DEFAULT_WORKER_COUNT)
    assert str(error.value) == 'Generated file sample:old/a_module.resources.yaml has no source old/a_module.dyn.py'


@pytest.mark.parametrize('worker_count', [1, 4])
def test_test_module_imports_are_rejected(worker_count):
    states = {
        'imports/sample': 'resolved',
        'module/compiled/sample/code_import': 'failed',
        'module/test/sample/code_import.tests': 'failed',
        'test/sample/code_import.tests/test_import': 'failed',
        'import/sample/code_import_retry.tests/0': 'resolved',
        'import/sample/code_import_retry.tests/1': 'failed',
        'module/test/sample/code_import_retry.tests': 'failed',
        'import/sample/retry_import/1': 'failed',
        'module/test/sample/test_as_subject.tests': 'failed',
        'test/sample/test_as_subject.tests/test_checks': 'failed',
        'test/sample/checks/test_ok': 'resolved',
        }
    errors = {
        'module/compiled/sample/code_import': 'Test module sample:checks cannot be imported as code',
        'import/sample/retry_import/1': 'Test module sample:checks cannot be imported as code',
        'module/test/sample/test_as_subject.tests': 'Test module sample:checks cannot be imported as tested code',
        }
    _compile_and_check('test_module_imports', states, errors, worker_count=worker_count)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_module_classification_across_projects(worker_count):
    states = {
        'module/compiled/sample/helper': 'resolved',
        'module/compiled/downstream/use': 'resolved',
        'project/downstream': 'failed',
        'project/independent': 'resolved',
        'module/compiled/library/subject': 'resolved',
        'project/library': 'resolved',
        'project/sample': 'failed',
        'test/library/subject.tests/test_value': 'resolved',
        'import/sample/consumer.tests/1': 'resolved',
        'module/test/sample/consumer.tests': 'resolved',
        'test/sample/consumer.tests/test_ok': 'resolved',
        'test/sample/consumer.tests/test_consumer_needs_web': 'failed',
        }
    errors = {
        'test/sample/consumer.tests/test_consumer_needs_web/0': 'consumer expected web',
        'project/downstream': "Unavailable generated resources from ['sample']",
        }
    _compile_and_check('classification_projects', states, errors, worker_count=worker_count)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_failed_importing_project_preserves_provider_resources(worker_count):
    states = {
        'import/sample/broken/0': 'failed',
        'imports/sample': 'failed',
        'module/test/sample/consumer.tests': None,
        'module/compiled/library/subject': 'resolved',
        'project/library': 'resolved',
        'project/sample': 'failed',
        'module/compiled/independent/other': 'resolved',
        }
    errors = {'import/sample/broken/0': 'broken first import'}
    _compile_and_check('classification_failed_importer', states, errors, worker_count=worker_count)


def test_code_import():
    _compile_and_check('code_import')


def test_code_paths():
    _compile_and_check('code_paths')


# Modules 2 and 3 use imported objects at import time; they are imported again
# with those imports resolved to real modules.
def test_code_import_incomplete():
    _compile_and_check('code_import_incomplete')


# Test module imports tested modules with 'tested.code' prefix, so it is a test one, giving no resources.
# Tested module_3 imports tested module_1, and untested module_4.
def test_test_collection():
    test_states = {
        'test/sample/modules.tests/test_fn_1': 'resolved',
        'test/sample/modules.tests/test_fn_2': 'resolved',
        'test/sample/modules.tests/test_both_fns': 'resolved',
        'test/sample/modules.tests/test_fn_3': 'resolved',
        'test/sample/modules.tests/test_async': 'resolved',
        'test/sample/modules.tests/test_generator': 'resolved',
        'test/sample/modules.tests/test_async_generator': 'resolved',
        'test/sample/modules.tests/test_code_used_by_run': 'resolved',
        'test/sample/modules.tests/test_code_used_by_run/0': 'resolved',
        'test/sample/modules.tests/test_code_used_by_run/1': None,
        }
    _compile_and_check('test_collection', test_states)


@pytest.mark.parametrize('worker_count', [1, 4])
def test_mixed_code_imports_fail_on_the_observing_attempt(worker_count):
    states = {
        'import/sample/manual.tests/0': 'failed',
        'import/library/mixed_retry.tests/0': 'resolved',
        'import/library/mixed_retry.tests/1': 'failed',
        'test/library/mixed_imports.tests/test_mixed_import_in_subject': 'failed',
        'test/library/mixed_imports.tests/test_code_alias_of_tested_module': 'failed',
        'test/library/mixed_imports.tests/test_code_alias_of_tested_module/1': None,
        'test/library/mixed_imports.tests/test_unforced_code_alias': 'failed',
        'test/library/mixed_imports.tests/test_unforced_code_alias/1': None,
        'test/library/mixed_imports.tests/test_tested_alias_of_plain_module': 'failed',
        'test/library/mixed_imports.tests/test_tested_alias_of_plain_module/1': None,
        }
    mixed_module_1 = 'library:mixed_imports.tests imports library:module_1 through both code and tested.code'
    errors = {
        'import/sample/manual.tests/0':
            'sample:manual.tests imports library:manual through both code and tested.code',
        'import/library/mixed_retry.tests/1':
            'library:mixed_retry.tests imports library:module_1 through both code and tested.code',
        'test/library/mixed_imports.tests/test_mixed_import_in_subject/0':
            'library:module_1 imports library:manual through both code and tested.code',
        'test/library/mixed_imports.tests/test_code_alias_of_tested_module/0': mixed_module_1,
        'test/library/mixed_imports.tests/test_unforced_code_alias/0': mixed_module_1,
        'test/library/mixed_imports.tests/test_tested_alias_of_plain_module/0':
            'library:mixed_imports.tests imports library:manual through both code and tested.code',
        }
    _compile_and_check('mixed_module_imports', states, errors, worker_count=worker_count)


# Tests use a module not tested by their test module import, so fail.
# Failed tests fail module_1 they test, and so its project: no resources are produced.
def test_tested_used_by_test_run():
    test_states = {
        'test/sample/late.tests/test_async': 'failed',
        'test/sample/late.tests/test_generator': 'failed',
        'test/sample/late.tests/test_async_generator': 'failed',
        'test/sample/late.tests/test_unforced_subject': 'failed',
        'test/sample/late.tests/test_late_manual': 'failed',
        }
    undeclared_module_2 = (
        'This test uses sample:module_2, but sample:late.tests did not declare it as a test subject.'
        ' Add `from .tested.code import module_2` at module level.')
    errors = {
        'test/sample/late.tests/test_async/0': undeclared_module_2,
        'test/sample/late.tests/test_generator/0': undeclared_module_2,
        'test/sample/late.tests/test_async_generator/0': undeclared_module_2,
        'test/sample/late.tests/test_unforced_subject/0': undeclared_module_2,
        'test/sample/late.tests/test_late_manual/0':
            'This test uses sample:manual, but sample:late.tests did not declare it as a test subject.'
            ' Add `from .tested.code import manual` at module level.',
        }
    _compile_and_check('tested_used_by_test_run', test_states, errors)


# First import attempts are incomplete before tested imports, which later attempts find, so they fail.
def test_tested_imported_late():
    states = {
        'import/sample/late_compiled/1': 'failed',
        'import/sample/late_import.tests/1': 'failed',
        }
    _compile_and_check('tested_imported_late', states, {
        'import/sample/late_compiled/1': "Tested modules are imported by import attempt #1 only: tested.code.module_1.",
        'import/sample/late_import.tests/1':
            "Tested modules are imported by import attempt #1 only: tested.code.module_2.",
        })


# Late imports fail their own test, even when sibling tests reuse the worker.
@pytest.mark.parametrize('worker_count', [1, 4])
def test_tested_import_used_by_test_run(worker_count):
    states = {
        'test/sample/lazy.tests/test_fn': 'failed',
        'test/sample/lazy.tests/test_unforced_dependency': 'failed',
        'test/sample/lazy.tests/test_forced_import': 'failed',
        'test/sample/lazy.tests/test_forced_import/1': None,
        'test/sample/lazy.tests/test_unforced_import': 'failed',
        'test/sample/lazy.tests/test_dotted_import': 'failed',
        'test/sample/lazy.tests/test_missing_import': 'failed',
        'test/sample/lazy.tests/test_cached_htypes_import': 'failed',
        'test/sample/lazy.tests/test_import_before_failure': 'failed',
        'test/sample/lazy.tests/test_declared_import': 'resolved',
        }
    _compile_and_check('tested_import_used_by_test_run', states, {
        'test/sample/lazy.tests/test_forced_import/0':
            'sample:lazy.tests first imports code.module_1 while running a test. Move the import to the module header.',
        'test/sample/lazy.tests/test_unforced_import/0':
            'sample:lazy.tests first imports code.module_1 while running a test. Move the import to the module header.',
        'test/sample/lazy.tests/test_dotted_import/0': 'Move the import to the module header.',
        'test/sample/lazy.tests/test_cached_htypes_import/0': 'Move the htypes import to the module header.',
        'test/sample/lazy.tests/test_missing_import/0':
            'Module not found for import: code.nonexistent. Move the import to the module header.',
        'test/sample/lazy.tests/test_import_before_failure/0':
            'sample:lazy.tests first imports code.module_1 while running a test. Move the import to the module header.',
        'test/sample/lazy.tests/test_fn/0':
            "Tested module sample:lazy uses code.module_1.fn_1 when the test runs, but not when it is imported",
        'test/sample/lazy.tests/test_unforced_dependency/0':
            "Tested module sample:lazy uses code.module_1 when the test runs, but not when it is imported",
        }, worker_count=worker_count)


def test_cycle_between_recorded_subjects(caplog):
    left = 'module/compiled/sample/left'
    right = 'module/compiled/sample/right'
    states = {
        'import/sample/cycle.tests/0': 'resolved',
        'import/sample/cycle_retry.tests/0': 'resolved',
        'import/sample/cycle_retry.tests/1': 'failed',
        'module/test/sample/cycle.tests': 'failed',
        'test/sample/cycle.tests/test_pair': 'failed',
        left: 'failed',
        right: 'failed',
        }
    message = f"Dependency cycle: {left} -> {right} -> {left}"
    errors = {left: [message], right: [message]}
    _compile_and_check('tested_import_cycle', states, errors, [([left, right, left], None)])
    # One log per compile, even though both members carry the message.
    assert [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR] == [message, message]


# Tested module imports another tested one through an untested one: a dependency cycle, failing them all.
def test_tested_imported_indirectly():
    subject = 'module/compiled/sample/module_b'
    untested = 'module/compiled/sample/module_c'
    checks = 'module/test/sample/indirect.tests'
    test = 'test/sample/indirect.tests/test_fn'
    run = f'{test}/0'
    states = {
        test: 'failed',
        'module/compiled/sample/module_a': 'failed',
        subject: 'failed',
        }
    hint = (
        "Tested module sample:module_b is imported by tested module sample:module_a"
        " through untested module sample:module_c. Being complete, sample:module_c requires complete"
        " sample:module_b, which waits for its tests. Tested modules may import each other only directly")
    module_cycle = [subject, checks, untested, subject]
    run_cycle = [subject, test, run, checks, untested, subject]
    module_error = f"Dependency cycle: {' -> '.join(module_cycle)}. {hint}"
    run_error = f"Dependency cycle: {' -> '.join(run_cycle)}. {hint}"
    errors = {
        subject: [module_error, run_error],
        checks: [module_error, run_error],
        untested: [module_error, run_error],
        test: [run_error],
        run: [run_error],
        }
    _compile_and_check('tested_imported_indirectly', states, errors, [(module_cycle, hint), (run_cycle, hint)])


# Whether a module is a test one is decided by its tested code imports, not by its name.
def test_test_module_by_imports():
    states = {
        'module/compiled/sample/plain.tests': 'resolved',
        'test/sample/checks/test_fn_1': 'resolved',
        }
    _compile_and_check('test_module_by_imports', states)


# Import of a module not found fails the importing module, not the whole compile.
def test_code_import_missing():
    states = {
        'import/sample/user/0': 'failed',
        }
    _compile_and_check('code_import_missing', states, {
        'import/sample/user/0': "sample:user: Module not found for import: code.missing",
        })


# Manual module is imported by its module resource, as written; tests of its importers get it too.
def test_manual_module_import():
    states = {
        'module/manual/sample/lib': 'resolved',
        'module/compiled/sample/user': 'resolved',
        'test/sample/user.tests/test_fn': 'resolved',
        }
    _compile_and_check('manual_module_import', states)


# Manual resources without a module resource can not be imported; their import fails the importing module.
def test_manual_module_no_resource():
    states = {
        'import/sample/user/0': 'failed',
        }
    _compile_and_check('manual_module_no_resource', states, {
        'import/sample/user/0': "sample:user: Manual module has no settings.module resource for import: code.settings",
        })


# Manual module is tested as it is: it is not compiled, so there is nothing to record its uses for.
def test_manual_module_tested():
    states = {
        'module/manual/sample/lib': 'resolved',
        'module/test/sample/lib.tests': 'resolved',
        'test/sample/lib.tests/test_fn': 'resolved',
        }
    _compile_and_check('manual_module_tested', states)


# Types are imported as htypes.<type module name>.<type name>, type module is found nearest to the importer.
# All types seen by a module are given to its imports and test runs, so using types never makes them incomplete:
# each is run once. Tested module shapes gets the line type only in a function, so only the test run finds it is used.
def test_type_import():
    states = {
        'import/sample/shapes/0': 'resolved',
        'import/sample/shapes/1': None,
        'module/compiled/sample/shapes': 'resolved',
        'module/compiled/sample/sub/nested': 'resolved',
        'test/sample/shapes.tests/test_line_to': 'resolved',
        'test/sample/shapes.tests/test_line_to/0': 'resolved',
        'test/sample/shapes.tests/test_line_to/1': None,
        }
    _compile_and_check('type_import', states)


# Types of an imported project are imported by its local name and type module path from its root, as code is;
# local type module named like the project shadows it.
def test_type_import_projects():
    states = {
        'module/compiled/sample/drawing': 'resolved',
        'module/compiled/sample/sub/shaded': 'resolved',
        }
    _compile_and_check('type_import_projects', states)


# Type import not resolved fails the importing module.
def test_type_import_missing():
    states = {
        'import/sample/no_module/0': 'failed',
        'import/sample/no_type/0': 'failed',
        'import/sample/no_type_name/0': 'failed',
        }
    _compile_and_check('type_import_missing', states, {
        'import/sample/no_module/0': "sample:no_module: Type module not found for import: htypes.missing.point",
        'import/sample/no_type/0':
            "sample:no_type: Type module sample:sample.t has no type missing for import: htypes.sample.missing",
        'import/sample/no_type_name/0': "sample:no_type_name: Type name is missing for import: htypes.sample",
        })


# Boot services are imported as services.<service name>, usually by from .services import (...).
# All are given to imports and test runs up front, like types, so using them never makes them incomplete:
# each is run once. Tested module codec uses web only in a function, so only the test run finds it is used.
def test_boot_service_import():
    states = {
        'import/sample/codec/0': 'resolved',
        'import/sample/codec/1': None,
        'module/compiled/sample/codec': 'resolved',
        'module/compiled/sample/sub/registry': 'resolved',
        'boot_service/mosaic': 'resolved',
        'boot_service/pyobj_creg': 'resolved',
        'boot_service/web': 'resolved',
        'test/sample/codec.tests/test_load': 'resolved',
        'test/sample/codec.tests/test_load/0': 'resolved',
        'test/sample/codec.tests/test_load/1': None,
        }
    _compile_and_check('boot_service_import', states)


# Boot service import not resolved fails the importing module.
def test_boot_service_import_missing():
    states = {
        'import/sample/user/0': 'failed',
        }
    _compile_and_check('boot_service_import_missing', states, {
        'import/sample/user/0': "sample:user: Boot service not found for import: services.missing",
        })
