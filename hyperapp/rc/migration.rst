RC migration: markers, probes, constructors, services, fixtures and actors
--------------------------------------------------------------------------

**Next: I3b.2 — UUID and declaration equality.** Complete persistent type identity
before resuming service provider discovery in S5a.

Work on ``master``. Read the `user requirements <../../requirements.rst>`_ and
`Hyperapp design <../../design.rst>`_ first. This plan orders the work and gives
acceptance criteria.
Refine implementation and test choices as each stage approaches. Named
workspaces illustrate regressions; preserve the behavior they exercise.

Completed foundation
++++++++++++++++++++

* S1–S3: job-scoped markers, generic probes, isolated job subsystems and
  constructor collection, replay and atomic acceptance on the master.
* S4: project-owned `resource output <../../design.rst#rc-resource-output>`_ with
  multiple roots, deterministic placement and recovery after failed builds.
* Initial S5a: `object services <../../design.rst#base-and-rc-object-services>`_ through runtime
  invocation. Structured resource loading retains definition and reference
  provenance for provider discovery.
* I1–I2: handwritten UUIDs, seeded source sidecars, `staged bootstrap YAML
  <../../bootstrap/>`_, typed Mosaic entries and exact expected-type checks.
* I3a reviewed: UUID constructors, builtin identities and private YAML
  projections are ready.

I3a baseline: 377 tests passed with
``./run_tests.sh -q --tb=short --show-capture=no hyperapp/boot hyperapp/base/test hyperapp/rc/test``.
``rc.sh`` with two workers exits 1 with 87/94 targets resolved and no output.
The seven failures trace to service injection in ``pick_refs.tests`` (S6c)
and local fixtures in ``bundler.tests`` (S8b).

Working rules
+++++++++++++

* During migration, preserve the current target scheduler, message-based
  jobs, import recording and runtime resource model.
* Split each implemented stage into coherent local commits, dependencies
  first, and verify each commit. Review each stage before advancing.
  Keep code with its resource registrations. Use additional worker
  configurations for test markers.
* Record only explicit user decisions in ``requirements.rst``. Keep
  cross-component contracts and non-obvious rationale in ``design.rst``,
  implementation assumptions next to the code, and regressions in tests.
  Record stage status, limitations and outstanding decisions here.
* Apply the `verification requirements <../../requirements.rst#verification>`_
  at each stage as the corresponding features become available.
* Compare services, fixtures and actors with ``commands-1`` (``132c95d88``).
  Initialization hooks, ``ctx_actor``, UI markers and the legacy ``System``,
  ``SystemJob`` and cache infrastructure are outside this migration.

Before provider discovery — Persistent type identity
++++++++++++++++++++++++++++++++++++++++++++++++++++

Follow `Persistent type identity <../../design.rst#boot-and-rc-persistent-type-identity>`_.
Check the UUID-aware loader against the prepared YAML before extending RC.
Use ``a43955d5b`` on ``backup/master-before-type-identity`` for test scenarios only.

Use one integration working tree from I3b through I4c. The meta records,
coders, loader and generated declarations must work together before activation.
I3b.1 is a committed integration checkpoint: boot services work in isolation,
but project boot depends on the later producer changes. Run focused tests
and review each checkpoint until the full suites can run at I4c.
Do not introduce placeholder IDs or a legacy reader.

Session I3b.1 — UUID wire round trips
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Package exports, builtin factory, ``ref_t`` and both meta records now use
the UUID implementations. Equality still compares kind and ID only.
The YAML codecs, type reader and generated service declarations still
expect module-based descriptions. Until I3c the loader rejects even marked
type output at the reserved location.
79 focused tests passed::

    ./run_tests.sh -q --tb=short --show-capture=no hyperapp/boot/htypes/test \
        hyperapp/boot/test/test_{meta,dict_coder,visual_rep,expected_type,mosaic}.py \
        hyperapp/boot/resource/test/test_definition_type.py \
        hyperapp/boot/resource/test/test_resource_module_loader.py::{test_preserve_declaration_identity,test_invalid_declaration_identity}

``test_meta.py`` checks required declaration IDs, exact identities for empty,
nested and derived types, CDR and dictionary coders, and independence from
both Python class names. Fresh interpreters receive CDR bundles assembled
from Mosaic capsules using ``boot_services`` alone. Running the project
bundler requires the YAML loader (I3c) and bootstrap overlay (I3d).
Full runtime equality awaits I3b.2; compiler checks and full-suite
verification remain in I4.

Session I3b.2 — UUID and declaration equality
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Require both UUID and resolved declaration to match for runtime equality.
Vary kind, name, base (even empty), field order, names and types, including
nested lists and options. Verify equality across boots, ancestry, dictionary
keys and dispatch. Identical copies still share a registry's type object.

