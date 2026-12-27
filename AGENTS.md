# Hyperapp instructions

## Simplicity

- Prefer the simplest implementation correct under reasonable assumptions.
- Trust internal callers. Document non-obvious API contracts in comments
  above the narrowest applicable class, property, or method rather than
  enforcing them defensively. Validate at meaningful boundaries.
- Design for actual usage. Inspect callers before adding flexibility,
  configuration flags, or abstractions.
- Preserve cheap operations. Before broadening a contract at a runtime
  cost, identify a caller or explicit design requirement that needs it.
  Otherwise, keep the narrower contract and document its assumptions.
- Test required behavior. Avoid turning hypothetical use cases into
  requirements just because the implementation supports them.
- Require evidence of meaningful benefit before complicating code
  for performance or memory optimization.
- If a potentially important feature or safeguard has a sound rationale
  but materially complicates the design, explain the trade-off, recommend
  an option, and ask the user before adding or omitting it.
- Before finishing, review the changes for unnecessary complexity.

## Planning

- Be precise about required behavior, but leave implementation
  freedom wherever the design permits it.
- Specify objectives, constraints, dependencies and acceptance
  criteria. Defer implementation details until the relevant stage
  approaches.
- Distinguish requirements from illustrative examples. Preserve
  non-obvious regression cases and the rationale behind constraints.
- Keep lasting decisions and invariants in design documents.
  Keep migration plans focused on remaining work, ordering and
  completion criteria.
