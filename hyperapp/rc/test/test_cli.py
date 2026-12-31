import shutil
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from unittest.mock import Mock

import pytest

from hyperapp.boot.boot import boot
from hyperapp.boot.resource.workspace import Workspace

from worker_job_support import worker

TEST_DIR = Path(__file__).resolve().parent
HYPERAPP_DIR = TEST_DIR.parents[1]


def test_invalid_workspace_fails_before_reading_projects(tmp_path, monkeypatch, caplog):
    path = tmp_path / 'workspace.yaml'
    path.write_text(dedent('''\
        projects:
          right:
            path: right
            local_name: right
          consumer:
            path: consumer
            local_name: lib
            imports:
              lib: right
        '''))
    main = boot(HYPERAPP_DIR / 'projects.yaml', 'rc:main:main.attr')
    load_tree = Mock()
    monkeypatch.setattr(Workspace, 'load_file_tree', load_tree)
    assert main([], Mock(), Mock(), [str(path)]) == 1
    load_tree.assert_not_called()
    assert "Project 'consumer': Ambiguous project alias 'lib': 'consumer' and 'right'" in caplog.messages


@pytest.mark.parametrize('content', [
    'definitions: {}\n',
    '# Automatically generated file. Do not edit.\n',
    ])
def test_type_suffix_rejected_before_starting_workers(worker, tmp_path, caplog, content):
    workspace = shutil.copytree(TEST_DIR / 'resources' / 'empty_module', tmp_path / 'workspace')
    (workspace / 'old.t.resources.yaml').write_text(content)
    start_workers = Mock()
    setup_system = worker.pyobj('base:system/system:system.module').setup_system
    service_creg = setup_system(
        [worker.piece('base:config:config'), worker.piece('rc:config:config')],
        {worker.piece('base:subprocess/worker:subprocess_workers_running.service'): start_workers})
    main = service_creg.animate(worker.piece('rc:main:main.service'))
    assert main([str(workspace / 'workspace.yaml')]) == 1
    start_workers.assert_not_called()
    assert 'sample:old.t.resources.yaml: The .t suffix is reserved for type modules (.types)' in caplog.messages


def test_failed_build_exits_nonzero_after_writing_available_resources(tmp_path):
    workspace = shutil.copytree(TEST_DIR / 'resources' / 'classification_projects', tmp_path / 'workspace')
    orphan = b'# Automatically generated file. Do not edit.\ninvalid: ['
    (workspace / 'library/old.resources.yaml').write_bytes(orphan)
    (workspace / 'sample/old.resources.yaml').write_bytes(orphan)
    result = subprocess.run([
        sys.executable, '-m', 'hyperapp.boot.boot', str(HYPERAPP_DIR / 'projects.yaml'), 'rc:boot:boot.attr',
        str(workspace / 'workspace.yaml'), '--workers', '1',
        ], cwd=HYPERAPP_DIR.parent, capture_output=True, text=True)
    assert result.returncode == 1, (result.stderr, result.stdout[-2000:])
    assert not (workspace / 'library/old.resources.yaml').exists()
    assert (workspace / 'sample/old.resources.yaml').read_bytes() == orphan
    assert not (workspace / 'downstream/use.resources.yaml').exists()
    assert (workspace / 'library/subject.resources.yaml').read_bytes() == (
        workspace / 'library/subject.resources.expected.yaml').read_bytes()


def test_remove_last_module(worker, tmp_path):
    workspace = shutil.copytree(TEST_DIR / 'resources' / 'empty_module', tmp_path / 'workspace')
    (workspace / 'a_module.dyn.py').unlink()
    old = workspace / 'a_module.resources.yaml'
    old.write_text('# Automatically generated file. Do not edit.')
    manual = workspace / 'manual.resources.yaml'
    manual.write_text('definitions: {}\n')
    setup_system = worker.pyobj('base:system/system:system.module').setup_system
    service_creg = setup_system([worker.piece('base:config:config'), worker.piece('rc:config:config')])
    main = service_creg.animate(worker.piece('rc:main:main.service'))
    assert main([str(workspace / 'workspace.yaml'), '--workers', '1']) == 0
    assert not old.exists()
    assert manual.read_text() == 'definitions: {}\n'
