# relabelproof

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-relabelproof/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-relabelproof/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

**relabelproof** is an offline Prometheus relabel config conformance, footgun, and simulation oracle with deterministic SARIF 2.1.0 CI gates.

Built and maintained by **Baysöz Labs** (`baysozlabs@proton.me`).

## Why this exists

Prometheus `relabel_configs`, `metric_relabel_configs`, and Prometheus-ecosystem `relabelings` are powerful but easy to misconfigure. A single bad rule can silently drop all targets, erase `__name__`, create unreachable rules, or produce invalid label names. `promtool check config` validates some schema aspects, but teams still lack a focused, offline, CI-friendly oracle that:

- lints relabel rule semantics and common footguns
- simulates rule chains against sample label sets before rollout
- emits deterministic SARIF 2.1.0 for code scanning / CI gates
- runs with zero services, zero network, zero local LLMs

See [docs/MARKET_RESEARCH.md](docs/MARKET_RESEARCH.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Features

- **Static linting**: 15 deterministic rules (RP001-RP015) covering invalid actions/regexes, missing fields, hashmod errors, labelmap capture mistakes, match-all labeldrop/keep, unreachable rules, and more.
- **Simulation**: step-by-step evaluation of a relabel chain against a JSON label set (keep/drop/replace/hashmod/labelmap/labeldrop/labelkeep/lowercase/uppercase/keepequal/dropequal).
- **CI formats**: human text, JSON, and SARIF 2.1.0.
- **Offline & deterministic**: pure Python + PyYAML, no external services.
- **Prometheus-compatible shapes**: accepts `relabel_configs`, `relabelings`, `metric_relabel_configs`, `rules`, or a plain YAML list.

## Install

```bash
uv venv
uv pip install -e .
```

## Usage

```bash
# Lint a relabel config (text)
uv run relabelproof check tests/fixtures/bad.yml

# Lint with JSON / SARIF for CI
uv run relabelproof check tests/fixtures/bad.yml --format json
uv run relabelproof check tests/fixtures/bad.yml --format sarif --output relabelproof.sarif

# Simulate a rule chain against a label set
uv run relabelproof simulate tests/fixtures/good.yml \
  --labels '{"__name__":"up","job":"api","__address__":"localhost:9090","__meta_kubernetes_pod_name":"mypod-1"}'

# List built-in rules
uv run relabelproof rules
```

## Real CLI output

```text
$ uv run relabelproof --version
relabelproof 0.1.0 — Baysöz Labs <baysozlabs@proton.me>

$ uv run relabelproof check tests/fixtures/bad.yml
relabelproof 0.1.0 — Baysöz Labs <baysozlabs@proton.me>
Source: tests/fixtures/bad.yml
Rules:  4
Result: FAIL (errors=4 warnings=0 infos=0)
- ERROR RP011 [nuke-all] (regex): labeldrop with match-all regex drops every label (including __name__)
- ERROR RP005 [bad-hashmod] (modulus): hashmod requires modulus > 0
- ERROR RP004 [bad-target] (target_label): invalid target_label '9job'
- ERROR RP002 [bad-regex] (regex): invalid regex '([unclosed': missing ), unterminated subpattern at position 0

$ uv run relabelproof simulate tests/fixtures/good.yml --labels '{"__name__":"up","job":"api","__address__":"localhost:9090","__meta_kubernetes_pod_name":"mypod-1"}'
relabelproof 0.1.0 — Baysöz Labs <baysozlabs@proton.me>
Source: tests/fixtures/good.yml
Rules:  4
Dropped: False
Final labels:
  __address__=localhost:9090
  __name__=up
  instance=localhost
  job=api
  pod=mypod-1
Steps:
  1. [match] keep-known-jobs (keep) kept
  2. [match] set-pod (replace) set pod=mypod-1
  3. [match] normalize-instance (replace) set instance=localhost
  4. [match] drop-meta (labeldrop) dropped __meta_kubernetes_pod_name;
```

## Architecture

```mermaid
flowchart LR
    A[YAML relabel config] --> B[Parser / normalizer]
    B --> C[Rule model]
    C --> D[Static lint engine\nRP001-RP015]
    C --> E[Simulator]
    F[JSON label set] --> E
    D --> G[Report builder]
    E --> G
    G --> H[Text]
    G --> I[JSON]
    G --> J[SARIF 2.1.0]
```

The engine is pure and deterministic: same input => same findings/order/output. No network, no daemons, no telemetry.

## Rule catalog

| ID | Severity | Description |
|---|---|---|
| RP001 | error | Unknown relabel action |
| RP002 | error | Invalid regular expression |
| RP003 | error | Action requires `target_label` |
| RP004 | error | Invalid `target_label` name |
| RP005 | error | `hashmod` requires `modulus > 0` |
| RP006 | warning | `labelmap` missing capture-group reference |
| RP007 | warning/error | Match action missing `source_labels` |
| RP008 | error | `keepequal`/`dropequal` require `target_label` and `source_labels` |
| RP009 | error | Replacement references non-existent capture group |
| RP010 | warning | Rule unconditionally sets a static target label |
| RP011 | error/warning | `labeldrop`/`labelkeep` uses match-all regex |
| RP012 | warning | Rule clears `__name__` via empty replacement |
| RP013 | info | Multi-source anchored regex may miss separator semantics |
| RP014 | warning | Unconditional drop/never-keep makes subsequent rules unreachable |
| RP015 | info | Duplicate rule name |

## Development

```bash
uv venv
uv pip install -e .
uv pip install pytest ruff
uv run pytest -q
uv run ruff check --select E,F,W,S,B .
```

## Security

See [SECURITY.md](SECURITY.md). Report issues to **Baysöz Labs** at `baysozlabs@proton.me`.

## License

MIT © 2026 Baysöz Labs <baysozlabs@proton.me>. See [LICENSE](LICENSE).
