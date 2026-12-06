# U3-B Preview and Telemetry

U3-B adds operator previews to the current Core Bank. It uses the existing Candidate, Claim, Evidence, task, lease, artifact and usage-ledger records. The U3 phase introduces no schema migration.

## WP05

The Node administrator can call the following routes under `/api/v1/cognition/u3`.

- `GET /learning` reads a bounded, cursor-paginated list of Claims in the requested Bank. Each Claim includes source-root groups, replay tags and counterevidence coverage. An incomplete, revoked, unscoped or oversized evidence set defers the Claim as a unit. Advance the cursor to review later Claims.
- `POST /correction/preview` requires an explicit correction and a Claim in the requested Bank. It opens review regardless of statistical surprise. `POST /prediction/preview` scores a later, matching observation against the registered prediction and its calibration metadata.
- `POST /schema/preview` returns a version-pinned MERGE, UPDATE, CREATE or DEFER preview, retaining counterevidence and describing loss. Periodic and changed-context input is deferred. Drift remains a review signal.
- `POST /lifecycle/preview` accepts at most 32 distinct memories. Archive is blocked for active Claim or plan dependencies. Restore requires an existing version and confines changes to the specified reversible axis. Proposed changes include the expected version and inverse field values for a future governed submission.

U3 previews leave Claim confidence unchanged. The existing consolidation discard path also checks active dependencies during preview and apply.

## WP08

Set `MNEMOSYNE_U3_OBSERVABILITY=1` on an isolated Core node to evaluate operations. Install the optional service extra `.[u3]` for local hardware sampling. Existing Node and SDK clients continue to share the same Bank configuration.

- `GET /operations` reports the measured request denominator, latency, hardware pressure, EWMA quota, isolated task states and circuit state. Missing hardware signals or fewer than three foreground latency samples in the rolling window yield zero extra quota.
- `POST /operations/enqueue` deduplicates by Bank, policy, page and source revision. The standard dispatcher excludes these tasks. The Node administrator can request one bounded subprocess with `POST /operations/run`. Expiry, a foreground arrival and an operator stop fence or cancel the subprocess. Another authorized run can reconcile expired leases. `POST /operations/stop` controls the persisted stop switch.
- Traces use a server-generated request identifier and a server-digested tool-run identifier. The ledger stores a fixed numeric receipt schema. It omits request bodies, headers, text, file paths, credentials and exception text. Device milliseconds are observed elapsed time. Token, human review and rework values stay unknown until explicitly reported by the operator to `POST /operations/costs`. Net benefit requires comparable benefit and cost units and an affirmative safety result.

The processor persists only operational records and aggregate candidate counts. Post-preview authoritative writes, production deployment and host profile switching require separate authorization. MPC remains available to the existing experiment code. The U3-B operations path calls EWMA.
