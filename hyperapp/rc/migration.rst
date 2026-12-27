RC migration: markers, probes, constructors, services, fixtures and actors
--------------------------------------------------------------------------

Work on ``master``. Compare service, fixture and actor behavior with the ``commands-1`` tag
(``132c95d88``). `The RC design <design.rst>`_ defines the contracts; this plan orders
the remaining work and gives acceptance criteria. **Next: I3b.1 — UUID wire round trips.
Complete persistent type identity before S5a service provider targets and S5b.**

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

See `Persistent type identity <design.rst#persistent-type-identity>`_.
Build the UUID-aware loader before extending RC. Allocation needs only the local
declaration keys and sidecars. Resolving imports, bases and fields is necessary
for signatures, not for assigning IDs. Use one resource resolver for that work.

I3a is reviewed. Use one integration working tree from I3b through I4c.
The meta records, coders, resource loader and generated declarations must
switch together. Run focused tests and review each checkpoint before moving
on, carrying the dependent changes forward uncommitted. Land independently
runnable preparations separately. Commit the coordinated switch in I4c with
all producers and bootstrap files after the full suites pass. Keep each
committed checkout runnable without placeholder IDs or a legacy reader.
Use ``a43955d5b`` on ``backup/master-before-type-identity`` for test scenarios only.

Session I1 — Seed bootstrap identities
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Completed on top of ``9f27f0e5e``. I1 supplies data only. The current record
decoder ignores inline UUIDs and the compiler does not read or write sidecars.
Defer allocation and signature checks to I4a so they use the UUID-aware loader.

1. **Handwritten declarations.** Seeded 30 records in 23 production YAML files
   in ``base`` and ``rc``, seven in fixture YAML and one in a boot test's
   temporary file. These IDs also identify handwritten types used by ``.types``.
2. **Compiled declarations.** Seeded 55 ``*.t.identities.yaml`` files with
   111 local names, UUIDs and signatures. The 17 production sidecars reserve
   32 ``base`` and 20 ``rc`` IDs for the bootstrap YAML. The rest cover 41 boot,
   eight base test and ten RC test declarations. Shared physical files keep
   one sidecar across workspaces. Independent declarations have distinct IDs,
   including the two job ``internal_error_result`` types.

``rc.sh`` (two workers) matches ``9f27f0e5e``: 87/94 targets resolve, exit 1.
The seven failed targets come from ``fixture.obj`` in ``bundler.tests`` and
fixture parameter ``pick_refs`` in ``test_service``. No output is written.

Session I2 — Prepare bootstrap YAML and typed caches
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Completed on top of ``66e92c20a``. Three independent preparations:

1. **Bootstrap YAML.** `The prepared tree <../../bootstrap/>`_ mirrors
   ``hyperapp/`` outside live resource roots. Use it for I3 and move the
   files to their corresponding paths only in I4c. The 17 production files
   (8 in ``base``, 9 in ``rc``) contain 52 declarations. Test boots add
   ``base/test/test.types``, ``rc/test/test_constructors.types``, eight
   modules nested under ``rc/test/resources`` and nine in ``boot/test/resources``.
   Checked the generated header, keys, names, ordered fields, bases, references,
   UUIDs and unchanged I1 signatures for all 80 declarations. The 17 re-exports
   use `aliases <design.rst#type-module-compilation>`_; the 22 list and optional
   helpers are ordinary local definitions. Neither gets an identity entry.
2. **Typed Mosaic entries.** ``base/test/test_bundler.py`` puts the same empty
   tuple under two explicit record-list types in either order, checks deduction
   separately and verifies both refs and decoded types after unbundling in a
   fresh registry. ``boot/test/test_mosaic.py`` checks bool/int separation and
   the phony builtin self-reference.
3. **Expected types.** ``boot/test/test_expected_type.py`` exercises
   ``decode_capsule``, ``resolve_ref`` and ``summon_with_t`` with equal but
   distinct types and mismatches, including a source outside the local cache.
   The separate reverse-cache bug remains for I3.

