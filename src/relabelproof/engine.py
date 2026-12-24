from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .model import Finding, RelabelRule, SimulationResult
from .rules import lint_rules
from .simulator import simulate


class RelabelProofError(ValueError):
    pass


def load_rules_from_yaml_text(text: str, source: str = "<input>") -> list[RelabelRule]:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise RelabelProofError(f"YAML parse error in {source}: {e}") from e
    return _parse_rules_data(data, source)


def load_rules_from_file(path: str | Path) -> list[RelabelRule]:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise RelabelProofError(f"cannot read {p}: {e}") from e
    return load_rules_from_yaml_text(text, str(p))


def _parse_rules_data(data: Any, source: str) -> list[RelabelRule]:
    if data is None:
        return []
    if isinstance(data, dict):
        # Accept common shapes: {relabel_configs: [...]}, {relabelings: [...]}, {rules: [...]}
        for key in ("relabel_configs", "relabelings", "metric_relabel_configs", "rules"):
            if key in data:
                data = data[key]
                break
        else:
            # maybe a single rule dict
            if "action" in data or "source_labels" in data or "target_label" in data:
                data = [data]
            else:
                raise RelabelProofError(
                    f"{source}: expected a list of relabel rules or a mapping with relabel_configs"
                )
    if not isinstance(data, list):
        raise RelabelProofError(f"{source}: relabel rules must be a list")
    rules: list[RelabelRule] = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise RelabelProofError(f"{source}: rule[{i}] must be a mapping")
        try:
            rules.append(RelabelRule.from_dict(item, i))
        except ValueError as e:
            raise RelabelProofError(f"{source}: {e}") from e
    return rules


def analyze_rules(rules: list[RelabelRule]) -> list[Finding]:
    return lint_rules(rules)


def analyze_file(path: str | Path) -> dict[str, Any]:
    rules = load_rules_from_file(path)
    findings = analyze_rules(rules)
    return build_report(findings, source=str(path), rule_count=len(rules))


def simulate_file(path: str | Path, labels: dict[str, str]) -> dict[str, Any]:
    rules = load_rules_from_file(path)
    result = simulate(rules, labels)
    return build_simulation_report(result, source=str(path), rule_count=len(rules))


def build_report(findings: list[Finding], source: str, rule_count: int) -> dict[str, Any]:
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    infos = sum(1 for f in findings if f.severity == "info")
    return {
        "tool": "relabelproof",
        "version": __version__,
        "vendor": "Baysöz Labs",
        "contact": "baysozlabs@proton.me",
        "source": source,
        "rule_count": rule_count,
        "summary": {
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
            "ok": errors == 0,
        },
        "findings": [f.to_dict() for f in findings],
    }


def build_simulation_report(
    result: SimulationResult, source: str, rule_count: int
) -> dict[str, Any]:
    steps = []
    for s in result.steps:
        steps.append(
            {
                "rule_name": s.rule_name,
                "action": s.action,
                "matched": s.matched,
                "kept": s.kept,
                "before": s.before,
                "after": s.after,
                "note": s.note,
            }
        )
    return {
        "tool": "relabelproof",
        "version": __version__,
        "vendor": "Baysöz Labs",
        "contact": "baysozlabs@proton.me",
        "source": source,
        "rule_count": rule_count,
        "simulation": {
            "input_labels": result.input_labels,
            "dropped": result.dropped,
            "dropped_by": result.dropped_by,
            "final_labels": result.final_labels,
            "steps": steps,
        },
    }


def report_to_text(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"relabelproof {report['version']} — {report['vendor']} <{report['contact']}>")
    lines.append(f"Source: {report['source']}")
    lines.append(f"Rules:  {report['rule_count']}")
    if "summary" in report:
        s = report["summary"]
        lines.append(
            f"Result: {'OK' if s['ok'] else 'FAIL'} "
            f"(errors={s['errors']} warnings={s['warnings']} infos={s['infos']})"
        )
        findings = report.get("findings", [])
        if not findings:
            lines.append("No findings.")
        else:
            for f in findings:
                loc = f" [{f['rule_name']}]" if f.get("rule_name") else ""
                field = f" ({f['field']})" if f.get("field") else ""
                lines.append(
                    f"- {f['severity'].upper()} {f['rule_id']}{loc}{field}: {f['message']}"
                )
    if "simulation" in report:
        sim = report["simulation"]
        suffix = f" by {sim['dropped_by']}" if sim.get("dropped_by") else ""
        lines.append(f"Dropped: {sim['dropped']}{suffix}")
        if sim.get("final_labels") is not None:
            lines.append("Final labels:")
            for k in sorted(sim["final_labels"].keys()):
                lines.append(f"  {k}={sim['final_labels'][k]}")
        lines.append("Steps:")
        for i, st in enumerate(sim["steps"], 1):
            status = "DROP" if not st["kept"] else ("match" if st["matched"] else "skip")
            lines.append(
                f"  {i}. [{status}] {st['rule_name']} ({st['action']}) {st['note']}"
            )
    return "\n".join(lines)


def report_to_sarif(report: dict[str, Any]) -> dict[str, Any]:
    findings = report.get("findings", [])
    rules_meta: dict[str, dict[str, Any]] = {}
    results = []
    for f in findings:
        rid = f["rule_id"]
        if rid not in rules_meta:
            rules_meta[rid] = {
                "id": rid,
                "name": rid,
                "shortDescription": {"text": rid},
                "fullDescription": {"text": f["message"]},
                "defaultConfiguration": {"level": _sarif_level(f["severity"])},
                "helpUri": "https://github.com/yazilimbaysoz-svg/baysoz-relabelproof",
                "properties": {"tags": ["prometheus", "relabel", "observability", "ci"]},
            }
        results.append(
            {
                "ruleId": rid,
                "level": _sarif_level(f["severity"]),
                "message": {"text": f["message"]},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": report.get("source", "relabeling.yml")}
                        }
                    }
                ],
                "properties": {
                    k: v
                    for k, v in {
                        "rule_name": f.get("rule_name"),
                        "field": f.get("field"),
                        "evidence": f.get("evidence"),
                    }.items()
                    if v
                },
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "relabelproof",
                        "version": report.get("version", __version__),
                        "informationUri": "https://github.com/yazilimbaysoz-svg/baysoz-relabelproof",
                        "organization": "Baysöz Labs",
                        "rules": list(rules_meta.values()),
                    }
                },
                "results": results,
                "invocations": [
                    {
                        "executionSuccessful": True,
                        "properties": {
                            "vendor": "Baysöz Labs",
                            "contact": "baysozlabs@proton.me",
                        },
                    }
                ],
            }
        ],
    }


def _sarif_level(severity: str) -> str:
    if severity == "error":
        return "error"
    if severity == "warning":
        return "warning"
    return "note"
