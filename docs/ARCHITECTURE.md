# Architecture — relabelaudit

**Baysöz Labs** <baysozlabs@proton.me>

## Overview

`relabelaudit` is a deterministic offline oracle for Prometheus relabel rules. It has three layers:

1. **Parse/Normalize** (`engine.py`) — loads YAML, accepts common config shapes, validates rule objects into a typed model.
2. **Analyze** (`rules.py`) — runs static conformance/footgun rules (RP001-RP015) over the normalized model.
3. **Simulate** (`simulator.py`) — applies relabel actions to an input label set step-by-step, producing a trace.

The CLI (`cli.py`) wires inputs/outputs and exit codes.

## Data flow

```text
YAML file -> load_rules_from_yaml_text() -> [RelabelRule]
  -> lint_rules() -> [Finding] -> report (text/json/SARIF)
  -> simulate()   -> SimulationResult -> report (text/json)
```

## Modules

- `model.py` — dataclasses: `RelabelRule`, `Finding`, `SimulationStep`, `SimulationResult`.
- `rules.py` — pure lint rules. No I/O.
- `simulator.py` — pure simulation. Uses Python `re` fullmatch semantics and MD5 for hashmod (Prometheus-compatible modulus behavior) marked `usedforsecurity=False`.
- `engine.py` — YAML loading, shape normalization, report/SARIF builders.
- `cli.py` — argparse CLI, exit policy.
- `__main__.py` — `python -m relabelaudit`.

## Determinism

- No network, no clock, no randomness.
- Findings are emitted in rule-evaluation order.
- SARIF rule catalog is built from encountered findings in stable order.
- JSON output uses fixed structure.

## Exit codes

- `0` — success / no failing findings per `--fail-on`.
- `1` — findings at/above fail threshold.
- `2` — usage or input error.

## Security posture

- Treats input YAML as untrusted data; uses `yaml.safe_load`.
- No shell execution, no templating, no deserialization gadgets.
- Regex evaluation uses Python `re`; adversarial regexes are a known ReDoS surface in general, but inputs are local config files under operator control. Rules report invalid regexes; execution is bounded by local process context.
- No secrets stored.

## Extensibility

New rules are added by extending `rules.py` and the catalog in `cli.py`/docs. New actions can be added to `simulator.py` with matching model validation.

## Attribution

Designed and implemented by **Baysöz Labs** <baysozlabs@proton.me>.
