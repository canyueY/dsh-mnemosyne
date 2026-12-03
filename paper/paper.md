---
title: 'Mnemosyne: An Open-Source Local-First Cognitive Infrastructure for Personal AI Agents'
tags:
  - Python
  - TypeScript
  - large language models
  - cognitive memory
  - AI agents
  - reproducibility
authors:
  - name: Luo Wang
    orcid: 0009-0008-6416-561X
    affiliation: 1
affiliations:
  - name: Independent Researcher
    index: 1
date: 03 December 2026
bibliography: paper.bib
---

# Summary

`Mnemosyne` (v2.0.0) is an open-source, local-first cognitive memory infrastructure designed for Large Language Model (LLM) agents and agent research workflows, implementing the architectural design introduced in [@wang2026mnemosyne]. Unlike stateless vector-store wrappers or cloud-hosted memory APIs, `Mnemosyne` separates the execution engine (`service/`, a standalone Python Node exposing REST and Model Context Protocol (MCP) [@anthropic2024mcp] interfaces) from the isolated data directory (`Memory Bank`, backed by SQLite [@hipp2020sqlite] with Write-Ahead Logging), and provides both Python/TypeScript SDKs and a host adapter layer (`src/`) for agent harnesses. By enforcing explicit provenance tracking, bounded-budget retrieval, schema migration with atomic snapshots, and compatibility adapters for external memory formats, `Mnemosyne` enables researchers and developers to build, inspect, and benchmark persistent agent memory systems locally with strict data isolation.

# Statement of Need

Persistent memory is essential for LLM agents operating over long horizons, yet existing memory tools often pose two obstacles for reproducible research and personal data governance:

1. **Lack of local isolation and reproducibility**: Many agent memory frameworks rely on remote SaaS endpoints or tightly coupled vector databases where retrieval side effects, feedback signals, and schema changes cannot be cleanly isolated, snapshotted, or rolled back across experimental runs.
2. **Fragmented interfaces and migration barriers**: Researchers comparing memory paradigms—such as Mem0 [@chhikara2025mem0], Zep/Graphiti [@rasmussen2025zep], Letta/MemGPT [@packer2023memgpt], or LangChain document stores—frequently face incompatible storage schemas and lack standardized mechanisms to import, audit, and benchmark historical memory traces without mutating production stores.

`Mnemosyne` addresses these gaps by providing a self-contained, Apache-2.0 licensed local Node architecture. Each `Memory Bank` operates as an isolated SQLite-backed data unit with deterministic schema migrations, explicit read/write authorization boundaries, and built-in verification scripts that run against ephemeral temporary banks without touching personal data.

# Architecture and Key Capabilities

`Mnemosyne` 2.0 unifies the core cognitive service and host integration into a single repository (`dsh-mnemosyne`):

- **Standalone Memory Node (`service/`)**: Implemented in Python (>=3.10) using FastAPI [@ramirez2018fastapi], Uvicorn, and Pydantic. It exposes versioned `/api/v1` REST endpoints, optional MCP server bindings, and three CLI entry points (`mnemosyne`, `cognitive-memory`, `cognitive-memory-cli`) for lifecycle management (`discover`, `diagnose`, `plan`, `install`, `connect`, `verify`, `upgrade`, `rollback`).
- **Multi-Language SDKs and Host Adapter**: Includes a Python client, a typed TypeScript SDK (`service/sdk-ts/`), an automated `onboarding` skill, and a Node.js (>=20) plugin adapter (`src/`) exposing 15 standardized memory and cognition tools (e.g., `memory_search`, `memory_get`, `memory_context`, `memory_propose`, `memory_feedback`, `memory_observe`).
- **Safe Snapshots and Cross-System Migration**: Provides atomic SQLite WAL backup and restore utilities alongside a staged migration pipeline (`memory migrate plan/run/verify/history/rollback`) supporting JSON, JSONL, CSV, Markdown, SQLite, and exported traces from Mem0, Zep/Graphiti, Letta, and LangChain, plus a `/api/v1/compat/mem0` compatibility subset.
- **Verification and Reproducibility Suite**: Ships with automated unit, contract, recovery, retrieval, and security test suites (`service/tests/`), complemented by standalone verification scripts (`verify_clean_install.py`, `verify_memory_continuity.py`, `verify_theory_loops.py`).

# Research Usage and Availability

In research workflows, `Mnemosyne` serves as an experimental testbed for evaluating long-term memory retrieval, evidence-backed belief updates, and bounded cognitive task loops. Researchers can spin up isolated temporary banks via the verification scripts, ingest external benchmark exports while preserving original provenance metadata, and compare retrieval or verification policies under fixed dependency locks (`requirements-runtime.lock`).

The source code is openly available on GitHub (`https://github.com/canyueY/dsh-mnemosyne`) under the Apache-2.0 license, with research snapshot releases archived on Zenodo [@wang2026mnemosyne_software].

# Acknowledgements

The author thanks the open-source maintainers of FastAPI, SQLite, Pydantic, and Qdrant whose components support Mnemosyne's local runtime and evaluation adapters. Generative AI coding assistants (Codex and Gemini) were used to assist with boilerplate test scaffolding, CI/documentation polishing, and cross-platform script verification; all architectural code, invariants, and test suites were reviewed, executed, and verified by the author.

# References
