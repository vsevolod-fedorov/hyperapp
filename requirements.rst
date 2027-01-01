Hyperapp requirements
---------------------

These are explicit user decisions, including proposals the user accepted.
They cover boot, base and the resource compiler (RC).
Change them only on user direction. See `design.rst <design.rst>`_ for
derived contracts and rationale, and the `RC migration plan
<hyperapp/rc/migration.rst>`_ for remaining work and acceptance criteria.

RC: build and ownership
+++++++++++++++++++++++

* Use ``commands-1`` as a behavioral reference, not as an implementation
  to restore. Ask the user for explicit confirmation before adopting
  any new requirement or decision inferred from ``commands-1``.
* The default target is ``all``. It depends on every project, and each
  project depends directly or indirectly on every target it owns. Any
  target failure fails ``all`` and the CLI build.
* Report the responsible target's error, including cycles, without
  blaming its dependents.
* Target names are for selection, logs and UI. Only the owning constructor
  or ``ensure`` method defines the format. Code may forward a supplied name
  but must not reconstruct another target's name to find it.
* Only a project's own modules determine its module roles. Wait for all
  its first import attempts before classifying. Never create a compiled
  module target for a test or fixture module, even provisionally.
* Only local tests contribute to a compiled module's resources. Foreign
  tests use the completed module. Their failures fail the build but do
  not suppress the tested project's output.
* Manual modules can be tested without generating or changing their resources.

RC: imports and tests
+++++++++++++++++++++

* One importer cannot use both ``code`` and ``tested.code`` for the same
  module, even through different aliases.
* Declare tested modules on the first import attempt.
* Use the term **tested module** in diagnostics.
* Discover code dependencies during import. A new code import discovered
  while running a test is an error; tell the user to move it to the module
  header.
* On every import attempt, a test module must use each local tested
  module with its recorder and markers active, just as a test job would.
* Support project-qualified type imports.
* Import ``htypes`` at module scope. Looking up ``htypes.<module>.<type>``
  for the first time in a test is allowed.
* Support boot service imports through ``.services``.
* When defining a service function in a test, put the configuration
  parameter before injected service parameters.

Boot and RC: workspace and output
+++++++++++++++++++++++++++++++++

* Reject reserved project names, conflicting aliases and aliases containing
  colons during workspace construction, before reading project files.
  Several aliases may name the same project.
* Accept standard PyYAML last-key-wins behavior for repeated workspace
  and resource mapping keys.
* Generated resource files are outputs only. Match the entire first line
  ``# Automatically generated file. Do not edit.`` and ignore the old body
  even if malformed.
* When a module is deleted or renamed, automatically remove its orphaned
  generated resources only after its project builds successfully. Preserve
  handwritten files and previous output of failed projects.
* Reject manual references to generated dyn resources even on a clean
  build. References to compiled types use the current compilation.
* Reserve the final ``.t`` suffix for type modules. Reject ``*.t.dyn.py``
  and unmarked ``*.t.resources.yaml`` even without a corresponding
  ``.types`` file. Report the project, filename and reason.
* ``load_resources()`` returns ``LoadedResources(resources, sources,
  definitions)``. Retain the decoded definition before resolution and the
  qualified name selected for each original reference spelling in its own
  context. Equal pieces must not erase the selected provider.
* Once the module's import and test dependencies resolve, constructors
  can request additional resources (roots) alongside the module.
* Emit every requested root, even if nothing references it.
* Preserve references to nested children and children shared by several
  roots.
* Emit equal roots at every requested location.
* When referencing a handwritten resource, use its declared name rather
  than deriving a new one.
* Given the same inputs, resource placement must not depend on
  traversal order or worker scheduling.
* Every generated reference must resolve to the intended resource
  when loaded in the referring project's context.
* If two distinct pieces receive the same name in one generated file,
  report the name and both pieces. Fail the owning project and preserve
  independent successful output.

Boot and RC: persistent type identity
+++++++++++++++++++++++++++++++++++++

* Independent authors need not coordinate names. Identically named and
  shaped records and exceptions can be distinct.
* Module names and locations are not part of the type. Moving, copying
  or renaming a module, even across projects, can preserve a type.
* **Runtime equality requires both UUID and declaration to match.**
  Compare kind, declared name, base and ordered field names and types,
  recursively. Same UUID but different descriptions means different
  runtime types. Preserve equality, hashing and ancestry across boots.
* **A UUID identifies an immutable declaration.** Multiple copies of the
  same declaration may share a UUID. Authors must use a new UUID when
  changing a declaration. RC rejects conflicting declarations sharing a
  UUID and reports any changes it detects rather than silently assigning
  a replacement UUID.
* Generate UUIDs, but accept any nonempty colon-free string in ``uuid``.
  Preserve it exactly. Reserve ``builtin:`` and ``definition:`` for
  internal identities. Validate IDs when loading declarations.
