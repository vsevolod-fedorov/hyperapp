import asyncio
import builtins
import logging
import traceback
from contextlib import contextmanager

from . import htypes
from .services import (
    pyobj_creg,
    web,
    )
from .code.context import job_active, tested_modules
from .code.ctr_collector import constructor_snapshot, find_collection_error
from .code.path import Path
from .code.import_recorder import (
    enum_import_requirements,
    find_incomplete_error,
    import_recorder_piece,
    recorded_python_module,
    register_import_recorder_pyobj,
    )

log = logging.getLogger(__name__)


def run_test_job(piece, request, import_to_req, marker_registry, subsystem_factory, transport):
    log.info("[%s] Run test job: %s", request, piece)
    path = Path.from_piece(piece.path)
    register_import_recorder_pyobj()
    cfg_items = [web.summon(ref) for ref in piece.cfg_items]
    recorder_piece = import_recorder_piece(piece.path, cfg_items)
    recorder = pyobj_creg.animate(recorder_piece)
    active_modules, tested_recorders = tested_modules(cfg_items)
    # Recorders are cached by their pieces, so this worker may have given them to its previous jobs.
    # Unlike an import job, this reports only the current test's uses, even for its own module:
    # its import requirements are already on the master, and stale uses could fail this test.
    for rec in [recorder, *(rec for path, rec in tested_recorders)]:
        rec.clear_used_imports()
    module_piece = recorded_python_module(piece.path.path[-1], piece.source, recorder_piece)
    # Only recorded local subjects are active. The test module itself made its discoveries on import.
    constructors = ()
    error = None
    try:
        with job_active(subsystem_factory, marker_registry, active_modules) as context:
            try:
                module = pyobj_creg.animate(module_piece)
                owners = {name: active.path for name, active in active_modules.items()}
                owners[module.__name__] = path
                try:
                    with _header_imports_closed(owners):
                        _run_test_fn(getattr(module, piece.function.name), piece.function)
                except ModuleNotFoundError as x:
                    # A dotted relative import can miss Python's module cache before reaching a recorder.
                    for name, owner in owners.items():
                        if x.name and x.name.startswith((name + '.code', name + '.tested')):
                            x.add_note(f"{owner}: Move the import to the module header.")
                            break
                    raise
            except Exception as x:
                if collection_error := find_collection_error(x):
                    raise collection_error
                error = x
            else:
                # Async functions and generators have finished completely before this snapshot.
                constructors = constructor_snapshot(context)
        # Outside the execution handler, so requirement errors are not chained to the test error.
        requirements = tuple(enum_import_requirements(path, recorder, import_to_req))
        tested_requirements = tuple(
            req
            for path, rec in tested_recorders
            for req in enum_import_requirements(path, rec, import_to_req)
            )
    except Exception as x:
        log.exception("Test job error")
        result = htypes.test_job.internal_error_result(
            target=piece.target,
            error=str(x),
            traceback=tuple(traceback.format_tb(x.__traceback__)),
            )
    else:
        result = _test_result(piece, requirements, tested_requirements, constructors, error)
    transport.send_message(request.remote_peer, request.local_identity, result)


@contextmanager
def _header_imports_closed(owners):
    # Python can satisfy `from . import htypes` from the package without invoking a
    # finder or recorder. Check the import statement; ordinary type lookups stay untouched.
    original = builtins.__import__

    def checked_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 1 and globals and globals.get('__package__') in owners:
            if name.split('.', 1)[0] == 'htypes' or (not name and 'htypes' in (fromlist or ())):
                owner = owners[globals['__package__']]
                raise ImportError(f"{owner}: Move the htypes import to the module header.")
        return original(name, globals, locals, fromlist, level)

    builtins.__import__ = checked_import
    try:
        yield
    finally:
        builtins.__import__ = original


def _run_test_fn(fn, function):
    if function.is_async:
        asyncio.run(_run_async_test_fn(fn, function))
    elif function.is_generator:
        for _ in fn():
            pass
    else:
        fn()


async def _run_async_test_fn(fn, function):
    if function.is_generator:
        async for _ in fn():
            pass
    else:
        await fn()


def _test_result(piece, requirements, tested_requirements, constructors, error):
    if error is None:
        return htypes.test_job.succeeded_result(
            target=piece.target,
            requirements=requirements,
            tested_requirements=tested_requirements,
            constructors=constructors,
            )
    if (incomplete := find_incomplete_error(error)) is not None:
        log.info("Test is incomplete: %s", incomplete)
        return htypes.test_job.incomplete_result(
            target=piece.target,
            requirements=requirements,
            tested_requirements=tested_requirements,
            )
    log.info("Test failed: %s", error)
    return htypes.test_job.failed_result(
        target=piece.target,
        requirements=requirements,
        tested_requirements=tested_requirements,
        # Assertion errors have no message, so the exception type is included.
        error=''.join(traceback.format_exception_only(error)).strip(),
        traceback=tuple(traceback.format_tb(error.__traceback__)),
        )
