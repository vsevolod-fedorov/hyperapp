RC migration: markers, probes, constructors, services, fixtures and actors
--------------------------------------------------------------------------

Work on ``master``. Compare service, fixture and actor behavior with the ``commands-1`` tag
(``132c95d88``). `The RC design <design.rst>`_ defines the contracts; this plan orders
the remaining work and gives acceptance criteria. **Next: implement persistent type
identity, then implement S5a service provider targets before S5b.**

Completed foundation
++++++++++++++++++++

* S1 (``d82ceb594``): job-scoped marker activation and exact marker-path lookup.
* S2 (``531a7b563``): generic probes, binding-aware unwrapping and isolated job subsystems.
* S3 (``9ee7c28b9``): constructor collection, cached declaration replay, successful-result
  transport and atomic acceptance on the master. ``CompiledModuleTarget.constructors``
  exposes the accepted constructors for one provider.
* S4 (``7750a0330`` through ``1ddec65dc``): multiple roots per location, constructor
  contributions after local tests, deterministic placement, project-owned output
  errors and ``record_mt`` round trips. RC ignores previous output, so a repaired
  consumer can rebuild after a provider removes a root.
  See `Resource output <design.rst#resource-output>`_ and the ``multiple_roots``,
  ``equal_roots``, ``root_collision`` and ``output_recovery`` workspaces.
* Initial S5a (``12fe8d083``, ``ceb9b99d7``): `Object services <design.rst#object-services>`_.
  The ``object_services`` and ``unsupported_services`` workspaces cover declaration,
  output and runtime invocation.
* Structured resource loading (``b240be6e8``): ``load_resources()`` returns decoded
  YAML definitions and their reference maps. Boot tests cover equal pieces, repeated
  spellings, module-relative names and aliases. See `Imports <design.rst#imports>`_.

Module-scope import checks (``b33576bfd``, ``1f3185243``) and project ownership
(``c7f4dc44c``) precede S4. Its follow-ups protect manual files, validate aliases
and reserve ``.t``. ``resource_output.dyn.py`` now runs the constructor hooks and
tracks dependencies from references actually written (``8befbfed2``, ``b1a13b364``).
A failed consumer project must not suppress a successful provider project's output.

Working rules
+++++++++++++

Review each stage before advancing. Update ``design.rst`` with decisions, implemented
behavior, remaining limitations and the workspaces that exercise them. Keep code and
its resource registrations together. Use additional worker configurations for test-only
markers. Keep the current scheduler and message jobs. Isolate the type representation
change below from registration generation.

Use provider Paths and semantic keys for dependencies. Only a target's owner constructs
its name. Preserve project-local classification and publication: foreign tests consume
completed providers; manual modules remain as written. Keep service and actor policy
out of generic probes. Reuse ``job_active``, the job subsystem and the constructor
collector. Cached wrappers must not retain job bindings.

For generated output, compare exact YAML and compile again with that output present;
require byte-identical files. Check loadability separately with the runtime resource
loader. Run stateful cases with one and four workers. From S5a onward, load and invoke
generated services and actors in a fresh runtime without probes.
Initialization hooks (``@mark.init_hook``), ``ctx_actor``, UI markers and the
legacy ``System``, ``SystemJob`` and cache infrastructure are outside this migration.

Before provider discovery — Persistent type identity
++++++++++++++++++++++++++++++++++++++++++++++++++++

See `Persistent type identity <design.rst#persistent-type-identity-planned>`_.
Each numbered item below is one proposed commit with its acceptance checks.
Review each session before the next. Prepare the ID sources and caches first:
changing the meta records first would leave every producer needing a placeholder
and RC unable to bootstrap. Make one coordinated wire change, with no legacy reader.
Use ``a43955d5b`` on ``backup/master-before-type-identity`` for test scenarios only.

Session I1 — Prepare source identities
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Inventory source declarations in RC.** Read inline UUIDs from manual
   resources and sidecars for compiled declarations. Use the real ``.types``
   parser; count local declarations, not references. Resolve
   indirect type headers where supported or diagnose them, never guess from ``.t``.
   Verify ``x.types`` beside ``x.resources.yaml``, different local key and type name,
   exceptions, aliases, lists, options, forward references, nested directories and
   in-memory trees. Reject duplicate keys, invalid IDs and malformed input with
   locations. Check that generated bodies are never parsed.