Exercise both orders and a bundle arriving after boot. Same-UUID variants
must coexist and decode with their own types, even when only a referenced
declaration differs. Keep the bundler's types-before-instances contract.
Verify distinct reverse pieces and refs for two exceptions differing only
in declared name, then close the reverse-cache bug. Leave UUID uniqueness
to RC; no boot declaration registry or tentative cache scope.

Session I3c — YAML-only runtime loader
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Boot must never open ``.types`` or sidecars, compile or write files. Admit
marked type YAML at the reserved location. Require inline UUIDs in both
directions of the record and exception codecs. Check empty and derived
exceptions separately: the I2 tree contains only record declarations.
Verify private projection identities, ref-to-string conversion and decoded
reference maps without giving projections wire descriptions.

Resolve forward aliases and re-exports. Reject alias/definition collisions
after standard YAML decoding, missing required YAML and invalid IDs.
Load same-UUID variants and equal-shaped types with different UUIDs as
distinct types in either order.

Session I3d — Verify the staged bootstrap
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Overlay the prepared YAML for tests only. Boot master, worker and test
configurations without RC. Verify distinct dispatch for the two
``internal_error_result`` types and exact expected-type checks across boots.
Distinct records, exceptions and their list and optional wrappers must
reverse to their own pieces and refs in either order. Leave installation
at the live paths to I4c.

Base follow-up after I3d — Worker startup (before I4c)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Fix the startup hang when a spawned interpreter exits before reading a
large RC bundle. On Python 3.11 the parent can block in ``process.start()``
before the worker sentinel is registered. Verify in a time-bounded subprocess
that an early exit reports failure and that normal workers still start.

Session I4a.1 — Workspace inputs and static identity allocation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Move source reading and its tests to RC. Apply the `type module ownership
rules <../../design.rst#type-module-compilation>`_ independently of traversal order.
Recognize the exact generated header with LF, CRLF or end of file. Protect
manual files, extend successful-project orphan cleanup to type output
and distinguish same-stem dyn and type sources.
Exclude previous output even from file and text lookups. Manual references
may select current compiled types, never generated dyn definitions.

Parse each ``.types`` once. Apply the `sidecar rules <../../design.rst#rc-source-identities>`_
to local records and exceptions before resolving imports, bases or fields.
Allocate missing IDs in memory, including across forward dependencies.
Distinguish ambiguous additions from explicit new entries and unrelated
orphans. Diagnose malformed sidecars and duplicate sidecar keys with locations.
Aliases and wrappers receive no IDs.

Session I4a.2 — Shared resolution, signatures and recovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Resolve handwritten and compiled declarations together through the loader,
without reparsing YAML. Preserve reference provenance through shadowing,
indirect headers, nested paths, aliases and re-exports. Verify both selected
resource keys and field UUIDs, including identical declarations from different
providers and mixed imports such as ``resolve_mixed_imports``. Do not
assume a local resource key equals the declared type name.

Fingerprint resolved declarations using the I1 encoding. Reject changed names
or schemas without refreshing signatures, even with no other copy. Check
each UUID against all resolved static declarations, including unused
handwritten inputs. Accept identical copies; reject differing meta types
in either order with both locations. Cover retained entries, moves and forks. Verify
all seeded signatures, including nested test workspaces, without sidecar edits.

In one compiler boot, accept a valid build, reject a conflict and rebuild
after repair. Include a new UUID whose first description fails its recorded
signature. Require the same types and refs as a fresh boot. Cached actors
must neither mask a conflict nor cause rejection of a corrected input.

Session I4a.3 — Sidecar persistence, type emission and publication
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Static errors precede workers and writes. Ordinary builds return only changed
sidecars separately, preserve unused entries and never rewrite manual resources.
The CLI replaces sidecars atomically before publishing dependent YAML.
Check recovery after a failed replacement and stable CLI and in-memory rebuilds.

Emit marked type YAML from the same resolved definitions. Check inline IDs,
bases, ordered fields, nested wrappers and re-exports by reloading YAML alone.
Base publication decisions on references actually emitted.

Session I4b — Supply UUIDs to generated declarations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Apply the `generated identity rules <../../design.rst#generated-identities>`_ on
the master before constructing types, instances or refs. Fingerprinting and
emission must agree on every accepted declaration, including shared children.
Reject UUID conflicts with static or generated declarations before use.
Failed, incomplete, unclassified and test-only declarations allocate nothing.

Preserve accepted identities through retries, cached imports, test contributions
and changes in job order. Persist unambiguous additions even if later tests
or naming fail; retain previous YAML and reuse those IDs after repair. Defer
additions that depend on incomplete discovery, then diagnose ambiguity once
discovery completes. Check incremental additions through the CLI and in memory.

