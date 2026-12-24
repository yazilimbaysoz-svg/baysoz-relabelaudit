from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RelabelRule:
    action: str = "replace"
    source_labels: tuple[str, ...] = ()
    separator: str = ";"
    target_label: str | None = None
    regex: str = "(.*)"
    modulus: int = 0
    replacement: str = "$1"
    name: str = ""  # optional human label for reporting

    @staticmethod
    def from_dict(d: dict[str, Any], index: int = 0) -> "RelabelRule":
        action = str(d.get("action", "replace")).lower()
        src = d.get("source_labels", [])
        if isinstance(src, str):
            src = [src]
        if not isinstance(src, list):
            raise ValueError(f"rule[{index}].source_labels must be a list")
        target = d.get("target_label")
        if target is not None:
            target = str(target)
        modulus = d.get("modulus", 0)
        try:
            modulus = int(modulus)
        except (TypeError, ValueError) as e:
            raise ValueError(f"rule[{index}].modulus must be an integer") from e
        name = str(d.get("name", f"rule[{index}]"))
        return RelabelRule(
            action=action,
            source_labels=tuple(str(s) for s in src),
            separator=str(d.get("separator", ";")),
            target_label=target,
            regex=str(d.get("regex", "(.*)")),
            modulus=modulus,
            replacement=str(d.get("replacement", "$1")),
            name=name,
        )


@dataclass
class Finding:
    rule_id: str
    severity: str  # error|warning|info
    message: str
    rule_name: str = ""
    field: str = ""
    evidence: dict[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.evidence is None:
            self.evidence = {}

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
        }
        if self.rule_name:
            out["rule_name"] = self.rule_name
        if self.field:
            out["field"] = self.field
        if self.evidence:
            out["evidence"] = self.evidence
        return out


@dataclass
class SimulationStep:
    rule_name: str
    action: str
    matched: bool
    kept: bool
    before: dict[str, str]
    after: dict[str, str]
    note: str = ""


@dataclass
class SimulationResult:
    input_labels: dict[str, str]
    dropped: bool
    dropped_by: str | None
    final_labels: dict[str, str] | None
    steps: list[SimulationStep]