2. **Allocate new compiled identities automatically.** On an ordinary RC build
   cover a missing sidecar, a new key and a missing UUID. Assign IDs before
   fingerprinting references between new declarations. Compare the declared name,
   kind, base and ordered fields independently of the module name. Check directory
   and module moves, retained copies, independent forks and detected type renames.
   Report ambiguous missing/orphan pairs. Reject malformed IDs and changed
   signatures before writing. Verify in-memory sidecar changes and a byte-stable
   second build. Never rewrite a handwritten resource.
3. **Seed source identities.** Prepare ``.types`` sidecars with fingerprints.
   Reserve the same IDs for the hand-prepared bootstrap YAML in I4. Inventory
   existing manual definitions separately and supply their inline IDs with the
   codec change. Include boot fixtures, base tests, ``rc_test`` and its nested
   workspaces. Deduplicate shared physical files and review intentional copies.

Session I2 — Discover generated declarations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Expose declarations from accepted constructors.** Give the master one
   source of names, bases and fields for fingerprinting and emission. Cover production services and
   ``test_constructors.dyn.py``. ``multiple_roots`` must report ``first``, ``second``
   and their shared ``common`` base once each with the ``.service.t`` suffix.
   Preserve the ``root_collision`` diagnostic. Failed, incomplete, unclassified
   and test-only declarations must not allocate anything.
2. **Allocate on the master before building roots.** Use the same automatic
   allocation for accepted service declarations and shared children. Keep
   incomplete inventories separate from known removals. Check retries, cached
   imports, tests contributing roots and reversed job order. Build a new service
   without a sidecar, add another to that file and rebuild. Verify the original
   ID survives and each new ID is persisted once.
3. **Seed generated fixtures.** Commit source sidecars, not generated YAML. In
   ``output_recovery`` deliberately share the ``common`` ID between the library
   root and the sample's child: the test depends on equal pieces. Verify both
   workspaces independently, including library removal and local fallback.

Session I3 — Preserve the wire description
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Separate typed Mosaic entries.** Verify distinct refs and decoded types for
   the same empty tuple with different explicit list types in either order,
   including incoming capsules. Retain the bool/int distinction. Check phony
   builtin initialization and unbundling into a fresh registry.
2. **Enforce expected types on every read path.** Exercise ``decode_capsule``,
   ``resolve_ref`` and ``summon_with_t`` with equal but distinct expected types
   and wrong types, on cached and uncached reads. Remove the corresponding
   ``known-bugs.md`` entries as the failures are covered.

Session I4 — Carry IDs through every producer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Check IDs and fingerprints against source.** Supply the checked sidecar
   lookup to type modules and master-side constructor hooks. Check inline
   manual UUIDs without sidecars; enforce their presence with the switch below.
   Require a match for every compiled key before
   emission. Reject a rename or schema change against the recorded baseline even
   on a clean build with no other copy. Distinguish a newly added service from
   a detected rename with an orphaned entry. Only the former gets a new ID.
   Test static inputs before workers and generated declarations as soon as known.
   Cover CLI diagnostics and in-memory compilation.
2. **Separate workspace inputs from runtime resources.** Give RC its own type
   source reader. Prepare discovery of marked type YAML at reserved locations
   without treating it as dyn output. Verify the exact header (LF, CRLF or end
   of file), unmarked and lookalike files, orphans against ``.types``, mixed
   imports, aliases, shadowing and same-stem dyn files. Keep manual references
   to generated dyn definitions invalid. Do not select between source and YAML
   by traversal order.
