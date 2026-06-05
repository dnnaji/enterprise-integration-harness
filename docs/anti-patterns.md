# Anti-Patterns

- Passing raw `json` through the whole flow.
- Hiding business concepts inside generic helpers.
- Treating generated clients as the domain layer.
- Treating `ballerinax/*` connector clients as the domain layer.
- Treating the canonical concept as a universal enterprise model.
- Translating an iFlow step-by-step instead of naming the integration as code.
- Copying quickstart sample structure as production harness structure.
- Collapsing mapping, policy, adapter, and state behavior into `main.bal` once
  the integration has earned named boundaries.
- Acknowledging messages before durable outcome state exists.
- Calling a target system before claiming idempotency for a durable flow.
- Publishing, submitting, acknowledging, persisting, enqueueing, producing, or
  mutating target systems from a GET resource.
- Returning unclassified failures at integration boundaries.
- Letting live adapter mode return fixture evidence.
- Sharing an integration database as the cross-application contract instead of
  using owned state plus services or events.
- Closing a shared database, broker, or connector client from a per-message
  flow, adapter, or state function.
- Running schema DDL from a hot-path state function instead of an explicit
  ensure, migrate, or schema setup step.
- Using `checkpanic` in production integration code.
- Logging secrets or raw sensitive payloads.
- Splitting packages before conceptual boundaries are stable.
