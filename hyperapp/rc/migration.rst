RC migration: markers, probes, constructors, services, fixtures and actors
--------------------------------------------------------------------------

Work on ``master``. Compare service, fixture and actor behavior with the ``commands-1`` tag
(``132c95d88``). `The RC design <design.rst>`_ defines the contracts; this plan orders
the remaining work and gives acceptance criteria. **Next: S5a.**

Completed foundation
++++++++++++++++++++

* S1 (``d82ceb594``): job-scoped marker activation and exact marker-path lookup.
* S2 (``531a7b563``): generic probes, binding-aware unwrapping and isolated job subsystems.
* S3 (``9ee7c28b9``): constructor collection, cached declaration replay, successful-result
  transport and atomic acceptance on the master. ``CompiledModuleTarget.constructors``
  exposes the accepted constructors for one provider.
* S4: multiple resource roots per location, including constructor contributions after
  local tests, deterministic placement, project-owned output errors and ``record_mt``
  round trips. RC ignores previous output, so a repaired consumer can rebuild after
  a provider removes a root.
  See `Resource output <design.rst#resource-output>`_ and the ``multiple_roots``,
  ``equal_roots``, ``root_collision`` and ``output_recovery`` workspaces.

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

For generated output, compare exact YAML and compile again with that output present;
require byte-identical files. Check loadability separately with the runtime resource
loader. Run stateful cases with one and four workers. From S5a onward, load and invoke
generated services and actors in a fresh runtime without probes.
``ctx_actor``, UI markers and the legacy ``System``, ``SystemJob`` and cache
infrastructure are outside this migration.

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
configuration lives, how it composes with manual configuration and how RC recognizes
its output path without a matching source. Keep the missing-source error for arbitrary
orphaned generated files.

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
In ``rc.sh``, ``base/pick_refs.tests.dyn.py:test_service`` should now receive the
manual ``pick_refs`` service. ``bundler.tests`` still needs fixtures (S8b).

S7 — Configuration controllers
++++++++++++++++++++++++++++++

Use the S5a inventory to implement the default configuration contract, controller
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

S8b — Test fixtures
+++++++++++++++++++

Start with fixtures declared in the test module. Support ``@mark.fixture.obj``
for injected objects and ``@mark.fixture`` for inferred objects and factories.
Resolve fixture and service dependencies through the S6 job subsystem. Define
name precedence and diagnose missing, ambiguous and cyclic dependencies. Compare
``ctl=``, configuration fixtures and async behavior with ``commands-1`` and
document compatibility decisions.

Support shared fixtures through ``fixtures`` imports. Propagate fixture roles
from local tests through fixture imports at the project first-import barrier.
Reject mixed use as ordinary or tested code. Verify that foreign imports cannot
reclassify a provider and fixture modules never get compiled targets or output.

Verify nested dependencies, reuse within a test and isolation across tests,
retries and cached imports. Exercise S8a teardown on success, failure and
incomplete attempts. With one and four workers, require ``rc.sh`` to exit zero
with all ``bundler.tests`` and ``pick_refs.tests`` tests passing and no generated
files in the bootstrap projects.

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

Run the marker, probe, constructor, service, fixture and actor suites, including the worker,
second-pass and fresh-runtime checks above. Audit ``design.rst`` against observed
behavior and record remaining compatibility gaps.