3. **Switch the wire schema and bootstrap together.** Replace ``module_name``
   with ``uuid`` on record and exception types, their meta records, constructors
   and animation. Update YAML codecs, direct callers and fixtures. Hand-prepare
   all 17 marked type files (8 in ``base``, 9 in ``rc``) with inline UUIDs
   matching the 52 source entries. Supply the 30 existing manual record IDs
   in 23 files. Commit the resources with the YAML-only runtime loader. Boot
   master and worker from a fresh checkout before running any compilation.
   Require successful boot without ``.types`` or sidecars and with deliberately
   malformed source inputs. Missing required YAML or inline IDs must fail
   without writes. Distinguish builtins, declared and projected definition
   types. Exercise ``test_meta.py``, resource mapping in both directions,
   CDR, dictionary coders and bundles in a fresh
   interpreter. Check exact IDs for empty, nested and derived types, invalid wire
   IDs and unchanged IDs in retained output after a failed rebuild.
   Check the `class name example <design.rst#python-class-names>`_ across
   boots and fresh interpreters with different hash seeds and creation orders.
   Force a short-label collision: qualified names and dispatch must still
   distinguish the two UUIDs in either order. Check concurrent first use and
   repeated instances. Neither Python name may affect the wire description or YAML.

Session I5 — Compile type modules into readable YAML
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Follow the `compiler bootstrap contract <design.rst#type-module-compilation>`_.

1. **Emit type resources.** Verify record and exception names, inline IDs, bases,
   fields, nested wrappers and re-exported names after reloading YAML alone.
   Compare the actual referenced types, not just successful loading. Include a
   type-only project, cross-project publication failure, empty modules and clean
   versus repeated builds. Check ``palette.t:color`` resolves by the stored UUID.
   Assert the exact generated header and blank line. Rebuild over a marked file
   with malformed YAML and compare with a clean build. Verify a changed source
   with valid new IDs regenerates the file. Test explicit type-only compilation
   with a failing unrelated dyn test.
2. **Prove bootstrap regeneration.** Start RC using the hand-prepared YAML.
   Explicitly regenerate the bootstrap types in a separate clean workspace.
   Verify all UUIDs, field order, bases, aliases and resolved references against
   the seeds. Reconcile formatting with RC output and commit it. Require
   byte-for-byte agreement on the next clean build and boot from that result.

Session I6 — Apply equality and prove runtime selection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Reject UUID conflicts immediately.** Check one declaration per UUID across
   static, generated and received descriptions. Exercise both orders, even for
   unused types and independently valid sidecars. Reject a changed kind, type
   rename, changed base (even empty), field order/name/type changes and changes
   through nested lists and options. Check fatal diagnostics before publication
   or use, including a conflicting bundle arriving after local boot.
2. **Use validated identity consistently.** Change equality, hashing, instance
   and subclass checks together. Replace tests equating derived and flattened
   types with ancestry checks. Check sets, dictionaries, field validation and
   repeated boots. With distinct IDs, ``left.Error`` and ``right.Error`` must
   each reverse to their own piece and ref in either order. Repeat for records,
   lists, options and projected YAML types. Remove the reverse-cache bug entry.
3. **Prove persistence across moves.** Serialize before moving a declaration
   to a differently named module in another directory. In a
   fresh boot load the old bundle and the moved definition; validate the value
   and dispatch through the moved type. Repeat for a cross-project copy and an
   independent fork. Assert stable refs for unchanged copies, distinct refs for
   forks and the actual qualified type selected on reload.
4. **Prove independent runtime registrations.** Add ``service_identity`` with
   manual and generated ``widget`` pairs, including same-stem files in one project.
   In ``test/service_runtime.py`` use reloaded actors and temporary layers in one
   ``setup_system``. Check left and right results in both orders, repeated lookup,
   subsystem isolation and an intentional replacement. Compare exact YAML, IDs
   and refs from fixed inputs with one and four workers, including retries, a
   second build and a fresh process. Vary discovery order. No provider index needed.

Before S5a targets, run the boot, base and RC suites and compare ``rc.sh`` with
the pre-change baseline at one and four workers. Account for the existing fixture
and service injection gaps; require no new failures or generated dyn resources
in the bootstrap projects. Check explicit type regeneration separately.
Review the type and wire contract separately from provider selection.

S5a — Service provider targets
++++++++++++++++++++++++++++++

Apply the `layer and override rules <design.rst#service-provider-targets-planned>`_
after I6. Keep graph readiness separate from publishing project output. Do not
replay the old index or make a second pass that rediscovers the same providers.

