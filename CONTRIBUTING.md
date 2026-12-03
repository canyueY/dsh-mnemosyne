# Contributing to Mnemosyne

Thank you for your interest in contributing to **Mnemosyne**! Contributions spanning bug fixes, documentation improvements, migration adapters, retrieval/truth-maintenance tests, and benchmark reproducibility enhancements are warmly welcome.

## Ground Rules

1. **Strict Personal Data Isolation**: Never commit personal databases (`*.db`, `data/`, `runtime/`), API keys (`.env`), or ad-hoc benchmark caches. All automated tests and verification scripts must target ephemeral temporary directories or isolated `Memory Bank` instances.
2. **Epistemic & Boundary Invariants**: Changes to core memory modules (`claims`, `evidence`, `verification`, `tms`, `governance`) must preserve:
   - `Retrieval != Verification`
   - `Self-Output != Evidence`
   - `Utility != Truth`
   - Transitive provenance-root deduplication and non-destructive tombstoning (`cascade_memory_invalidated`).

## Local Development Setup

### Prerequisites
- Python `>= 3.10`
- Node.js `>= 20`

### 1. Python Service & TypeScript SDK
```bash
cd service
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
npm --prefix sdk-ts ci
npm --prefix sdk-ts run build
```

### 2. Required Verification Checks Before Opening a PR

Run the full test and verification suite locally before submitting a pull request:

```bash
# From service/
python -m pytest tests -q
python scripts/verify_clean_install.py
python scripts/verify_theory_loops.py

# From repository root
cd ..
npm run check
npm test
node --test service/sdk-ts/test/retrieve.test.mjs
```

Note: The optional host integration test `test_pet_and_workspace_hit_the_same_node` requires a local host checkout configured via `MNEMOSYNE_TEST_DESKTOP_ROOT` and is automatically skipped otherwise.

## Submitting Pull Requests & Reporting Issues

- **Bug reports / feature proposals**: Please open an issue using the templates under `.github/ISSUE_TEMPLATE/`. Include OS, Python/Node versions, reproduction steps, and expected vs. actual behavior.
- **Pull requests**: Keep changes focused and well-tested; reference related issues in `.github/PULL_REQUEST_TEMPLATE.md` and confirm all CI checks in `.github/workflows/ci.yml` pass.
- **AI-assisted contributions**: If generative AI tools were used to draft code or documentation, please note this transparently in your PR description and verify all outputs manually.

## Code of Conduct

All contributors are expected to uphold our [Code of Conduct](CODE_OF_CONDUCT.md).