Session I3a — Runtime type identity
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Prepared on top of ``1e3cda584``. ``boot/htypes/declared.py`` supplies the
UUID constructors for I3b. The I3a package exports still use the original
module-based classes.

1. **Fields.** Both runtimes derive ``declared_fields`` by excluding inherited
   names from ``fields``. Field dictionaries are read-only by convention.
   The meta, type-module and resource tests check the base and declared fields
   directly; ``test_fields.py`` checks field order through an empty intermediate type.
2. **Identity.** ``boot/htypes/test/test_declared.py`` uses independent
   ``boot_services`` registries with local factories. It checks type and
   value keys, exact checks versus ancestry, and the
   `class name example <design.rst#python-class-names>`_ across boots and hash
   seeds. Two UUIDs yield ``widget_28b5``; both registration orders preserve
   distinct qualified names and dispatch. Eight threads share one value
   class per type object.
3. **Reserved identities.** Python-defined records use an explicit factory.
   The resource loader rejects reserved, empty and non-string IDs on
   declarations, but still accepts legacy inputs without an ID.
   ``boot/resource/test/test_definition_type.py`` exercises empty, nested
   and derived projections without serializing them.

``./run_tests.sh -q --tb=short --show-capture=no hyperapp/boot hyperapp/base/test hyperapp/rc/test``:
377 passed. ``rc.sh`` matched the baseline: 87 of 94 targets resolved,
with seven fixture-related failures.

Session I3b.1 — UUID wire round trips
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the integration tree, switch the package exports, builtin factory and
``ref_t`` to the I3a implementations together, retaining the shared value
templates. Replace ``module_name`` in both meta records, animation and
their direct tests.
Use explicit UUIDs in these tests; migrate the YAML and compiler producers
in I3c and I4 respectively.
Exercise ``test_meta.py``, CDR, dictionary coders and fresh-interpreter bundles.
Check exact IDs for empty, nested and derived types. Require a UUID and
reuse ``validate_declared_identity`` to reject reserved or malformed wire IDs
and pass the validated string to the constructor.
Neither Python class name may affect the wire or YAML.

Session I3b.2 — Declaration validation and cache lifetime
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Share validation across loading and animation within a boot. Reject conflicts
before caching or use. Vary kind, name, base (even empty), field order, field
names and types, including nested lists and options. Exercise both orders and
a bundle arriving after boot. Use the bundler's types-before-instances order
(``base/test/test_bundler.py``). Reject a conflicting base or field type
before decoding the instance, even when the enclosing description arrives
first. Reject an instance with a missing type at that capsule; do not buffer
or reorder instances. Verify that previously validated types remain usable.

Establish which declarations the boot has accepted and which are tentative
for one compilation. Check tentative descriptions against accepted ones
before use. Test rejection followed by a corrected declaration in the same
boot: the rejected description must neither reserve its UUID nor leave a
reusable type, decoder or reverse mapping. Keep previously accepted declarations
in force. I4a.2 repeats this through the compiler with a failed signature check.

Session I3c — YAML-only runtime loader
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Separate runtime file collection from RC workspace collection. Check that boot
never opens ``.types`` or sidecars, even when present. Require inline UUIDs
for records and exceptions in both resource resolution and reverse mapping.
Round-trip a base, derived and empty exception
in a dedicated YAML fixture: the I2 tree contains only record declarations.
Check projection identities, conversion of refs to strings and decoded
reference maps. Private YAML projections have no wire descriptions.
Admit marked type YAML at the reserved location. Resolve forward aliases
and re-exports, rejecting alias/definition collisions after standard YAML
decoding.

Verify that two ``x.t:item`` declarations with the same shape but different
UUIDs load as distinct types in either order. Reject conflicting declarations
even when unused. Missing required YAML or invalid IDs must fail without
writes or compilation.