Session P1 — Create targets during discovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Resolve manual registrations at graph construction.** Keep ``LoadedResources``
   through ``_load_inputs``. Follow the active configuration to ``service_creg``
   and its typed entries using each defining module's own reference map. Validate
   the type and actor before animation. Register immediately resolved targets in
   the registering project, keyed by layer and selected definition, even without
   module targets. Verify equal registries with different relative names, aliases,
   inactive layers and a bare unregistered type. Reject duplicate registrations
   of one type in a layer through aliases or identical copies. Invalid type
   columns must not execute application code. Fail only the owning project
   for invalid registrations; expose no partial layer.
2. **Attach compiled targets at constructor acceptance.** Use one master operation
   for import and test results after classification and exclusion of test-module
   declarations. Prepare the whole batch before changing the graph. Use direct
   module dependencies and the constructor identity. Reuse the same service type,
   instance and actor construction as output. Verify exactly one target across
   rediscovery, no targets from rejected batches, and failed or cyclic module
   dependencies blocking service use. Check state before output, with controlled
   result orders. A target result logged via ``mosaic.put`` must be a piece.

Session P2 — Select and publish providers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Map consumer names to candidate targets.** Preserve target identity across
   aliases, local versus imported visibility and non-transitive imports. Merge
   by validated type before name lookup. In both layer orders, verify the last
   actor wins for a direct reference and for an identical copy, regardless of
   discovery order. With a fresh UUID, verify both actors remain selectable by
   type and the bare name is ambiguous. Also check missing names. Verify that
   overriding ``pick_refs_cache`` leaves the original
   target and another consumer's selection intact. Compare each selected actor
   with the one invoked by the fresh runtime.
2. **Publish the target-derived snapshot.** Keep manual availability independent
   of generated files. Include compiled contributions only from successfully
   published projects. Exercise failure during construction, naming and propagation
   after a target has resolved. A failed consumer must not suppress a provider.
   Compare the snapshot and actual selected actors across clean and repeated
   builds with one and four workers. Leave generated registrations to S5b.

S5b — Project configuration and replacement
+++++++++++++++++++++++++++++++++++++++++++

Generate project ``service_creg`` registrations. Specify who passes the generated
``system_config`` to ``setup_system`` and in what order relative to manual layers.
Loading definitions alone does not activate a layer. Recheck S5a lookup without
the in-memory registration, including manual/generated conflicts.
S5a's ``test/service_runtime.py`` supplies that temporary layer. Check both layer
orders and subsystem isolation. Use the actual runtime type key and preserve
last-layer precedence for identical copies as well as direct references.
Independently declared services must coexist even with identical
names and fields. Generate registrations from the resolved S5a service targets
using the same actor selection as provider lookup.

Choose a compiler-owned location and reserve it before loading inputs, even on a
clean build. Apply the same manual-reference and stale-output rules as for module
files. Protect manual files and dyn sources at that location. Keep the missing-source
error for arbitrary orphaned generated files. Include configuration roots in naming
and output failure propagation; test a dependency written only by configuration.

Choose an empty replacement or explicit removal when the last contribution
disappears. Omission leaves stale files: the CLI only writes returned bytes and
``build_resource_tree`` skips projects without compiled modules. Cover a successful
project with no remaining output and a compiled module becoming a test. Preserve
manual files and the previous output of failed projects.

Exercise the CLI on disk: add and remove services while an independent project
fails, repair it and reload. Compare the effective registrations with a clean build.

S6a — Service bindings
++++++++++++++++++++++

Keep the decorated function callable as written. As at ``commands-1``, exercise
parameter splitting and lazy object versus factory inference through a resolved
service probe, not an ordinary Python call to that function. Compare defaults,
positional and keyword calls with the reference before defining supported
signatures. Cache instances and partials in ``probe.state``. Normalize equivalent
bindings before constructor comparison.

Keep the import declaration distinct from the final binding: S3 rejects changed
payloads for the same key. Define the outcome for a declared service whose binding
is never observed. Verify object and factory calls, equivalent rediscovery through
different call syntax, conflicting final bindings and cached reuse across jobs.
Check the emitted adapter order against the runtime using explicit dependencies;
automatic discovery and test injection follow in S6b and S6c.

