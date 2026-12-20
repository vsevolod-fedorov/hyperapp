# Known bugs

Bugs noticed while working on something else and left unfixed. Remove an entry once it is fixed.
Bugs already marked with a TODO in the code are not listed here.

## rc

- **Duplicate import keys in workspace YAML silently select the last provider.**
  `hyperapp/boot/resource/workspace.py:Workspace.from_yaml_file` uses `yaml.safe_load`,
  which collapses `lib: left` followed by `lib: right` before workspace validation
  can see the conflict. (Found 2026-12-17.)

- **Literal duplicate keys in resource YAML disappear before registration checks.**
  From source inspection, `hyperapp/boot/resource/resource_module.py:_load_yaml` uses
  `yaml.SafeLoader`, which keeps only the last value of a repeated mapping key.
  A registration check on loaded entries cannot see a repeated identical YAML
  key. (Found 2026-12-17.)

## boot

- **Equal types can lose their original wire description.** Animate
  `exception_mt('left', 'Error', None, ())`, then the same definition in `right`.
  The two types compare equal but reject each other's instances. `actor_to_piece`
  on the first now returns the second description because the reverse cache
  uses equality for hashable actors. (Reproduced 2026-12-20.)

- **Mosaic can return the wrong type for a cached value.** Put `()` with two
  explicit list types with distinct record element types. Both puts return the
  first ref. Also, `web.summon(mosaic.put(5), tString)` returns `5` despite the
  expected type. (Reproduced 2026-12-20.)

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
