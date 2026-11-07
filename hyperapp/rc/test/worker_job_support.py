from pathlib import Path
from types import SimpleNamespace

import pytest

from hyperapp.boot.boot import boot_services, load_projects_resources, parse_path


TEST_DIR = Path(__file__).parent.resolve()


@pytest.fixture
def worker():
    svc = boot_services()
    resources = load_projects_resources(
        svc.pyobj_creg, svc.mosaic, svc.source_path, svc.builtin_name_to_type,
        svc.builtin_name_to_service, svc.resource_type_producer, TEST_DIR / 'projects.yaml')

    def piece(path):
        return resources[parse_path(path)]

    def pyobj(path):
        return svc.pyobj_creg.animate(piece(path))

    service_creg = pyobj('base:system/system:system.module').setup_system([
        piece('base:config:config'),
        piece('rc:job/worker_config:config'),
        piece('rc_test:worker_config:config'),
        ])
    return SimpleNamespace(
        svc=svc, piece=piece, pyobj=pyobj, service_creg=service_creg,
        imports=pyobj('rc:job/import:import.module'),
        tests=pyobj('rc:job/test:test.module'),
        Path=pyobj('rc:path:path.module').Path,
        probe=pyobj('rc:probe:probe.module'),
        mark=pyobj('base:mark:mark.module'),
        recorder=pyobj('rc:import_recorder:import_recorder.module'),
        registry=service_creg.animate(piece('rc:job/marker_registry:marker_registry.service')),
        import_to_req=service_creg.animate(piece('rc:job/import_to_req:import_to_req.service')),
        subsystem_factory=service_creg.animate(piece('base:system/system:subsystem_factory.service')),
        )


def import_item(worker, name, module):
    item = worker.recorder.htypes.import_recorder.import_cfg_item(
        import_path=tuple(name.split('.')), resource=worker.svc.mosaic.put(module))
    return worker.svc.mosaic.put(item)


def mark_cfg_items(worker):
    return (import_item(worker, 'code.base.mark', worker.piece('base:mark:mark.module')),)


def recorded_module_piece(worker, name, source, cfg_items):
    path = worker.Path('sample', tuple(name.split('/')))
    recorder = worker.recorder.import_recorder_piece(
        path.piece, [worker.imports.web.summon(ref) for ref in cfg_items])
    return worker.recorder.recorded_python_module(name, source, recorder)


def run_job(worker, run, job, at_send=None):
    path = worker.Path.from_piece(job.path)
    probe = worker.probe.ProbeBase(path, lambda: None)
    results = []

    def send_message(remote_peer, local_identity, result):
        # Check exit at delivery, even if the job failed during cleanup.
        with pytest.raises(RuntimeError, match='No active probe context'):
            probe.context
        with worker.mark.markers_activated(worker.registry, {}):
            pass
        with pytest.raises(RuntimeError, match='no active job binding'):
            worker.registry.make_marker(('test', 'wrapper'), path)
        if at_send:
            at_send()
        results.append(worker.imports.web.summon(worker.svc.mosaic.put(result)))

    run(job, SimpleNamespace(remote_peer=None, local_identity=None),
        worker.import_to_req, worker.registry, worker.subsystem_factory,
        SimpleNamespace(send_message=send_message))
    result, = results
    return result