S6b — Provider dependencies and readiness
+++++++++++++++++++++++++++++++++++++++++

Resolve application requirements to the S5a service targets so dependent jobs
can wait for them. Distinguish provider availability, known constructors and complete
resources only where callers need different readiness conditions. A local tested module can supply
a recorded probe without waiting for its own tests. Services needing no test must
still complete. The project first-import barrier decides module roles; it does not
prove that all providers are known. Define which outstanding imports and retries can
still change each lookup. Do not report a missing provider while one can still appear,
or finalize a match while a competing declaration could make it ambiguous.

Track application requirements by provider across attempts, separately from Python
imports. ``services.*`` still denotes boot services. Resolve names in the provider's
visibility scope and distinguish missing, ambiguous, pending and failed providers.

Make a completed provider's resources and registrations available to dependent
jobs before ``build_resource_tree`` runs. Build them in memory from the final
module and accepted constructors, using the same logic as for generated output.
Pass the required pieces to jobs without waiting for project output or reading
generated YAML. Check that a construction failure blocks dependent jobs without
exposing partial registrations.

Drive the target graph with controlled results before requiring end-to-end injection.
Verify manual and compiled chains, two modules tested together, late discovery
of a first or competing provider, failed discovery, cycles and foreign consumers.
Vary result order to check that readiness and diagnostics are independent of scheduling.

S6c — Job configuration, injection and retries
++++++++++++++++++++++++++++++++++++++++++++++

Extend ``subsystem_factory`` to compose job configuration before resolving services,
preserving the pre-seeded probe context. Merge contributions by actual configuration
keys. Inject services into test parameters through this subsystem.

Keep application configuration out of the Python import recorder. Define layer
order explicitly: ``sorted_cfg_items`` sorts by content hash, not precedence.
Verify that an application-only change reaches a cached probe in a fresh job.

Retry an incomplete job only when an application requirement can advance it.
Carry the blocking requirement through both import and test results. Give successive
test attempts distinct identities under the same test alias; a superseded incomplete
attempt must not fail the project.

Keep requirements through retries and success, but publish constructors only from
a successful job. A new code import discovered during a test remains an error;
``htypes`` must be imported at module scope. Do not use ``is_preloaded`` to bypass
these rules.

Verify progress and no-progress cases, test-module import retries, test execution
retries, failure after a partial discovery, worker reuse and fresh-runtime invocation.
Compare the service selected in a dependent job with the one selected after
reloading the generated configuration.
Check that neither configuration nor failed call observations leak into the next job.
In ``rc.sh``, ``base/pick_refs.tests.dyn.py:test_service`` should now receive the
manual ``pick_refs`` service. ``bundler.tests`` still needs fixtures (S8b).

S7 — Configuration controllers
++++++++++++++++++++++++++++++

Map the ``commands-1`` controllers to current ones in ``design.rst``. Of 80
``@mark.service`` declarations in ``*.dyn.py``, 60 use the default ``DictConfigCtl``
(11 take ``config``) and 20 specify ``ctl=``. Check one-way keys and lazy actor
values in the default, type keys, list structures, data values and combinations,
flat lists, records and ``data_service_config_ctl()``. Compare key conversion,
value resolution and merge semantics, not just container shapes.

Use that inventory to implement the default configuration contract, controller
registration and config-only declarations collected at import. Bind configuration
before service arguments. Merge layers according to each controller's semantics.

Verify record, typed-dict and data-dict configurations, config-only and factory
services, layered manual and generated configuration, and runtime reload. Distinguish
a typed registry miss from ordinary missing data using resolver context, not an
arbitrary internal ``ConfigKeyError``. List remaining unsupported variants explicitly.

S8a — Generator service lifecycle
+++++++++++++++++++++++++++++++++

Add synchronous generator object adapters. Identify the owner separately for a
worker job and an application subsystem. Cache the first yield and finalize exactly
once in reverse construction order while dependencies and context are still usable.
Clearing probe state does not run finalizers. Generator factories remain caller-owned.

