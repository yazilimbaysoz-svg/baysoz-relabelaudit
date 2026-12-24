# Plan — relabelaudit

**Baysöz Labs** <baysozlabs@proton.me>

## Goal

Deliver a production-grade, offline, deterministic CLI/library that lints Prometheus relabel configs and simulates label outcomes, with SARIF 2.1.0 CI gates.

## Delivered (v0.1.0)

- [x] Market research and architecture docs
- [x] Python package (`src/relabelaudit`) with CLI entrypoint
- [x] YAML parsing for common relabel config shapes
- [x] Static rule engine RP001-RP015
- [x] Deterministic simulator for core actions
- [x] Text/JSON/SARIF outputs
- [x] Pytest suite (rules, simulator, CLI)
- [x] Ruff + Semgrep clean
- [x] CI workflow
- [x] MIT license and Baysöz Labs attribution

## Next increments

- Add `--labels-file` and multi-sample simulation reports.
- Add rule packs for Prometheus Operator CRD field names and Alloy relabel blocks.
- Add JSON Schema export for findings.
- Add optional `--max-regex-length` / complexity guardrails.
- Add SARIF fingerprinting for stable code-scanning dedupe.
- Add fixture corpus from real-world public relabel configs.

## Quality gates

- `uv run pytest -q` — all green
- `ruff check --select E,F,W,S,B .` — zero findings
- `semgrep --config p/default --error .` — zero findings
- Live CLI smoke against valid and adversarial fixtures

## Release checklist

- Version in `pyproject.toml` and `__init__.py` aligned
- README includes real CLI output and Baysöz Labs attribution
- CI green
- `gh repo create` public push
- Factory result JSON written
