RC migration: markers, probes, constructors, services and actors
----------------------------------------------------------------

Work on ``master``. Compare service and actor behavior with the ``commands-1`` tag
(``132c95d88``). `The RC design <design.rst>`_ defines the contracts; this plan orders
the remaining work and gives acceptance criteria. **Next: S4.**

Completed foundation
++++++++++++++++++++

* S1 (``d82ceb594``): job-scoped marker activation and exact marker-path lookup.
* S2 (``531a7b563``): generic probes, binding-aware unwrapping and isolated job subsystems.
* S3 (``9ee7c28b9``): constructor collection, cached declaration replay, successful-result
  transport and atomic acceptance on the master. ``CompiledModuleTarget.constructors``
  exposes the accepted constructors for one provider.

Later changes enforce module-scope imports in tests (``b33576bfd``, ``1f3185243``)
and route the build through the owning projects (``c7f4dc44c``). A failed consumer
project must not suppress a successful provider project's output.

Working rules
+++++++++++++

Review each stage before advancing. Update ``design.rst`` with decisions, implemented
behavior, remaining limitations and the workspaces that exercise them. Keep code and
its resource registrations together. Use additional worker configurations for test-only
markers. Keep the current scheduler, message jobs and runtime resource formats.

Use provider Paths and semantic keys for dependencies. Only a target's owner constructs
its name. Preserve project-local classification and publication: foreign tests consume
completed providers; manual modules remain as written. Keep service and actor policy
out of generic probes. Reuse ``job_active``, the job subsystem and the constructor
collector. Cached wrappers must not retain job bindings.

For generated output, compare exact YAML and compile again with that output loaded;
require byte-identical files. Run stateful cases with one and four workers. From S5a
onward, load and invoke generated services and actors in a fresh runtime without probes.
General fixtures, ``ctx_actor``, UI markers and the legacy ``System``, ``SystemJob``
and cache infrastructure are outside this migration.

S4 — Multiple resource roots
+++++++++++++++++++++++++++++

Keep ``CompiledModuleTarget.result`` as the importable Python module. Give project
output a separate collection of roots per location. Once a compiled module's import
and test dependencies resolve, use a test constructor to contribute roots alongside
the module. Do not introduce service provider targets yet.

Extend ``base/resource/name.dyn.py`` to start from every root. The dumper already
groups named pieces by location. Reuse ``resource_name_creg`` and add naming context
only where a concrete piece cannot derive a unique name. Preserve loaded manual names
and discard previous names at replaced locations.

Decide how to place shared children and how to represent equal roots explicitly
requested at different locations. The current piece-to-location map can silently
drop one placement. Make the outcome independent of job completion order and ensure
each reference is valid from the referring project.

Verify unreferenced roots, nested attributes, service ``record_mt`` round trips,
shared children, equal roots and replacement of a previous generation. A name clash
must identify both pieces and fail the owning project without losing independent
projects' output. Leave source-less configuration files to S5b.

S5a — Object services and provider identity
+++++++++++++++++++++++++++++++++++++++++++

Before choosing configuration representations, inventory the default ``DictConfigCtl``
and explicit ``ctl=`` uses at ``commands-1``. Include type keys, list structures,
data values and their combinations, flat lists, records and custom data-service
controllers. Record mappings to current controllers and gaps in ``design.rst``.
Implement general controller support in S7.

Support ``@mark.service`` and ``@mark.service()`` on synchronous zero-argument object
services. Return the original function. Emit the attribute, service type, service
and ``service_actor`` with its object adapter. Index manual providers from runtime
resources and configuration, including configuration files without module targets.
Define name visibility across project imports, ambiguity and duplicate handling.
Do not require hand-written probe configurations.

Verify stable provider identity, missing and duplicate manual providers, aliases
and cross-project visibility. Invoke the generated service through ``setup_system``
with an explicit test registration until S5b generates that registration.

S5b — Project configuration and replacement
+++++++++++++++++++++++++++++++++++++++++++

Generate project ``service_creg`` registrations. Decide where compiler-owned
configuration lives, how it composes with manual configuration and how the loader
recognizes it on the next compile. Keep the missing-source error for arbitrary
orphaned generated files. Do not index stale generated registrations as manual
providers or count the previous generation as a duplicate.

Define what replaces a file when its last contribution disappears. The CLI currently
writes only returned files; omission alone leaves stale registrations on disk.
Limit replacement or removal to compiler-owned output of successful projects.

