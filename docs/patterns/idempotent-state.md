# Idempotent State Pattern

For durable idempotent flows, claim or reserve the idempotency key before the
external side effect. Complete the durable outcome after the target call. A
replay should read the existing outcome instead of repeating unsafe work.

State code should expose domain operations such as `claimPaymentRequest` or
`recordPriceObservation`, not database plumbing.