Seed fixture sidecars, not generated YAML. Preserve these regression cases:

* ``multiple_roots``: two roots share one base; each declaration gets one ID.
* ``root_collision``: incompatible claims on one local key identify both
  claims and block the owner and dependents, not independent publication.
* ``output_recovery``: the library root and local child deliberately share
  an ID. Verify local fallback after library removal in both workspaces.

Session I4c — Activate the wire format and bootstrap together
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Install the prepared YAML beside its sources and remove the staging tree.
Boot master, worker and tests from a fresh checkout before compilation.
Repeat with absent or malformed sources and sidecars. Verify distinct
``internal_error_result`` handlers.

Compile clean workspaces with generated services and cross-project type
imports (``object_services``, ``type_import_projects``). Reload output
using YAML alone and verify the actual selected types, including re-exports.
A failed rebuild must preserve IDs in retained output. Run boot, base and RC
suites before committing the switch.

Session I5 — Type-only builds and bootstrap regeneration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Support explicit type-only compilation without running dyn tests, even when
unrelated tests fail. Require agreement with successful full builds. Verify
empty modules, type-only projects, cross-project publication failures and
regeneration over malformed marked output or changed sources with new IDs.

Start RC from the prepared YAML and regenerate bootstrap types in a separate
clean workspace. Compare identities, names, ordered fields, ancestry, wrappers,
aliases and actual reference selections with the seeds. Commit formatting
differences, require byte-identical clean regeneration and boot from the result.

Session I6 — Prove persistence and runtime selection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Verify cross-boot equality, hashing, ancestry and field validation. Decode
into the receiver's types. In a fresh boot, load an old bundle after a move
or cross-project copy and dispatch through the relocated type. Check qualified
selection and stable refs for unchanged copies, distinct refs for forks.

Prove same-named manual and generated services can coexist before provider
discovery, including same-stem files. Exercise both layer orders, repeated
lookup, subsystem isolation and intentional replacement. Require stable YAML,
IDs and refs across retries, discovery orders, worker counts and fresh processes.

Before S5a, run boot, base and RC suites and compare ``rc.sh`` with the
baseline using one and four workers. Allow only the known injection and
fixture gaps and no generated dyn files in bootstrap projects. Check explicit
type regeneration separately. Review the wire contract before provider selection.

S5a — Service provider targets
++++++++++++++++++++++++++++++

Apply `Service provider targets <../../design.rst#service-provider-targets-planned>`_
during graph construction. Keep readiness separate from output publication.

Session P1 — Create targets during discovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discover active manual registrations with each defining module's reference
provenance, even without module targets. Ignore inactive layers and bare
types. Validate type and actor before animation; invalid type columns must
not execute application code. Reject duplicates through aliases or identical
copies. Fail only the owner and expose no partial layer. Equal configuration
values can still select different definitions through relative references.

Create compiled targets atomically from accepted import and test contributions
after classification. Exclude test-module declarations. Require one target
across rediscovery, none for rejected batches. Failed or cyclic module
dependencies block use. Verify readiness before output and agreement with
the resources ultimately published.

Session P2 — Select and publish providers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Apply layer order by validated type before name lookup. Verify direct imports,
alias deduplication, local manual overrides and later project replacements.
Exclude transitive imports. Identical copies override; fresh UUIDs remain
selectable by type but may be ambiguous by name. Distinguish missing names.
An override must preserve the original target and other consumers' selections.
Compare actual runtime actors in both import orders regardless of discovery order.

Derive the published selection from targets without rediscovery. Manual
availability is independent of generated files. Exclude failed compiled
projects even when construction, naming or dependency propagation fails
after target resolution. Leave generated registrations to S5b.

S5b — Project configuration and replacement
+++++++++++++++++++++++++++++++++++++++++++

Generate and activate project registrations in P2 order. Repeat P2 selection
and isolation checks with generated configuration. Reserve compiler-owned
output even on clean builds. Exclude stale output and reject manual references
to generated configuration. Protect manual files and dyn sources, distinguish
project configuration from orphaned module output and propagate failures
through configuration-only references.

Removing the last contribution must clear stale registrations, including
when a module becomes a test. Preserve previous output for failed projects.
Exercise addition, removal, independent failure and repair on disk; require
the same effective registrations as a clean build.

S6a — Service bindings
++++++++++++++++++++++

Keep decorated functions callable as written. Infer object or factory bindings
through resolved probes. Compare parameter splitting, defaults and keyword
calls with the reference. Separate import declarations from final bindings;
define the unobserved case. Equivalent calls must agree, conflicts must fail,
and cached reuse must respect job boundaries. Verify runtime adapter order
with explicit dependencies before automatic discovery.