Session I3d — Verify the staged bootstrap
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Overlay the I2 trees on the corresponding runtime inputs for tests only.
Boot master, worker and test configurations without invoking RC. Verify distinct
dispatch for the two ``internal_error_result`` types and exact expected-type
checks across boots. With distinct IDs, ``left.Error`` and ``right.Error``
must reverse to their own pieces and refs in either order. Repeat for records,
lists and options. Remove the reverse-cache bug entry when covered.
Leave installation at the live paths to I4c.

Session I4a.1 — Workspace inputs and static identity allocation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Separate workspace inputs from runtime resources.** Move source-reader
   tests to RC. Exclude marked output even from file and text lookups. Verify
   the exact header (LF, CRLF or end of file), unmarked and lookalike files,
   orphans against ``.types`` and same-stem dyn files. Keep manual references
   to generated dyn definitions invalid. Never select between source and YAML
   by traversal order.
2. **Assign IDs before resolution.** Parse each ``.types`` once. Collect local
   record and exception keys, check the `sidecar rules <design.rst#source-identities>`_
   and reserve existing or fresh UUIDs in memory before resolving any imports,
   bases or fields. Do not allocate for aliases or wrappers. Cover missing
   sidecars, entries and IDs, two new types in different files with a forward
   dependency, ambiguous additions, explicit empty entries and unrelated
   orphans. Reject malformed sidecars and duplicate sidecar keys with source
   locations.

Session I4a.2 — Shared resolution, signatures and recovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Resolve once.** Register UUID-bearing definitions alongside handwritten
   definitions. Reuse the loader's name lookup and resolution for both. Never
   reparse handwritten YAML to recover IDs. Check shadowing, indirect headers,
   different local keys and declared names, nested paths and re-exports.
   Import identical ``item`` records from ``left.x`` and ``right.x`` through
   different aliases and assert both selected keys and field UUIDs. In
   ``resolve_mixed_imports`` check that ``sample_3.types`` uses the handwritten
   ``middle_2_record`` alongside the compiled ``middle_1_record``.
2. **Validate before persisting.** Fingerprint the resolved descriptions using
   the I1 encoding. Check existing signatures without refreshing them. Reject
   changed names or schemas even with no other copy, and conflicts between
   independently valid sidecars. Check moves, copies, independent forks and
   explicitly reused IDs constrained by retained entries. Verify every I1
   signature across the boot, base and RC workspaces, including workspaces
   nested under ``rc_test``. Require no sidecar edits on these inputs.
   In one compiler boot, compile a valid workspace, reject a conflicting
   build, repair it and compile again. Include a new UUID whose first attempted
   description fails its recorded signature. Verify the repaired description
   resolves to the same types and refs as in a fresh boot, and the original
   validated UUID still rejects a conflicting description.

Session I4a.3 — Sidecar persistence, type emission and publication
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Persist validated identities during ordinary builds.** Cover CLI and
   in-memory compilation. Static errors must precede workers and writes. Return
   sidecar edits separately, preserve unused entries, replace changed files
   atomically before publishing resources and verify a byte-stable second build.
   Never rewrite a handwritten resource.
2. **Emit from the same definitions.** Prepare marked type YAML with inline
   IDs, bases, ordered fields, nested wrappers and re-exported names. Require
   a checked ID for every declaration. Compare exact bytes and reload the
   result using I3. Check publication against references actually emitted.

Session I4b — Supply UUIDs to generated declarations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Expose declarations from accepted constructors.** Give the master one
   source of names, bases and fields for fingerprinting and emission. Cover
   production services and ``test_constructors.dyn.py``. ``multiple_roots``
   must report ``first``, ``second`` and their shared ``common`` base once
   each with the ``.service.t`` suffix.
   Detect incompatible claims on a provider-local key before allocation.
   ``root_collision`` must name both claims, fail the owning project and block
   dependent output while the independent project publishes. Never turn this
   into a workspace-wide UUID conflict. Failed, incomplete, unclassified and
   test-only declarations must not allocate anything.