Verify normal application shutdown and successful, failed and incomplete jobs.
Diagnose zero or multiple yields and teardown errors. A finalizer failure vetoes
publication without hiding the primary error. Decide async object and generator
compatibility separately from factories returning awaitables.

S8b — Local test fixtures
+++++++++++++++++++++++++

Start with fixtures declared in the test module. Support ``@mark.fixture.obj``
for injected objects and ``@mark.fixture`` for inferred objects and factories.
Resolve fixture and service dependencies through the S6 job subsystem. Define
name precedence and diagnose missing, ambiguous and cyclic dependencies. Compare
``ctl=`` and async behavior with ``commands-1`` and document compatibility decisions.

Design configuration fixtures around the current controllers and job subsystem.
Use ``commands-1`` for examples of what tests need, without requiring the same
markers or a split between resolved values and templates. Define how test
configuration augments or overrides service configuration, what crosses the
worker boundary and how each attempt stays isolated.

Carry serialized fixture declarations from successful imports to the master and
on to test jobs. The test module's markers are inactive during test execution,
and S3 excludes its constructors from publication. Resolve fixture functions in
the receiving worker. Verify both cached reuse and a test running on a different
worker from its import. Never publish fixture declarations as application resources.

Verify nested dependencies, reuse within a test and isolation across tests,
retries and cached imports. Exercise S8a teardown on success, failure and
incomplete attempts.

Before accepting S8b, reconcile ``base/bundler.tests.dyn.py`` separately with
``base/test/test_bundler.py``. Pass a single ref, check ``bundle.root``, require
each needed type before the value and remove the shadowed ``test_size_limit``.
With one and four workers, require ``rc.sh`` to exit zero with all ``bundler.tests``
and ``pick_refs.tests`` tests passing and no generated dyn files in the bootstrap projects.

S8c — Shared fixture modules
++++++++++++++++++++++++++++

Support shared fixtures through ``fixtures`` imports. Propagate fixture roles
from local tests through fixture imports at the project first-import barrier.
Reject mixed use as ordinary or tested code. Define visibility across projects
and diagnose fixture imports first discovered after classification.

Verify transitive fixture imports, name conflicts and cycles. Vary first-result
order and check that foreign imports cannot reclassify a provider. Fixture modules
must never get compiled targets or output. Reuse S8b declaration transport and
check isolation when two test modules share fixtures on one worker.

S9a — Actor declarations, probes and output
+++++++++++++++++++++++++++++++++++++++++++++

Define how a registry name becomes a full ``mark.actor.<registry>`` lookup before
its provider is ready. S1 looks up exact tuples; verify two registries and an unknown
path without relying on test-only marker registrations. A typed declaration makes
a provider known early but still needs a final binding; an untyped actor discovers
its type on a call.

Emit ``system.actor`` with service refs and ``typed_item`` registrations in registry
configuration. Verify direct calls, injected services, multiple types per function
and failed tests. Check that an uncalled untyped actor emits no registration and
an unresolved typed binding gets a diagnostic.

S9b — Registry integration and retries
++++++++++++++++++++++++++++++++++++++++

Resolve registry-mediated calls against the actual registry instance. Reuse S6
dependency resolution and retries with registry identity and type ref as the
requirement key. Verify merged entries, cross-project conflicts and the same type
in different registries. Exercise late discovery, missing entries, no-progress
retries and dependency cycles. Compare registry calls during tests with calls
through the reloaded runtime configuration.

S10 — Methods and compatibility review
++++++++++++++++++++++++++++++++++++++

Verify class methods, supported static method ordering, inherited attribute paths
on the actual subclass, bound probe unwrapping, cached reuse and equivalent calls
with defaults and keywords. Compare declared-type behavior with ``commands-1`` and
reassess legacy bootstrap-registry restrictions against current registries.

Run the marker, probe, constructor, service, fixture and actor suites, including the worker,
second-pass and fresh-runtime checks above. Audit ``design.rst`` against observed
behavior and record remaining compatibility gaps. Once migration is complete, move
any remaining design decisions there and remove this plan.
