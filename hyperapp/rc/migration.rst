RC markers, probes, constructors, services and actors — revised migration
-------------------------------------------------------------------------

Steps
+++++

- ``[x]`` S1: Generic job-scoped markers (accepted d82ceb594).
- ``[x]`` S2: Generic job-scoped probes and isolated job subsystems (4bcca3a36).
- ``[x]`` S3: Constructor collection and successful-result transport.
- ``[ ]`` S4: Multiple resource roots and deterministic naming/dumping.
- ``[ ]`` S5: Basic object services, provider identity and generated configuration.
- ``[ ]`` S6: Probed services, dependency targets, test injection and retries.
- ``[ ]`` S7: Service configuration and controller compatibility.
- ``[ ]`` S8: Generator service lifecycle.
- ``[ ]`` S9: Typed and untyped actors with registry requirements.
- ``[ ]`` S10: Actor methods, inheritance and final compatibility review.

Reference and evidence
++++++++++++++++++++++

Accepted markers: resources-2 d82ceb5949b712b0fa997871b266de8c5eb7710a.
Current completed foundation: resources-2 4bcca3a36 (RC: Add generic job-scoped probes).
The earlier probe WIP 9a91abc36 is superseded; its APIs and tests are not requirements for later sessions.
Behavioral reference: master 132c95d888f903434eeebf61952950502029538b.

Rechecked on 2026-11-07: generic probe/context APIs, subsystem creation and isolation, marker dependency
binding, import/test jobs and results, constructor integration points, cached module behavior and the session
plan. Rechecked master's constructor collector and successful import/test result handling; master has not
changed from the preceding comparison of services and actors.

Validation: ``/home/seva/proj/hyperapp/hyperapp/resources-2/run_tests.sh hyperapp/base/test/test_mark.py
hyperapp/base/test/test_system.py hyperapp/rc/test/`` — 86 passed, including one/four-worker probe and
isolation workspaces. This validates the completed foundation against these suites, not future
constructor/service behavior.

The former WIP's named-service runtime, service parameter inference, loaded probe config targets and
requirement kinds are absent from the completed foundation. They remain work for concrete service/actor
sessions, not interfaces to restore.

The remaining sequence S3-S10 is unchanged. S3 now has precise snapshot/cleanup and cached-declaration
requirements; S6 must extend the existing job subsystem for job configuration, and S8 must add explicit
finalization rather than treating current reference cleanup as shutdown.

Constraints
+++++++++++

Preserve accepted marker activation: base/mark.dyn.py markers_activated and job/marker_registry.dyn.py. Marker
lookup uses full marker-path tuples; actor registry suffix dispatch must be integrated deliberately, not
assumed to match master's top-level marker registry.

Preserve the completed probe API: ProbeBase(path, fn), real_fn(value), probe.context, probe.state,
context.discoveries and context.invite(service_ref). Cached probes retain immutable metadata/resource
references, not contexts, injected instances or bound resolvers. job/context.dyn.py:job_active creates a fresh
subsystem and seeds the same probe context before direct or transitive service resolution. Reuse this
lifecycle; do not introduce a second collector/context/runtime with independent lifetime. A collector adapter
may interpret constructor discoveries without making the generic opaque sink service-specific.

Keep the resources-2 scheduler, message jobs, import rules and runtime resources. Provider identity uses Path;
activation uses exact dynamic Python module identity. Use existing worker test configuration injection rather
than hard-coding test markers in production config. Code and required resource wiring belong together.

Workers return serializable discoveries only on successful jobs. The master reconstructs constructors and
mutates the graph. Incomplete attempts may return requirements, but not final constructors. Preserve discovery
ownership across nested calls and cached modules. Equivalent rediscoveries are idempotent; contradictory
constructors for one provider/key must not be silently last-wins. Do not reject differing call syntax when it
produces the same binding.

Do not add generated application services to the ``services.*`` import prefix: it remains boot services. Keep
application/config dependency transport distinct from generated Python imports. Unknown service names and
typed registry misses need explicit resolver context, not classification of arbitrary internal ConfigKeyError
as an application actor requirement.

Do not restore fixtures, ctx_actor, UI markers, legacy System/SystemJob or cache infrastructure. Minimal
service-parameter injection into tests is allowed in S6. Do not reset/amend/drop WIP commits or commit/push
without user instruction.

Update design.rst in each implementation. Exact expected YAML and two-pass compilation remain required.
Stateful cases use one and several workers. Runtime reload tests must execute generated services/actors
without probes.

S2 — Generic probes
+++++++++++++++++++

Complete in 4bcca3a36. ProbeBase stores Path and the wrapped callable; real_fn is the binding-aware recursive
unwrapping entry point. Both method decorators remain outermost. Current-job lookup replaces per-wrapper
migration lists. Per-probe state is identity-keyed and job-local; the discovery sink is opaque and closes on
exit.