* No compatibility with pre-UUID serialized data is required.

Boot and base: runtime types and bundles
++++++++++++++++++++++++++++++++++++++++

* Give generated Python classes stable names across restarts: declared
  name plus an underscore and four hex digits from the identity hash.
  Builtins use their own names. Short-label collisions must be harmless.
* Assume derived types never redeclare inherited fields.
* Assume field mappings are not mutated after construction.
* ``is_record`` can assume a single registry and use object identity for
  the exact check.
* Distinguish equal values with different wire types in Mosaic, including
  incoming capsules. Keep bool and int distinct.
* Preserve builtin self-reference initialization.
* Check expected types on cached and uncached reads.
* The bundler supplies types before instances.

RC: type sources and compilation
++++++++++++++++++++++++++++++++

* Authors put UUIDs directly in handwritten resource YAML. RC does not
  rewrite it.
* For compiled types and services use file-local sidecars, with the
  declared name first, UUID and a fingerprint that detects edits even
  after the original declaration disappears.
* A missing sidecar, entry or UUID normally means a new declaration.
  Allocate a fresh UUID automatically. Check possible renames within the
  same sidecar: an absent new key alongside an unused old one is ambiguous.
  An explicit empty entry confirms an independent addition. Move the
  complete entry to preserve an unchanged declaration.
* Only RC compiles ``.types``. Produce inspectable, marked resource YAML
  with inline IDs.
* Runtime boot loads YAML, never parses type sources, reads sidecars,
  allocates IDs or triggers a build. This applies to RC's own boot too.
* Commit the generated type YAML for ``base`` and ``rc`` so a fresh
  checkout can start before the user runs RC.

Base and RC: markers, probes and constructors
+++++++++++++++++++++++++++++++++++++++++++++

* Outside active modules ``code.mark`` accepts arbitrary attribute chains,
  bare and parameterized decorators and returns the original callable.
* In active modules resolve exact marker paths, report unknown markers
  and support class and function templates with injected services.
* Activate only the selected recorded modules for a job. Use the exact
  dynamic Python module name for activation and project-aware ``Path``
  for ownership.
* Isolate marker dependencies per job. Changes to services and registries,
  including indirect dependencies, must not affect other jobs.
* Preserve nested wrappers, bound receivers and descriptor semantics.
  Put method decorators outside probes.
* Discover the real function's signature and execution mode, but execute
  the wrapper, including for asynchronous and generator tests.
* Cached probes must use the current job's context, state and discovery
  sink. Detach on success, failure and incomplete execution.
* Keep service inference, application lookup, registry construction,
  provider targets and retry policy out of generic probes.
* Collect constructors in the probe's job scope. Leave unrelated
  discoveries opaque. Preserve ownership across multiple modules.
* Separate stable import declarations from invocation observations:
  replay declarations only for the exact recorded module and Path.
  Never retain job objects or replay failed-test observations.
* Capture a serializable snapshot inside the active job after discovery or
  complete test execution. Publish only after serialization, requirement
  collection and cleanup all succeed. Send results outside the scope.
  Collection and serialization failures are internal errors.
* The master validates ownership and conflicts before attaching any part
  of a batch or finalizing its target. Equivalent rediscovery is harmless;
  reject a contradictory batch on the responsible target.
* Keep probes and constructor internals out of generated resources.

Base and RC: services, fixtures and actors
++++++++++++++++++++++++++++++++++++++++++

* Support service and actor markers, probes and constructors.
* A synchronous zero-argument object service can be declared and emitted
  without tests.
* Service declarations follow ordinary import discovery: resolve body-only
  dependencies at module scope or exercise them in local tests.
* Discover manual and compiled services through provider targets. Jobs
  must be able to use completed providers before files are written.
* Reject duplicate service registrations for the same service type within
  one configuration layer. Across configuration layers, the last registration
  for that service type wins, including for identical copies of the type.
* Independent service types with the same name coexist and are ambiguous
  by name.
* Job selection of services must agree with runtime selection.
* Support local test fixtures and shared modules imported through
  ``fixtures`` by tests or other fixture modules. This incoming use
  determines the role. Mixing fixture and ordinary code use is an error.
* Neither test nor fixture modules produce resources of their own.
* Design configuration fixtures for the current job subsystem; exact
  compatibility with the two legacy configuration fixture markers is
  unnecessary.
* Initialization hooks are outside this migration.

Verification
++++++++++++

* Compare exact generated YAML. Recompiling with output present must
  reproduce the same bytes.
* Reload separately with the runtime loader and verify the actual
  selected resources, not just successful loading.
* Check stateful behavior with one and four workers.
* Invoke generated services and actors in a fresh runtime without probes.
* Keep one real CLI exit-status test; check other outcomes through
  function results.
* Use readable test programs and literal expectations.
* Name test modules ``<subject or scenario>.tests.dyn.py``. The naming
  convention does not determine a module's role.
