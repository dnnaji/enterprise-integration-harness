# Integration Rules

Use these rules when adding or changing an integration package.

## Boundaries

**Harness policy.**

- Model inbound boundaries with Ballerina services and listeners.
- Construct service listeners with configurable `int` port values, not literal
  numeric ports, so parallel proof runs can override them per worktree.
- Model outbound boundaries with clients or connector wrappers.
- Keep raw `json`, `map<json>`, and `anydata` at wire or adapter boundaries;
  core `flow.bal`, `policy.bal`, and `mapping.bal` code should use named
  records.
- Map public domain failures to typed HTTP response records via inclusion such
  as `*http:Conflict` or `*http:NotFound`, wrapping a small public body record
  instead of returning the raw internal failure record.
- Do not return raw `http:Response` from resources unless the body is genuinely
  opaque.
- Resources that publish, submit, acknowledge, or mutate a target system should
  use POST/PUT, a worker trigger, or a scheduled flow. GET resources must not
  call `publish*`, `submit*`, `ack*`, `persist*`, `enqueue*`, `produce*`, or
  other target-side-effect adapters.
- Public service paths and response records should use the integration's
  canonical-domain language. Vendor names belong in adapter files, config keys,
  and source or target edge records.

## Enterprise Scenario Shape

**Harness policy.**

- Name the source business object in the source system's vocabulary.
- Name the target business action in the target system's vocabulary.
- Translate source and target terms through one narrow canonical concept before
  policy or side effects.
- Treat value maps and reference data as policy. Keep them named, typed, and
  tested when they affect routing, validation, accounting, payment, approval,
  or reconciliation behavior.
- Every irreversible create, submit, approve, update, acknowledge, or publish
  action must name an idempotency key, reconciliation key, and safe evidence.
- Reconciliation failures are typed outcomes, not generic adapter errors.
- Scenario and test names should describe business behavior, such as
  duplicate invoice reservation, rejected expense approval, or missing cost
  center mapping, instead of only naming implementation steps.
- Do not add `.feature` or Gherkin files by default. Add them only when a
  business, compliance, or vendor reviewer needs a maintained readable
  contract in addition to the Ballerina tests.

## Data Shape

**Ballerina fact to verify when syntax or typing is uncertain.**

- Ballerina is strongest when the integration model is expressed as data:
  records, unions, optional fields, tables, query expressions, and typed errors.
- Use closed records for owned contracts when extra fields are not part of the
  contract.
- Use open records or narrow structural types only when flexible incoming shape
  is deliberate.
- Label source edge records as tolerant or strict when provider shape can
  change. A tolerant source edge should use an open record and explicitly map
  only the fields policy needs; owned canonical and target records should stay
  closed when strictness is part of the contract.
- Keep event bodies as typed records through mapping and policy. Serialize to a
  string, byte array, connector message, or protocol-specific payload only at
  the target adapter boundary.
- Treat `ballerina/constraint` as boundary validation. Importing the module
  should come with annotations or explicit `constraint:validate` usage.

## Flow Safety

**Harness policy.**

- Translate edge records into a stricter canonical record before policy or side
  effects.
- Keep mapping, policy, adapter calls, and outcome construction named.
- For durable idempotent flows, claim or reserve the idempotency key before
  calling an external target, then complete the outcome after the side effect.
- Retry, circuit-breaker, and failover behavior belongs only where idempotency
  or durable state makes repeat side effects safe.
- Every side-effect adapter must declare its target, idempotency or dedupe key,
  failure classification, and cleanup behavior in a header comment at the top
  of the adapter file. List timeout, retry stance, and safe evidence when the
  adapter has them; promote the declaration to the README only for high-risk
  targets such as durable, irreversible, money-moving, or external publish/
  submit paths.
- When a client, producer, or session-like value has `close()`, cleanup should
  run after partial creation or send/submit failure, not only after the happy
  path.
- Shared database, broker, or connector clients belong in `connections.bal` or
  an equivalent package-level boundary. Per-message flow, adapter, and state
  functions should not close shared clients they did not create.
- Schema DDL belongs in an explicit ensure, migrate, or schema setup function,
  not in a hot-path state call that runs for every message or request.
- Use sequential `check` by default. Use `fork` with named workers, or
  `start`/`wait`, only when independent outbound calls are truly concurrent and
  target side effects are safe to join.
- Aggregate concurrent results into typed records and classify failures before
  returning from the flow.

## Fixture And Live Truthfulness

**Harness policy.**

- Fixture mode and live mode must be explicit.
- Live mode must perform live work or fail explicitly; it must not silently
  return fixture evidence.
- A function named `submit*` should call a real client in live mode or return a
  typed not-implemented/adapter failure.
- Fixture-only submitters should be named `fixture*` or guarded behind an
  explicit fixture mode.
- Package READMEs should list each run mode they support, such as fixture,
  local-live, deployed-smoke, or broker-backed. Skip modes the package does not
  use; for supported modes, state required config, side effects, and expected
  evidence.

## Evidence And Observability

**Harness policy.**

- Emit safe evidence from state transitions, not raw payload plumbing.
- Safe state and log evidence may include correlation or trace id, source
  request/event id, idempotency key, business key, flow/stage/adapter/source/
  target name, outcome or failure category, safe status, target acknowledgement
  or id, delivery/replay/attempt metadata, timestamp, and non-sensitive domain
  evidence named by the concept model.
- Event-producing integrations should require `eventId`, `source`, event type
  or signal kind, `observedAt`, and typed data. Add `correlationId`,
  `dedupeKey`, `schemaVersion`, and transport metadata when the flow earns
  them; do not require optional metadata by habit.
- Do not store or log transport payloads, secrets, auth headers/tokens, raw
  source or target responses, or sensitive identifiers unless redacted or hashed.
- Use runtime observability through `Config.toml` where sufficient. Add
  `observability.bal` only for custom spans, metrics, semantic events, or safe
  evidence required by the proof.

## Generated And Connector Code

**Harness policy.**

- Generated clients and contract artifacts must stay separated and wrapped by
  owned service, mapping, policy, adapter, intake, or state code.
- Generated diffs must not hide business behavior changes.
- Treat code or contract artifacts from Ballerina tool commands such as
  `bal openapi`, `bal graphql`, `bal asyncapi`, `bal grpc`, `bal persist`, or
  installed domain tools such as `bal health`, `bal edi`, `bal wsdl`, and
  `bal xsd` as generated or tool-owned until wrapped by harness code.
- Use `ballerina/*` as core standard-library space and `ballerinax/*` as vendor
  connector or integration-module space.
- When copying from upstream samples, verify snippets against the local
  distribution and current Ballerina docs before committing.

## Compiler Feedback

**Ballerina fact to verify; harness policy when choosing a design response.**

- Treat Ballerina compiler hints about isolation and concurrency as design
  feedback.
- If SQLite or other mutable state makes isolated resources awkward, explicitly
  choose serialized lean v1 behavior in the package README or a focused comment.
- Do not use `checkpanic` in production integration code to silence an error
  return. Propagate with `check` and classify, or handle with `do` and `on fail`.