S6b — Provider dependencies and readiness
+++++++++++++++++++++++++++++++++++++++++

Resolve application requirements to provider targets in the provider's scope
across attempts, separately from Python imports and boot services. A first
import barrier fixes roles, not availability. Keep lookup pending while a
provider or competitor can still appear. Distinguish missing, ambiguous and
failed providers independently of scheduling.

Dependent jobs must see complete in-memory registrations before project output,
never partial contributions or prior YAML. Local probes must not wait on their
own tests; services without tests must complete. Verify manual and compiled
chains, jointly tested modules, foreign consumers, late discovery and cycles.

S6c — Job configuration, injection and retries
++++++++++++++++++++++++++++++++++++++++++++++

Inject test services through isolated job configuration in P2 order, preserving
probe context. Merge by actual configuration keys, not content hash order.
Application-only changes must reach cached probes. Verify that
job selection matches runtime reload and failed observations never leak.

Carry requirements across import and test attempts. Retry only when progress
is possible. Distinguish attempts under one test alias; superseded incomplete
attempts must not fail the project. Publish only successful constructors.
Require type imports at module scope and reject new code imports first
discovered during a test. Verify failure after partial
discovery and no-progress handling. ``rc.sh`` should now inject ``pick_refs``
in ``test_service``; ``bundler.tests`` still needs S8b.

S7 — Configuration controllers
++++++++++++++++++++++++++++++

Map reference controllers to current ones in ``design.rst``. Define default
and explicit controllers, config-only declarations and configuration before
service arguments. Compare key conversion, lazy values and layered merges
across dictionary, typed, data, list and record configurations. Distinguish
typed registry requirements from ordinary missing data. Verify factories,
manual and generated layers and runtime reload. Document unsupported variants.

S8a — Generator service lifecycle
+++++++++++++++++++++++++++++++++

For synchronous generator objects, cache the first yield and finalize once
in reverse construction order while dependencies remain usable. Verify
application shutdown and successful, failed and incomplete jobs. Diagnose
invalid yield counts. Teardown failure vetoes publication without masking
the primary error. Generator factories remain caller-owned. Decide async
lifecycles separately from factories returning awaitables.

S8b — Local test fixtures
+++++++++++++++++++++++++

Support local object and inferred fixtures with nested service and fixture
dependencies. Define precedence, missing and ambiguous names, cycles and
controller and async compatibility. Design configuration fixtures for the
current job subsystem; legacy markers are examples. Specify override rules,
worker transport and attempt isolation.

Verify fixture declarations survive cached imports and worker changes without
publication. Share instances within an attempt only. Exercise teardown on
success, failure and retry.

Reconcile ``bundler.tests`` separately with the single-root API and
types-before-instances ordering. Remove the shadowed size-limit test
and close the dynamic bundler test bug once the tests pass.
Require ``rc.sh`` to exit zero with all bundler and pick_refs tests passing
with one and four workers and no generated dyn files in bootstrap projects.

S8c — Shared fixture modules
++++++++++++++++++++++++++++

Classify transitive fixture imports at the project first-import barrier.
Define cross-project visibility. Reject conflicting roles and diagnose late
discovery, name conflicts and cycles. Foreign imports cannot reclassify providers.
Fixture modules get no compiled targets or output. Verify order independence
and isolation when tests share fixtures on one worker.

S9a — Actor declarations, probes and output
+++++++++++++++++++++++++++++++++++++++++++

Resolve full registry marker paths before provider readiness. Verify multiple
registries and unknown paths without test-only registrations. Emit runtime
actors, service references and typed registrations for discovered bindings.
Cover direct calls, injection, multiple types and failed tests. Uncalled
untyped actors emit nothing; unresolved typed bindings need diagnostics.

S9b — Registry integration and retries
++++++++++++++++++++++++++++++++++++++

Resolve calls against the actual registry by registry identity and type ref.
Reuse service dependency and retry rules. Verify merged entries, cross-project
conflicts, the same type in different registries, late or missing entries,
no-progress retries and cycles. Compare test dispatch with runtime reload.

S10 — Methods and compatibility review
++++++++++++++++++++++++++++++++++++++

Verify class and static methods, descriptor order, inherited paths on the
actual subclass, bound probes, cached reuse and equivalent calls. Compare
declared types and bootstrap-registry restrictions with the reference.

Run the full migration suites, including worker, rebuild and fresh-runtime
checks. Reconcile ``design.rst`` with observed behavior, record compatibility
gaps and remaining decisions, then remove this plan. Keep the requirements
and design as separate documents.
