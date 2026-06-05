# Mapping, Policy, Flow Pattern

Keep translation, decisions, and ordering separate:

- `mapping.bal` translates source edge records into canonical records or target records.
- `policy.bal` validates, routes, classifies, retries, dedupes, or rejects.
- `flow.bal` orders mapping, policy, state, adapter calls, and outcome construction.

Core files should use named records. Raw `json`, `map<json>`, and `anydata`
belong at wire, generated-client, or adapter boundaries.
