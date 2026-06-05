# Adapter Boundary Pattern

Wrap raw HTTP clients, generated clients, and `ballerinax/*` connectors behind
owned adapter functions. The flow should call concepts such as
`fetchSourceRecord` or `publishTargetEvent`, not connector methods directly.

Side-effect adapters should declare these header markers: `Target:`,
`Idempotency/dedupe key:`, `Failure classification:`, `Cleanup behavior:`,
`Timeout/retry stance:`, and `Safe evidence:`.
