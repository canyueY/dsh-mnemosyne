# Mnemosyne 2.0 (English Guide)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24723977.svg)](https://doi.org/10.5281/zenodo.24723977)

When citing the `research-20261202` research snapshot in a paper, use its version DOI [10.5281/zenodo.24723977](https://doi.org/10.5281/zenodo.24723977). See [CITATION.cff](CITATION.cff) for citation metadata.

**Mnemosyne** is an open-source, local-first cognitive memory infrastructure for AI agents. Rather than treating conversation logs or vector retrieval hits as verified facts, Mnemosyne separates the execution core (`service/`, a standalone Python Node exposing REST and MCP interfaces) from the isolated data store (`Memory Bank`, backed by SQLite with Write-Ahead Logging), and ships a Node.js host adapter (`src/`) plus Python and TypeScript (`service/sdk-ts/`) SDKs.

> **Repository Boundary**: `canyueY/dsh-mnemosyne` is the unified Mnemosyne 2.0 repository (`Apache-2.0`). `service/` contains the Python Cognitive Memory Node, REST/MCP APIs, and `sdk-ts/`; root `src/` + `package.json` provide the DeepSeek Harness (DSH) adapter; `legacy/dsh-plugin/` is an archived 0.2 plugin.
> **Capability Scope**: Mnemosyne 2.0 delivers evidence-backed memory ingestion, truth maintenance (`tms/`), bounded cognitive loops (`CognitiveLoops`), and cross-system migration adapters. Open-ended structure discovery, online multi-node federation, and autonomous self-evolution remain on the **Roadmap** (not yet shipped).

---

## Quick Start (Local Isolated Development)

### Prerequisites
- **Python** `>= 3.10`
- **Node.js** `>= 20` (for the DSH adapter and TypeScript SDK)

### 1. Install the Python Service
```bash
git clone https://github.com/canyueY/dsh-mnemosyne.git
cd dsh-mnemosyne/service
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 2. Run Automated Tests & Isolated Verification
```bash
# From service/, build the SDK before running the cross-language tests
npm --prefix sdk-ts ci
npm --prefix sdk-ts run build
python -m pytest tests -q

# Isolated temporary-bank verification scripts (never touch personal data)
python scripts/verify_clean_install.py
python scripts/verify_theory_loops.py

# Node.js adapter & TypeScript SDK checks (from repo root)
cd ..
npm run check
npm test
node --test service/sdk-ts/test/retrieve.test.mjs
```

The pet and Workspace bridge test uses a separate MurasamePet checkout with its
own `.venv`. Set `MNEMOSYNE_TEST_DESKTOP_ROOT` to that checkout's absolute path to
enable the test against a temporary loopback service.

### 3. CLI Entry Points
Once installed, the Python package exposes:
- `mnemosyne` — Node lifecycle CLI (`discover`, `diagnose`, `plan`, `install`, `connect`, `verify`, `upgrade`, `rollback`)
- `cognitive-memory` — Service runner
- `cognitive-memory-cli` — Memory & migration CLI (`memory migrate plan/run/verify/history/rollback`)

---

## Architecture Overview

- `service/src/cognitive_memory/`: Core cognitive objects (`claims`, `evidence`, `knowledge`, `cognition`, `tms`, `verification`, `governance`, `strategy`, `storage`).
- `service/sdk-ts/`: Typed TypeScript client SDK.
- `src/`: Node.js adapter registering 15 standardized `memory_*` / `cognition_*` tools.
- `service/docs/`: Detailed architecture, API, and implementation reports (including `REPO_BASELINE.md` and `2.0/THEORY_IMPLEMENTATION_2026_11_01.md`).

## License

Licensed under the [Apache-2.0 License](LICENSE). See [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