Verify fresh runtime lookup using generated configuration alone, coexistence with
manual configuration, adding and removing services between builds, removal of the
last registration, and a subsequent clean reload. Exercise the CLI on disk: failed
projects retain their previous files while independent successful projects update.

S6a — Service bindings
++++++++++++++++++++++

Implement service parameter splitting and lazy object versus factory inference in
concrete service probes. Compare defaults, positional and keyword calls with
``commands-1`` before defining supported signatures. Cache instances and partials
in ``probe.state``. Normalize equivalent bindings before constructor comparison.

Verify object and factory calls, equivalent rediscovery through different call
syntax, conflicting final bindings and reuse of a cached wrapper across jobs.

S6b — Provider dependencies and readiness
+++++++++++++++++++++++++++++++++++++++++

Represent provider availability, known constructors and complete resources only
where callers need distinct readiness conditions. A local tested module can supply
a recorded probe without waiting for its own tests. Services needing no test must
still complete. The project first-import barrier decides module roles; it does not
prove that all providers are known. Allow relevant import retries before diagnosing
a missing provider.

Track application requirements by provider across attempts, separately from Python
imports. ``services.*`` still denotes boot services. Resolve names in the provider's
visibility scope and distinguish missing, ambiguous, pending and failed providers.

Verify manual and compiled dependency chains, two modules tested together, late
provider discovery, failed discovery, cycles and foreign consumers. Vary result
order to check that readiness and diagnostics do not depend on worker scheduling.

S6c — Job configuration, injection and retries
++++++++++++++++++++++++++++++++++++++++++++++

Extend ``subsystem_factory`` to compose job configuration before resolving services,
preserving the pre-seeded probe context. Merge contributions by actual configuration
keys. Inject services into test parameters through this subsystem.

Retry an incomplete job only when an application requirement can advance it.
Keep requirements through retries and success, but publish constructors only from
a successful job. A new code import discovered during a test remains an error;
``htypes`` must be imported at module scope. Do not use ``is_preloaded`` to bypass
these rules.

Verify progress and no-progress cases, test-module import retries, test execution
retries, failure after a partial discovery, worker reuse and fresh-runtime invocation.
Check that neither configuration nor failed call observations leak into the next job.

S7 — Configuration controllers
++++++++++++++++++++++++++++++

Use the S5a inventory to implement the default configuration contract, controller
registration and config-only declarations collected at import. Bind configuration
before service arguments. Merge layers according to each controller's semantics.

Verify record, typed-dict and data-dict configurations, config-only and factory
services, layered manual and generated configuration, and runtime reload. Distinguish
a typed registry miss from ordinary missing data using resolver context, not an
arbitrary internal ``ConfigKeyError``. List remaining unsupported variants explicitly.

S8 — Generator service lifecycle
++++++++++++++++++++++++++++++++

Add synchronous generator object adapters. Identify the owner separately for a
worker job and an application subsystem. Cache the first yield and finalize exactly
once in reverse construction order while dependencies and context are still usable.
Clearing probe state does not run finalizers. Generator factories remain caller-owned.

Verify normal application shutdown and successful, failed and incomplete jobs.
Diagnose zero or multiple yields and teardown errors. A finalizer failure vetoes
publication without hiding the primary error. Decide async object and generator
compatibility separately from factories returning awaitables.

S9 — Typed and untyped actors
+++++++++++++++++++++++++++++

Dispatch ``mark.actor.<registry>`` by full marker path. Reuse S6 dependency resolution
and retries with registry identity and type ref as the requirement key. Use the actual
registry instance. A typed declaration makes a provider known early but still needs
a final binding; an untyped actor discovers its type on a call.

Emit ``system.actor`` with service refs and ``typed_item`` registrations in registry
configuration. Verify direct and registry-mediated calls, injected services, multiple
types per function, merged entries, cross-project conflicts and failed tests. Check
that an uncalled untyped actor emits no registration and an unresolved typed binding
gets a diagnostic.

S10 — Methods and compatibility review
++++++++++++++++++++++++++++++++++++++

Verify class methods, supported static method ordering, inherited attribute paths
on the actual subclass, bound probe unwrapping, cached reuse and equivalent calls
with defaults and keywords. Compare declared-type behavior with ``commands-1`` and
reassess legacy bootstrap-registry restrictions against current registries.

Run the marker, probe, constructor, service and actor suites, including the worker,
second-pass and fresh-runtime checks above. Audit ``design.rst`` against observed
behavior and record remaining compatibility gaps.
