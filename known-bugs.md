# Known bugs

Bugs noticed while working on something else and left unfixed. Remove an entry once it is fixed.
Bugs already marked with a TODO in the code are not listed here.

## boot

- **Conflicting declarations can overwrite a type's reverse mapping.**
  With `boot_services().pyobj_creg`, animate `exception_mt('same', 'Error', None, ())`
  then `exception_mt('same', 'Other', None, ())`. The second declaration is
  accepted and `hyperapp/boot/cached_code_registry.py:actor_to_piece` returns
  its description for the first type. Distinct IDs now reverse correctly.
  (Reproduced 2026-12-27.)

## base

- **The dynamic bundler tests still expect the old bundle API and type order.**
  `hyperapp/base/bundler.tests.dyn.py` is blocked by `@mark.fixture.obj` in RC.
  With dependencies supplied directly, all six tests pass a list to `bundler()`,
  which takes a single ref. The first also reads `bundle.roots` instead of `bundle.root`.
  After adapting those calls, three tests still require base or field types before
  their enclosing type. `hyperapp/base/test/test_bundler.py` checks that all required
  types precede the value instead. A second `test_size_limit` shadows the first.
  (Found 2026-12-17.)

- **An early spawn failure can hang worker startup.**
  `hyperapp/base/subprocess/subprocess.dyn.py:_subprocess_running` blocked inside
  `process.start()` writing the RC bundle after the spawned Python 3.11 interpreter
  failed to load `<stdin>` and exited. This occurs before `subprocess_workers_running`
  registers the process sentinel. (Found 2026-12-16.)