Marker definitions/lookup are worker-lived, but template dependencies bind by resource reference to a fresh
job subsystem. setup_system provides subsystem_factory by replaying immutable declarations; per-call
service-instance bindings are seeded before dependency resolution and are not inherited by children.
Transport/job dispatch and boot services deliberately retain their existing lifetime. Mutable job
services/config/registry caches do not.

Existing coverage includes wrapper cycles, bound receivers and descriptors, metadata/execution,
mutable/transitive service and registry isolation, job cleanup/release, and one/four-worker integration. All
discoveries currently disappear at exit, including successful ones. No constructor result transport or managed
resource finalization exists yet.

S3 — Constructor transport
++++++++++++++++++++++++++

Add typed constructor pieces, collector, successful import/test result fields, master constructor registry and
handlers. Define minimal hooks for provider registration, probe configuration and final component construction
only as used by a test constructor. Preserve provider ownership and equivalent rediscovery across cached
module imports; account for decorators not rerunning on cached animation. Validate before applying updates and
report malformed/conflicting constructors as target failures. No legacy fixture hooks or parallel scheduler.

Build on the existing context.discoveries sink and job_active lifecycle. Keep generic entries opaque;
explicitly distinguish constructor declarations from other diagnostic/test entries. A constructor collector
may be a thin job-scoped consumer rather than a second independent discovery store.

Serialize a candidate snapshot to immutable pieces/refs while the job context is still active, after
successful module discovery or full test execution. Do not read discoveries after exit: ProbeContext clears
them and their associated state in place. Publish the snapshot only if execution, discovery/serialization,
requirement collection and scope cleanup all succeed. Otherwise discard it. Retaining live constructor
objects, callbacks or job services past exit is not a substitute for serialization. Keep result transmission
outside the job scope and preserve internal-error reporting for collection/serialization failures.

Separate stable import-time declarations from invocation observations. Cached module animation skips
decorators; establish a minimal explicit recollection/replay contract keyed by exact recorded module identity
and provider Path. Any retained declaration metadata must be immutable and contain no job bindings. A module
successfully imported inside a test that later fails can stay cached: a later successful test must not lose
its declarations, but must not inherit the failed test's call observations. Changed recorded pieces must not
reuse stale declarations. Preserve the rule that test modules themselves produce no final resources, even when
cached test wrappers are callable.

Decode and validate the returned constructor batch, ownership and conflicts before finalizing target state or
attaching its outputs. A bad later entry must not leave earlier entries applied from the same rejected batch.
Test this at the master handler boundary; do not build a general graph transaction framework for speculative
future hooks. Resource generation/naming remains S4, concrete provider semantics S5-S6.

Acceptance: import/test roundtrip; multiple providers in one job; constructor type decoding and provider
attribution; equivalent rediscovery vs conflict; exact cached-module reuse including failed-test-then-success;
changed recorded module identity; no publication after execution, requirement collection, serialization or
cleanup failure; detached state at transmission; no retained job subsystem; one/multiple-worker equivalence.
Prove real master-side collection/application with a minimal test constructor, without requiring production
resource output before S4.

S4 — Resource output
++++++++++++++++++++

Separate module code result from output roots. Extend naming/dumping to retain constructor-produced
unreferenced roots and referenced children. Prefer existing resource_name_creg conventions; introduce minimal
explicit naming context only if concrete pieces cannot derive unique names. Do not preselect a wholesale
preferred-name replacement. Support service record_mt dumping. Preserve loaded manual names, replace generated
locations consistently, and report collisions. Handle source-less compiler-owned config output without
treating every autogenerated orphan as valid.

Acceptance: multi-root test constructor, nested attrs, record_mt roundtrip, collisions, previous generated
resources, byte-identical second compile. No generic provider framework yet.

S5 — Basic services
+++++++++++++++++++

First real consumer of constructors/output. Port @mark.service and @mark.service() for zero-argument
synchronous object services. Service marker returns original function. Emit .attr, .service.t, .service,
service_actor with object adapter and project service_creg configuration. Establish provider Path,
service-name lookup visibility/ambiguity rules and manual-provider indexing from real runtime
resources/config, rather than requiring handwritten RC probe_config wrappers. No silent duplicates or
previous-generation self-conflicts. Preserve manual config when selecting generated output location; define
composition explicitly.

Acceptance: compile then invoke from fresh setup_system; duplicate/missing manual provider cases;
cross-project visibility and stable service identity; generated config second-pass stability. Config-only
service deferred to S7 because default controller semantics are not settled.

S6 — Probed services and dependencies
+++++++++++++++++++++++++++++++++++++

