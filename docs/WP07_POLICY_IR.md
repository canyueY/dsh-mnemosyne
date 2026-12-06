# WP07 Policy IR

WP07 adds a versioned WCD review envelope. The v1 object set is prompt, skill, procedure, tool contract, hook, decision, reminder and reframe. The DSH and desktop formats carry the same semantic IR and topological step order. The hook object is an inert review description. Review text remains inert in all formats.

## Core API

All routes are under `/api/v1/cognition/wp07` and require the Node administrator credential.

- `POST /compile` returns an artifact and SHA-256. `POST /verify` independently rebuilds the artifact, validates the scoped DAG and requires the declared effects to match the actions exactly. Both routes are stateless.
- `POST /register` records the verified artifact in the existing Bank. Approve, deploy and execute are separate POST requests under `/artifacts/{artifact_id}`. Each requires an explicit confirmation and its own scoped Permit from the existing `/api/v1/write-permits` endpoint. The Permit request binds the artifact digest, stage and, when executing, confirmed conditions and optional choice ID. The grant must carry exact WCD consent for the original subject, Bank and context.
- The executor can create an internal checkpoint or schedule a reminder in the same SQLite transaction as the execution receipt and Permit consumption. After a lost response or unknown commit, the Node host client reads the existing Permit receipt. It never retries the effect automatically. The same committed Permit replays its recorded summary. A competing Permit cannot duplicate the effects.
- `POST /reminders/{reminder_id}/poll` checks the durable reminder clock and the current grant. Pass `cancel: true` to cancel it. An eligible reminder returns a reminder receipt for the host to display. It remains a data record after polling.
- `POST /planning/preview` returns bounded plans, a Pareto frontier, EVSI candidates and an optional problem reframe for owner review. The original goal and success criteria are retained. The preview evaluates thought opportunities and does not dispatch actions.
- `POST /work/choice` samples the explicit integer-weight policy and records the actual selection probability before execution. Artifact identifiers identify a single trial and policy identifiers provide stable action labels across trials. Execute the selected artifact with its choice ID. `POST /work/credit` waits for maturity and matches the committed execution, underlying effect, and WP08 request denominator. It credits the observed manifest effect, with zero effect on Claim verification. `POST /work/offline` checks submitted causal assumptions and complete mature cohort coverage before calling the existing estimators. Insufficient propensity or support yields a refusal and no estimate.

Set `MNEMOSYNE_WP07_OPERATIONS=1` on an isolated Node to use the persistent endpoints. Set `MNEMOSYNE_U3_OBSERVABILITY=1` independently when evaluating request-backed credit. No migration is needed. The v1 host artifacts are JSON for static review, and the integration does not install host hooks or enable automatic execution.