2. **Allocate on the master before building roots.** Reuse I4a's allocation
   and signature checks for accepted service declarations and shared children.
   Pass a per-compilation ID lookup to constructor hooks before constructing
   types, instances or refs. Reject conflicts with static and other generated
   declarations before use or publication. Emit the same IDs inline. Keep
   incomplete inventories separate from known removals. Check retries, cached
   imports, tests contributing roots and reversed job order. Build a new service
   without a sidecar, add another to that file and rebuild. Verify the original
   ID survives and each new ID is persisted once. Fail a later test and, separately,
   fail output naming: persist an unambiguous ID from the accepted import, retain
   previous YAML and reuse that ID after repair. With incomplete discovery, defer
   additions that depend on knowing whether an unmatched entry is unused. Once
   complete, diagnose a missing service key paired with an unused entry before
   allocating. Check both the CLI and the in-memory result.
3. **Seed generated fixtures.** Commit source sidecars, not generated YAML. In
   ``output_recovery`` deliberately share the ``common`` ID between the library
   root and the sample's child: the test depends on equal pieces. Verify both
   workspaces independently, including library removal and local fallback.

Session I4c — Activate the wire format and bootstrap together
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Boot from a fresh checkout.** Commit the marked I2 files at their final
   paths with the UUID-aware runtime, producers and normal-build type emission.
   Boot master, worker and test projects before any compilation. Repeat without
   ``.types`` or sidecars and with malformed sources. Verify import and test
   ``internal_error_result`` reach different handlers.
2. **Compile a clean workspace.** Compile ``object_services`` and
   ``type_import_projects`` without prior workspace output. Reload the returned
   files with the YAML-only loader and check the selected types, including
   ``settings.t:defaults``. Verify a failed rebuild preserves IDs in retained
   output. Run the boot, base and RC suites before I5.

Session I5 — Type-only builds and bootstrap regeneration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Follow the `compiler bootstrap contract <design.rst#type-module-compilation>`_.

1. **Add explicit type-only compilation.** Reuse I4a emission without running
   dyn tests. Compare both build modes on successful projects. Verify record
   and exception names, inline IDs, bases, fields, nested wrappers and
   re-exported names after reloading YAML alone.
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

Session I6 — Prove persistence and runtime selection
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. **Prove cross-boot ancestry and persistence.** Check sets, dictionaries,
   field validation and subclass checks with equal types from separate boots.
   Verify that decoders construct values of the receiving boot's type.
   Serialize before moving a declaration to a differently named module in another
   directory. In a fresh boot load the old bundle and the moved definition;
   validate the value and dispatch through the moved type. Repeat for a
   cross-project copy and an independent fork. Assert stable refs for unchanged
   copies, distinct refs for forks and the actual qualified type selected on reload.
2. **Prove independent runtime registrations.** Add ``service_identity`` with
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

1. **Map consumer names to candidate targets.** Visit direct imports once in
   first alias order, then the local project. Within each project apply compiled
   registrations before manual ``config:config``. Test a manual override using
   an identical copy of the compiled type, then a later project's override of
   that manual registration.
   Preserve target identity across aliases and exclude transitive imports. Merge
   by validated type before name lookup. In both import orders, verify the last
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

Generate each project's ``service_creg`` registrations from its resolved S5a
targets. Specify who passes the layers to ``setup_system`` in P2 order. Loading
definitions alone does not activate a layer. Replace the temporary layer in
``test/service_runtime.py`` with the generated ``system_config``. Repeat P2's
selection checks, including manual overrides, both import orders, identical
copies, independent same-named services and subsystem isolation.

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

Keep application configuration out of the Python import recorder. Preserve P2
layer order: ``sorted_cfg_items`` sorts by content hash, not precedence.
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