Introduce provider-ready, constructor-known and complete-resource semantics as needed for services; do not
mechanically copy three old target classes. Module output waits on constructor discovery; tests get recorded
probes without waiting for their own complete module. Completion for a service requiring no test must remain
possible. Discovery barriers must allow relevant import retries before declaring providers missing.

Port service parameter splitting/lazy object-vs-factory behavior, minimal service injection into test
parameters, service requirement transport and runtime configuration delivery. Attribute used requirements to
the provider, not just the job; retain them through retry and success. Merge configuration contributions by
actual keys. Separate import deps from config deps; do not use is_preloaded to evade import rules. Add focused
errors for contradictory final bindings and known-but-unresolved service providers. Test defaults/kwargs
against master explicitly; do not claim unrestricted Python signatures based on legacy argument-count
splitting.

Reuse the existing subsystem_factory/job_active boundary for resolved job configuration. The current factory
replays only its parent's declarations and accepts scoped service instances; job-specific configuration layers
need an explicit extension. Compose those declarations before resolving services, preserve pre-seeded context
identity, and isolate every job's service/adapter/config registries. Do not construct a parallel named-service
runtime or use worker cache mutations as configuration delivery. Name-to-service-reference lookup remains
concrete service policy. Cache objects/partials through probe.state, not wrapper attributes.

Acceptance: factories, dependency chains, both modules tested together, manual and compiled dependencies,
retry progress/no-progress, cycles, failed discovery, worker reuse and fresh-runtime invocation.

S7 — Configuration
++++++++++++++++++

Compare master default DictConfigCtl and real ctl= usages with current Record/TypedDict/DataDict controllers.
Document exact mappings and missing runtime work. Implement the default config contract and config-only
import-time constructors here, with controller registration and config-before-service-args ordering. Merge
configurations using controller semantics; never equate every config with a typed registry. Preserve manual
config composition. Inventory remaining master controller variants explicitly; unsupported errors do not count
as full parity. General config fixtures stay outside scope.

Acceptance: record/typed/data cases, config-only and factory services, layered configs, typed requirement vs
ordinary missing-data errors, fresh-runtime reload.

S8 — Lifecycle
++++++++++++++

Add synchronous generator object service adapters and explicit owner shutdown. First yield supplies cached
service; teardown exactly once, reverse order, including failure/incomplete jobs. Report zero/multiple-yield
and teardown errors; generator factories remain caller-owned factories. Cleanup completes before publishing
job success. Verify ordinary application shutdown as well as worker teardown. Async factories may return
awaitables; asynchronous object/generator lifecycle is a separate compatibility decision because master
probe/production behavior differs. Do not silently claim async parity or implement fixtures.

S2 clears references and permits garbage collection; it does not run service finalizers. Extend that existing
lifetime boundary with explicit finalization rather than relying on garbage collection or mistaking
context.close/state clearing for service shutdown. A finalizer error must veto a candidate success/constructor
snapshot. Preserve any primary execution error in the resulting diagnostic, and run relevant finalizers while
their required job services/context are still usable.

S9 — Basic actors
+++++++++++++++++

Implement full-path marker dispatch for mark.actor.<registry>, preserving S1 exact lookup semantics. Bare
actors register a key only after a call deduces its type; typed decoration supplies an early probe provider,
but still needs final binding discovery. Reuse actual service instances/registries, not disconnected synthetic
registry copies. Resolve (registry identity, type) requirements and choose tested/recorded vs complete
providers without self-cycles. Use provider Path and type refs; emit system.actor with service refs and
inline/config typed_item registrations appropriate to current YAML. Do not require legacy standalone
actor-cfg-item resources without a concrete need.

Acceptance: direct untyped calls, typed registry-mediated calls, injected services, registry-entry merging,
multiple types discovered by one function, uncalled untyped actor emits no registration, typed pending
discovery is diagnosed, cross-project conflicts, failed tests and fresh-runtime invocation.

S10 — Methods and final review
++++++++++++++++++++++++++++++

Implement/test classmethods, supported staticmethod ordering, inherited actual-subclass attribute paths, bound
probe unwrapping and cached reuse. Distinguish declared-type behavior on master from newer ctx_actor type
validation; do not import later semantics. Re-evaluate obsolete legacy bootstrap-registry bans against current
registries. Verify default/keyword parameter binding and equivalent rediscovery.

Run final marker/probe/constructor/service/actor suites, one/multiple workers, two-pass compiles and runtime
reload. Audit design.rst against actual behavior and list any remaining master compatibility gaps. No
ctx_actor or general fixtures.

Session workflow
++++++++++++++++

Run implementation sessions sequentially in the same branch; review before advancing. S1 and S2 are complete;
next is S3, constructor collection and successful-result transport. Prompts should include their constraints
directly so no separate common preamble is required. Finish each session with tested behavior, design
decisions recorded in code/docs, and remaining limitations; repository/docs are the next session's source of
truth.
