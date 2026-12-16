# Known bugs

Bugs noticed while working on something else and left unfixed. Remove an entry once it is fixed.
Bugs already marked with a TODO in the code are not listed here.

## base

- **An early spawn failure can hang worker startup.**
  `hyperapp/base/subprocess/subprocess.dyn.py:_subprocess_running` blocked inside
  `process.start()` writing the RC bundle after the spawned Python 3.11 interpreter
  failed to load `<stdin>` and exited. This occurs before `subprocess_workers_running`
  registers the process sentinel. (Found 2026-12-16.)
