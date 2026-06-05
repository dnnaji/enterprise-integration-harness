# Agent Instructions

This repo is a Ballerina-first enterprise integration harness.

Keep the center executable Ballerina: typed services, integration flows,
adapters, policies, state, tests, and validation sensors. Do not turn the repo
into deployment automation, a dashboard, or a documentation-only framework.

The harness loop is:

```text
integration intent -> business concept model -> typed Ballerina integration -> risk-focused tests -> executable evidence
```

## Shape

- Real integration packages live under `integrations/<integration-slug>/`.
- Optional executable examples may live under `examples/<example-slug>/` once
  added; none are present in the blank template, and examples must pass the same
  package and harness guardrails as integrations.
- Use `bal new <slug>` for a package skeleton when helpful, then expand only
  into the files the integration earns:
  - `Ballerina.toml`: package manifest.
  - `types.bal`: source edge, canonical, target edge, outcome, and failure records.
  - `config.bal`: `configurable` values and secrets when there are enough to separate.
  - `connections.bal`: shared listeners, clients, or connector construction.
  - `service.bal`: inbound service/listener/resource boundary.
  - `flow.bal`: orchestration of mapping, policy, state, adapters, and outcome.
  - `mapping.bal`: source/canonical/target translations.
  - `policy.bal`: validation, routing, idempotency, value maps, retry, and replay decisions.
  - `*_adapter.bal` or `*_intake.bal`: outbound connector, generated client, HTTP client, receiver, or intake mechanics.
  - `state.bal`: durable outcome, replay, reconciliation, or idempotency state only when required.
  - `observability.bal`: custom spans, metrics, semantic events, or safe evidence only when required.
  - `fixtures/`: examples that support tests.
  - `tests/`: public contract and risk-focused behavior tests.

## Validation

Run before handoff when practical:

```sh
./tools/check.sh
```

Run one package:

```sh
cd integrations/<integration-slug>
bal format -d
bal build
bal test
```

For an example package, use `cd examples/<example-slug>` with the same commands.
The repo gate also runs strict `bal scan`; all scan findings block unless a rule
is explicitly demoted in `tools/check.py` with a reason.

Agent loop: model the concept, add one public or risk-focused test, implement
the smallest typed slice, run the narrowest package check then the repo gate,
and report the scenario exercised, validation result, deferred risk, and
residual risk.

## Conventions

- Ballerina HTTP services should bind a configurable `int` port, defaulting to `9090` unless a service has a clear reason not to.
- Bind external payloads to typed edge records early, translate to stricter canonical records before policy or side effects, and keep connector or raw HTTP code behind owned adapter boundaries.
- Public resources should return typed success or typed HTTP status records; do not leak internal failure records or opaque `http:Response` values.
- For durable idempotent flows, claim or reserve the idempotency key before calling an external target, then complete the outcome after the side effect.
- Keep shared database, broker, and connector clients behind `connections.bal` or an equivalent boundary; do not close shared clients from per-message state or adapter calls.
- Put schema DDL in explicit ensure, migrate, or schema setup functions, not hot-path state calls.
- Fixture and live modes must be truthful: live mode performs live work or fails explicitly; it never silently returns fixture evidence.
- Generated clients, `ballerinax/*` connectors, contract artifacts, and persistence code stay wrapped by owned service, mapping, policy, adapter, or state code.
- Use sequential `check` by default. Use workers, `start`, and `wait` only for independent concurrent calls whose side effects are safe to join.
- Use business-readable scenario names for public/risk-focused tests and README Scenario Proof rows. Keep Ballerina tests as the source of truth; add `.feature`/Gherkin files only when a human reviewer needs them as a maintained contract.
- While this template is blank, use `docs/patterns/`, `.agents/skills/verifying-ballerina-language/references/code-writing-tips.md`, and Ballerina By Example for idiomatic craft; once packages exist, inspect only packages that pass the gate.
- Adapter/intake headers must include `Target:`, `Idempotency/dedupe key:`, `Failure classification:`, `Cleanup behavior:`, `Timeout/retry stance:`, and `Safe evidence:`.
- Do not use vague approval words like "optimal", "robust", "clean", or "proper". State the concrete property instead.

## Deeper references

- `docs/concept-model.md`: concept-model vocabulary and EIP placement.
- `docs/integration-rules.md`: rulebook for integration package design.
- `docs/validation.md`: validation matrix and implementation handoff format.
- `docs/anti-patterns.md`: patterns to reject.
- `docs/patterns/`: short feed-forward pattern notes for service, adapter,
  mapping/policy/flow, and idempotent state boundaries.
