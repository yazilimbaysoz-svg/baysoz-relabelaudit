# Market Research — relabelaudit

**Author:** Baysöz Labs <baysozlabs@proton.me>  
**Date:** 2026-12-24  
**Domain:** systems-observability / Prometheus configuration safety

## Problem

Prometheus relabeling (`relabel_configs`, `metric_relabel_configs`, service-discovery `relabelings` in Prometheus Operator / Alloy / vmagent ecosystems) is the control plane for target selection, label normalization, metric shaping, and cost control. In production it is also a frequent source of outages and silent data loss:

- A `keep`/`drop` rule with an over-broad regex can drop all targets or metrics.
- `labeldrop` with `.*` removes every label including `__name__`.
- `hashmod` without a valid modulus is invalid.
- `labelmap` replacements without capture groups silently do nothing useful.
- Missing/invalid `source_labels` or `target_label` causes config confusion and runtime mismatch.
- Multi-rule chains are hard to reason about; operators lack a local "what will this do to my labels?" simulator.
- Teams discover issues after reload, after cardinality explosion, or after missing alerts.

## Evidence (live ecosystem signals)

- Prometheus docs issue #341 ("Document real world examples of using relabel_config") has long-running demand (32 comments), showing persistent operator confusion around relabel semantics.
- Prometheus issue #20780 proposes `promtool check scrape` to preview what Prometheus would ingest, indicating a gap between static config validation and behavioral confidence.
- VictoriaMetrics issue #8426 reports vmagent semi-silently failing on unsupported relabel regex config — a class of footgun that merits explicit linting.
- Prometheus issue #12355 ("labelkeep dropping internal labels") shows subtle relabel behavior surprises in real usage.
- Ecosystem search for "prometheus relabel simulator/lint" returns no dominant, focused, offline CLI/SARIF gate for relabel rule conformance and simulation (adjacent tools exist inside larger products, but not a small CI-first oracle).

## Existing alternatives

| Tool | Gap |
|---|---|
| `promtool check config` | Validates Prometheus config/schema broadly; does not provide a focused relabel footgun rule catalog, simulation report, or SARIF-native relabel gate. |
| Prometheus UI target relabel debug | Requires a running Prometheus and live targets; not offline, not CI-deterministic. |
| Grafana Agent / Alloy UI helpers | Product-coupled, not a standalone CI oracle. |
| Ad-hoc regex testing | Misses Prometheus-specific semantics (action behavior, hashmod, labelmap, keep/drop chain). |

## Product decision

Build **relabelaudit**: a small, offline, deterministic CLI/library that lints Prometheus relabel rule configs and simulates label outcomes.

### Why this is needed

- Prevents silent scrape/metric loss before deploy.
- Makes relabel behavior reviewable in pull requests.
- Produces SARIF 2.1.0 for GitHub code scanning / CI policy gates.
- Zero runtime dependency on Prometheus, Kubernetes, or SaaS.

### Scope (v0.1)

- Parse common YAML shapes: list, `relabel_configs`, `metric_relabel_configs`, `relabelings`, `rules`.
- 15 static rules (RP001-RP015) for correctness/footguns.
- Deterministic simulator for core actions: replace/keep/drop/hashmod/labelmap/labeldrop/labelkeep/lowercase/uppercase/keepequal/dropequal.
- CLI: `check`, `simulate`, `rules`.
- Outputs: text, JSON, SARIF 2.1.0.

### Non-goals

- Not a full Prometheus config parser.
- Not a live Prometheus scraper.
- Not a remote write/TSDB system.
- No network calls, no LLMs, no background services.

## Target users

- SRE/Platform teams reviewing Prometheus scrape configs.
- Observability platform owners managing fleet-wide relabel rules.
- CI pipelines gating config changes.
- Vendors/operators migrating between Prometheus, Agent, Alloy, vmagent.

## License & contact

MIT. Built by **Baysöz Labs** <baysozlabs@proton.me>.
