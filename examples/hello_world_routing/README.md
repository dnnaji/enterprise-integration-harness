# Hello World Routing

## Concept Model

- Contexts: Caller API, Greeting Orchestrator.
- Source edge: `GreetingRequest`.
- Canonical concept: `GreetingIntent`.
- Target edge: `GreetingOutcome` or `GreetingBadRequest`.
- Boundaries:
  - `service.bal`: HTTP intake and typed response contract.
  - `mapping.bal`: source-to-canonical translation.
  - `policy.bal`: routing and message policy decisions.
  - `flow.bal`: orchestration.

## Validate

```sh
cd examples/hello_world_routing
bal format -d
bal build
bal test
cd ../..
./tools/check.sh
```

## Scenario Proof

| Scenario | Source event/object | Target effect | Evidence | Test |
| --- | --- | --- | --- | --- |
| Formal greeting request | `POST /hello/greet` with `tone=formal` | Route = `formal`, message uses formal salutation | HTTP 201 JSON body with `route=formal` | `testGreetFormalToneContract` |
| Casual greeting request | `POST /hello/greet` with `tone=casual` | Route = `casual`, message uses casual salutation | HTTP 201 JSON body with `route=casual` | `testGreetCasualToneContract` |
| Blank-name validation | `POST /hello/greet` with blank `name` | Reject request without running greeting flow | HTTP 400 JSON body with `code=INVALID_NAME` | `testGreetRejectsBlankNameContract` |
| Flow routing policy | Canonical `GreetingIntent` with `tone=formal` | Policy picks formal branch | Returned `GreetingOutcome.route=formal` | `testFormalToneRoutesToFormalGreeting` |

## Risk Review

- Side effects: HTTP greeting endpoint returns computed content only; no external publish or persistence yet.
- Idempotency: Request includes optional `idempotencyKey`, but no durable claim/replay state is implemented in this slice.
- Adapter cleanup: No outbound adapter client exists yet, so no per-message close behavior is present.
- Fixture/live truthfulness: No fixture/live adapter mode is implemented yet; current behavior is in-process only.
- Public contract drift: `tests/public_contract_test.bal` asserts service status and body shape for formal, casual, and blank-name paths.
