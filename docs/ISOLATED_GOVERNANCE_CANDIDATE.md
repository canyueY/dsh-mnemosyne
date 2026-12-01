# Mnemosyne isolated governance candidate

This branch publishes a source-only snapshot of the tested CCA and governed-write candidate: service code, SDK, plugin code, schema, and tests. It does not represent a production deployment or an integration into the default branch.

The candidate covers 25 registered governed operations. Permit consumption, write effects, and receipts are designed to commit together. Existing limitations still apply: cross-Bank content derivation remains out of scope, repair.apply records a proposal, and conflict compensation does not independently reverify TMS conclusions. Administrator adoption and the actual DSH and desktop hosts need separate validation.

## Release preparation

- Historical acceptance IDs and mandatory flags are preserved in the release tracking process. Tracking completion does not constitute acceptance of each case for a new artifact.
- Source integrity and requirement traceability checks are complete. Original planning sources, raw logs, local deployment records, and built binaries are retained outside this source publication.
- The baseline and compatibility decisions remain open. The governance integration work package has not started against the production target. This branch is for review and isolated testing.

The source snapshot and any new package built from it require their own test evidence. Historical test results belong to the historical artifact.
