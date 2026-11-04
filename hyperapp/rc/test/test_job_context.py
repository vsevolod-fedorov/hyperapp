import pytest

from worker_job_support import worker


def test_marker_binding_is_by_service_reference_and_is_detached(worker):
    support = worker.pyobj('rc_test:test_probes:test_probes.module')
    context_module = worker.pyobj('rc:job/context:context.module')
    path = worker.Path('sample', ('subject',))
    with context_module.job_active(worker.subsystem_factory, worker.registry, {}) as context:
        with worker.registry.bound(context.invite) as bound:
            # The marker actor's parameter is 'context', not the service name 'probe_context'.
            marker = bound.make_marker(('test', 'wrapper'), path)
            probe = marker(lambda: 42)
            assert probe.path is path
            assert probe.context is context
            assert context.invite(support.RESOLVER_REF).context is context
            assert probe() == 42
            with pytest.raises(RuntimeError, match="Unknown marker 'test.wrapper.extra'"):
                bound.make_marker(('test', 'wrapper', 'extra'), path)
    with pytest.raises(RuntimeError, match='no active job binding'):
        bound.make_marker(('test', 'wrapper'), path)
    with pytest.raises(RuntimeError, match='no active job binding'):
        worker.registry.make_marker(('test', 'wrapper'), path)


def test_worker_cache_is_not_a_job_service_fallback(worker):
    context_module = worker.pyobj('rc:job/context:context.module')
    piece = worker.piece('base:system/system:config_creg.service')
    worker_only = object()
    worker.service_creg.add_to_cache(piece, worker_only)
    with context_module.job_active(worker.subsystem_factory, worker.registry, {}) as context:
        with pytest.raises(KeyError):
            context.invite(worker.svc.mosaic.put(piece))
    assert worker.service_creg.animate(piece) is worker_only
