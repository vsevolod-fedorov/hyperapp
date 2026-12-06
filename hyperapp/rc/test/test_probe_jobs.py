import gc
import logging

import pytest

from worker_job_support import TEST_DIR, import_item, mark_cfg_items, recorded_module_piece, run_job, worker


SOURCES_DIR = TEST_DIR / 'resources' / 'probe_jobs'


def _source(name):
    return (SOURCES_DIR / f'{name}.dyn.py').read_text()


def _import(worker, source, *, name='subject', cfg_items=None):
    job = worker.pyobj('rc:job/import.t:import_job')(
        target='job', path=worker.Path('sample', (name,)).piece,
        source=source, cfg_items=mark_cfg_items(worker) if cfg_items is None else cfg_items)
    return run_job(worker, worker.imports.run_import_job, job)


def _test(worker, source, function, *, name='subject', cfg_items=None):
    job = worker.pyobj('rc:job/test.t:test_job')(
        target='job', path=worker.Path('sample', (name,)).piece, function=function,
        source=source, cfg_items=mark_cfg_items(worker) if cfg_items is None else cfg_items)
    return run_job(worker, worker.tests.run_test_job, job)


def test_probe_error_fails_import(worker):
    result = _import(worker, _source('import_wrapper_cycle'))
    assert isinstance(result, worker.imports.htypes.import_job.failed_result)
    assert 'Wrapper cycle' in result.error


# Discovery needs the underlying function, but execution must call the
# decorated test so its probes run.
def test_cached_wrapped_tests_metadata_and_execution(worker):
    source = _source('wrapped.tests')
    imported = _import(worker, source)
    assert isinstance(imported, worker.imports.htypes.import_job.succeeded_result)
    functions = {fn.name: fn for fn in imported.test_functions}
    assert {name: (fn.is_async, fn.is_generator) for name, fn in functions.items()} == {
        'test_sync': (False, False),
        'test_async': (True, False),
        'test_generator': (False, True),
        'test_async_generator': (True, True),
        'test_incomplete': (False, False),
        'test_signature': (False, False),
        }
    assert functions['test_signature'].params == ('first', 'second', 'third')

    def run(name, expected_type):
        result = _test(worker, source, functions[name])
        assert isinstance(result, expected_type)
        return result

    job = worker.tests.htypes.test_job
    run('test_sync', job.succeeded_result)
    run('test_async', job.succeeded_result)
    assert 'generator exhausted' in run('test_generator', job.failed_result).error
    assert 'async generator exhausted' in run('test_async_generator', job.failed_result).error
    run('test_incomplete', job.incomplete_result)
    run('test_sync', job.succeeded_result)


def test_cold_import_retry_and_cached_test_share_active_provider(worker):
    provider = recorded_module_piece(worker, 'subject', _source('retry_subject'), mark_cfg_items(worker))
    cfg = (import_item(worker, 'tested.code.subject', provider),)
    source = _source('retry_subject.tests')
    # Simulate an import retry on a worker that has never imported the module
    # under test. Its probes must be active during the test module's import.
    imported = _import(worker, source, name='retry_subject.tests', cfg_items=cfg)
    assert isinstance(imported, worker.imports.htypes.import_job.succeeded_result)
    function, = imported.test_functions
    # Run the test on the same worker. It must reuse the cached module and
    # the same probes, but with fresh job-local state.
    tested = _test(worker, source, function, name='retry_subject.tests', cfg_items=cfg)
    assert isinstance(tested, worker.tests.htypes.test_job.succeeded_result)


@pytest.fixture
def dirty_worker(worker):
    state = worker.service_creg.animate(worker.piece('rc_test:test_probes:state.service'))
    registry_piece = worker.piece('rc_test:test_probes:registry.service')
    registry = worker.service_creg.animate(registry_piece)
    config_creg = worker.service_creg.animate(worker.piece('base:system/system:service_config_creg.service'))
    imports = worker.svc.builtin_name_to_type['imports']
    state.calls.append('worker')
    config_creg.animate(registry_piece).config.clear()
    registry.update_resolved_config({imports: lambda piece: 'worker'})
    yield worker
    assert state.calls == ['worker']
    assert registry.animate(imports(pyobj=(), raw=())) == 'worker'


@pytest.mark.parametrize('program,outcome', [
    ('import_succeeded', 'succeeded'),
    ('import_failed', 'failed'),
    ('import_incomplete', 'incomplete'),
    ])
def test_next_import_has_fresh_services(dirty_worker, program, outcome):
    worker = dirty_worker
    result = _import(worker, _source(program))
    assert isinstance(result, worker.pyobj(f'rc:job/import.t:{outcome}_result'))
    if outcome == 'failed':
        assert 'expected failure' in result.error
    # Different source forces the second import to execute on this worker.
    result = _import(worker, _source('import_next'))
    assert isinstance(result, worker.imports.htypes.import_job.succeeded_result)


@pytest.mark.parametrize('function,outcome', [
    ('test_succeeded', 'succeeded'),
    ('test_failed', 'failed'),
    ('test_incomplete', 'incomplete'),
    ])
def test_cached_probe_uses_fresh_services_after_job_exit(dirty_worker, caplog, function, outcome):
    worker = dirty_worker
    source = _source('isolation.tests')
    imported = _import(worker, source)
    assert isinstance(imported, worker.imports.htypes.import_job.succeeded_result)
    functions = {fn.name: fn for fn in imported.test_functions}
    # Captured LogRecord arguments can otherwise keep services alive after the worker drops them.
    with caplog.at_level(logging.CRITICAL):
        result = _test(worker, source, functions[function])
    assert isinstance(result, worker.pyobj(f'rc:job/test.t:{outcome}_result'))
    if outcome == 'failed':
        assert 'expected failure' in result.error
    gc.collect()
    result = _test(worker, source, functions['test_next'])
    assert isinstance(result, worker.tests.htypes.test_job.succeeded_result)
