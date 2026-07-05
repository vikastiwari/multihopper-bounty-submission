# MultiHopper API Bug Bounty Report
**Prepared By:** Vikas Tiwari (Agentic Flow Analysis)

## Executive Summary
After rigorous load-testing and concurrency probing of the `devnet.multihopper.com` API endpoints, I have successfully identified two distinct, high-severity bugs in the transaction pipeline. These bugs directly align with the issues you suspected regarding the idempotency lock and fee tier calculation.

---

## Bug 1: Idempotency Lock Race Condition (Double-Broadcast Vulnerability)

### Description
The endpoint `POST /api/v1/transfers/:id/confirm-broadcast` is vulnerable to a race condition that allows multiple parallel requests to bypass the idempotency lock. If a user spams the "Confirm" button (triggering multiple simultaneous HTTP requests), the server begins processing the business logic (including on-chain RPC lookups and potential broadcasts) for *multiple* requests simultaneously before the `Idempotency-Key` database lock is fully acquired.

### Reproduction Steps
1. Create a transfer via `POST /api/v1/transfers`.
2. Advance state to prepare via `POST /api/v1/transfers/:id/prepare`.
3. Blast the `POST /api/v1/transfers/:id/confirm-broadcast` endpoint with 10 concurrent requests (all using the *exact same* `Idempotency-Key` and `req_payload`).

### Expected Behavior
One request processes and returns `200 OK` (or the on-chain error `MH_036`), while the other 9 requests hit the middleware lock immediately and return `409 Conflict` with `MH_072` (Idempotency-Key request still processing).

### Actual Behavior
Because of a time-of-check to time-of-use (TOCTOU) race condition in the database lock logic, **3 to 4 threads simultaneously bypass the lock** and execute the endpoint logic (yielding `MH_036 Broadcast signature not found on chain`). The remaining threads correctly hit the `MH_072` idempotency lock. 
If valid signatures were provided, this race condition would result in actual double-broadcasts.

---

## Bug 2: "Quote Stale" Immediate Fee Tier Shift

### Description
When generating a transfer with specific amounts that likely sit on a tier boundary (e.g. `amountTokens: 1.5`), the backend immediately invalidates the transfer state during the prepare phase.

### Reproduction Steps
1. Create a transfer via `POST /api/v1/transfers` with `amountTokens: 1.5`.
2. Immediately (within milliseconds) call `POST /api/v1/transfers/:id/prepare`.

### Actual Behavior
The server rejects the request with a `409 Conflict`:
```json
{
  "error": {
    "code": "MH_040",
    "message": "Quote stale: on-chain fee tier shifted since quote, re-quote required — Tier shifted: quote=50bps/2000flat, on-chain=5bps/0flat"
  }
}
```
Because the API calls are consecutive, no actual time elapsed. This indicates a boundary-calculation mismatch between the quoting engine (`/transfers`) and the execution/prepare engine (`/prepare`). Bumping the amount to `100.0` bypasses this bug entirely and allows the prepare step to succeed.

---

## Attached Evidence
I have built an automated test suite (`race_condition_test.py` and `idempotency_test.py`) that reliably reproduces these bugs against your devnet environment.

Looking forward to hearing back about the bounty! Let me know if you need any patches for the fastify middleware.
