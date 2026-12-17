# Known bugs

Bugs noticed while working on something else and left unfixed. Remove an entry once it is fixed.
Bugs already marked with a TODO in the code are not listed here.

## rc

- **Duplicate import keys in workspace YAML silently select the last provider.**
  `hyperapp/boot/resource/workspace.py:Workspace.from_yaml_file` uses `yaml.safe_load`,
  which collapses `lib: left` followed by `lib: right` before workspace validation
  can see the conflict. (Found 2026-12-17.)

## base

- **An early spawn failure can hang worker startup.**
  `hyperapp/base/subprocess/subprocess.dyn.py:_subprocess_running` blocked inside
  `process.start()` writing the RC bundle after the spawned Python 3.11 interpreter
  failed to load `<stdin>` and exited. This occurs before `subprocess_workers_running`
  registers the process sentinel. (Found 2026-12-16.)
