---
name: testing-ballerina-integrations
description: Tests Ballerina integration behavior with vertical TDD. Use when adding or changing public contracts, adapter tests, state tests, service/client mocks, validation proof, or regression tests for ported iFlows.
---

# Testing Ballerina Integrations

Use this skill to prove Ballerina behavior with the smallest sufficient
vertical test loop. Use Ballerina's test framework through `bal test`,
`ballerina/test`, and `@test:Config`.

## Workflow

`docs/validation.md` is the source of truth for the validation matrix and
implementation handoff format. Use this skill as the execution loop:

1. Name the public behavior or risky concept.
2. Add one failing public, flow, policy, mapping, adapter/intake, cache, or state
   test for that behavior.
3. Implement the smallest typed Ballerina code that makes it pass.
4. Run the narrowest package check, then the repo gate when handing off.
5. Report scenario proof, validation, deferred risk, and residual risk using
   `docs/validation.md`.

Keep tests vertical: do not write all tests first, then all implementation.
Prefer service or flow tests for public promises; use focused unit tests only
when mapping, policy, adapter/intake, cache, or state is the risky concept.
If syntax, typing, isolation, transactions, connector behavior, or `bal` tool
behavior is uncertain, load `.agents/skills/verifying-ballerina-language` and
verify against the local distribution or official docs before claiming it.

## References

- https://ballerina.io/learn/test-ballerina-code/execute-tests/
- https://ballerina.io/learn/test-ballerina-code/test-services-and-clients/
- https://ballerina.io/learn/write-a-restful-api-with-ballerina/
