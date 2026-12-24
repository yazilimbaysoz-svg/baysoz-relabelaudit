from __future__ import annotations

import re
from typing import Iterable

from .model import Finding, RelabelRule

VALID_ACTIONS = {
    "replace",
    "keep",
    "drop",
    "hashmod",
    "labelmap",
    "labeldrop",
    "labelkeep",
    "lowercase",
    "uppercase",
    "keepequal",
    "dropequal",
}

# Actions that require a valid target_label
TARGET_REQUIRED = {"replace", "lowercase", "uppercase", "hashmod"}
# Actions that use source_labels for matching logic
SOURCE_MATCH_ACTIONS = {
    "replace",
    "keep",
    "drop",
    "hashmod",
    "lowercase",
    "uppercase",
    "keepequal",
    "dropequal",
}

LABEL_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _is_valid_label_name(name: str) -> bool:
    return bool(LABEL_NAME_RE.match(name))


def _has_capture_group(regex: str) -> bool:
    # crude but effective: any unescaped '(' indicates a group/capture syntax start
    # count any '(' not preceded by backslash
    i = 0
    while i < len(regex):
        if regex[i] == "\\":
            i += 2
            continue
        if regex[i] == "(":
            return True
        i += 1
    return False


def lint_rules(rules: Iterable[RelabelRule]) -> list[Finding]:
    findings: list[Finding] = []
    rules = list(rules)

    for idx, r in enumerate(rules):
        rn = r.name or f"rule[{idx}]"

        # RP001 invalid action
        if r.action not in VALID_ACTIONS:
            findings.append(
                Finding(
                    rule_id="RP001",
                    severity="error",
                    message=f"unknown relabel action '{r.action}'",
                    rule_name=rn,
                    field="action",
                    evidence={"action": r.action, "valid": sorted(VALID_ACTIONS)},
                )
            )
            continue

        # RP002 invalid regex
        try:
            compiled = re.compile(r.regex)
        except re.error as e:
            findings.append(
                Finding(
                    rule_id="RP002",
                    severity="error",
                    message=f"invalid regex '{r.regex}': {e}",
                    rule_name=rn,
                    field="regex",
                    evidence={"regex": r.regex, "error": str(e)},
                )
            )
            compiled = None

        # RP003 target_label required for certain actions
        if r.action in TARGET_REQUIRED:
            if not r.target_label:
                findings.append(
                    Finding(
                        rule_id="RP003",
                        severity="error",
                        message=f"action '{r.action}' requires target_label",
                        rule_name=rn,
                        field="target_label",
                    )
                )
            else:
                # RP004 invalid target_label
                # target_label itself may be templated via labelmap replacement, but for
                # replace/hashmod/lowercase/uppercase it is a literal label name.
                if r.action != "labelmap" and not _is_valid_label_name(r.target_label):
                    findings.append(
                        Finding(
                            rule_id="RP004",
                            severity="error",
                            message=f"invalid target_label '{r.target_label}'",
                            rule_name=rn,
                            field="target_label",
                            evidence={"target_label": r.target_label},
                        )
                    )

        # RP005 hashmod modulus must be > 0
        if r.action == "hashmod":
            if r.modulus <= 0:
                findings.append(
                    Finding(
                        rule_id="RP005",
                        severity="error",
                        message="hashmod requires modulus > 0",
                        rule_name=rn,
                        field="modulus",
                        evidence={"modulus": r.modulus},
                    )
                )

        # RP006 labelmap replacement must reference a capture group
        if r.action == "labelmap":
            if compiled is not None and not _has_capture_group(r.regex):
                findings.append(
                    Finding(
                        rule_id="RP006",
                        severity="warning",
                        message=(
                            "labelmap regex has no capture group; replacement cannot reference "
                            "a match group"
                        ),
                        rule_name=rn,
                        field="regex",
                        evidence={"regex": r.regex},
                    )
                )
            if "$" not in r.replacement:
                findings.append(
                    Finding(
                        rule_id="RP006",
                        severity="warning",
                        message=(
                            "labelmap replacement does not reference a capture group (e.g. $1)"
                        ),
                        rule_name=rn,
                        field="replacement",
                        evidence={"replacement": r.replacement},
                    )
                )

        # RP007 source_labels required for match actions
        if r.action in SOURCE_MATCH_ACTIONS and not r.source_labels:
            # keep/drop with no source_labels match against empty string - often a footgun
            findings.append(
                Finding(
                    rule_id="RP007",
                    severity="warning" if r.action in {"keep", "drop"} else "error",
                    message=(
                        f"action '{r.action}' has no source_labels; behavior is often unintended"
                    ),
                    rule_name=rn,
                    field="source_labels",
                )
            )

        # RP008 keepequal/dropequal need target_label and source_labels
        if r.action in {"keepequal", "dropequal"}:
            if not r.target_label:
                findings.append(
                    Finding(
                        rule_id="RP008",
                        severity="error",
                        message=f"action '{r.action}' requires target_label",
                        rule_name=rn,
                        field="target_label",
                    )
                )
            if not r.source_labels:
                findings.append(
                    Finding(
                        rule_id="RP008",
                        severity="error",
                        message=f"action '{r.action}' requires source_labels",
                        rule_name=rn,
                        field="source_labels",
                    )
                )

        # RP009 replacement references $N but regex has no such group
        if compiled is not None and r.action in {"replace", "labelmap", "hashmod"}:
            refs = [int(m) for m in re.findall(r"\$([0-9]+)", r.replacement)]
            if refs:
                n_groups = compiled.groups
                for ref in refs:
                    if ref > n_groups:
                        findings.append(
                            Finding(
                                rule_id="RP009",
                                severity="error",
                                message=(
                                    f"replacement references ${ref} but regex has only {n_groups} "
                                    f"capture group(s)"
                                ),
                                rule_name=rn,
                                field="replacement",
                                evidence={
                                    "replacement": r.replacement,
                                    "groups": n_groups,
                                    "ref": ref,
                                },
                            )
                        )

        # RP010 default match-all replace with no source_labels and static replacement
        if (
            r.action == "replace"
            and r.regex in (".*", "(.*)")
            and r.target_label
            and not r.source_labels
            and "$" not in r.replacement
        ):
            findings.append(
                Finding(
                    rule_id="RP010",
                    severity="warning",
                    message=(
                        f"rule unconditionally sets '{r.target_label}' to static value "
                        f"'{r.replacement}'"
                    ),
                    rule_name=rn,
                    field="replacement",
                    evidence={"target_label": r.target_label, "replacement": r.replacement},
                )
            )

        # RP011 labeldrop/labelkeep with default match-all regex
        if r.action == "labeldrop" and r.regex in (".*", "(.*)", ".+"):
            findings.append(
                Finding(
                    rule_id="RP011",
                    severity="error",
                    message=(
                        "labeldrop with match-all regex drops every label (including __name__)"
                    ),
                    rule_name=rn,
                    field="regex",
                    evidence={"regex": r.regex},
                )
            )
        if r.action == "labelkeep" and r.regex in (".*", "(.*)"):
            findings.append(
                Finding(
                    rule_id="RP011",
                    severity="warning",
                    message="labelkeep with match-all regex keeps every label (rule is a no-op)",
                    rule_name=rn,
                    field="regex",
                    evidence={"regex": r.regex},
                )
            )

        # RP012 suspicious drop of __name__ via replace
        if r.action == "replace" and r.target_label == "__name__" and r.replacement == "":
            findings.append(
                Finding(
                    rule_id="RP012",
                    severity="warning",
                    message="rule clears __name__ via empty replacement; metric name is dropped",
                    rule_name=rn,
                    field="target_label",
                )
            )

        # RP013 separator misuse hint: multi-source with default separator and regex anchors
        if (
            len(r.source_labels) > 1
            and r.separator == ";"
            and r.action in {"keep", "drop", "replace"}
            and r.regex.startswith("^")
            and r.regex.endswith("$")
            and ";" not in r.regex
        ):
            findings.append(
                Finding(
                    rule_id="RP013",
                    severity="info",
                    message=(
                        "multi-source rule uses default ';' separator but regex is fully anchored "
                        "without ';'; verify joined value is intended"
                    ),
                    rule_name=rn,
                    field="regex",
                    evidence={"source_labels": list(r.source_labels), "separator": r.separator},
                )
            )

    # RP014 rule after unconditional drop
    for i, r in enumerate(rules):
        if r.action == "drop" and r.regex in (".*", "(.*)") and not r.source_labels:
            if i < len(rules) - 1:
                findings.append(
                    Finding(
                        rule_id="RP014",
                        severity="warning",
                        message="unconditional drop rule makes all subsequent rules unreachable",
                        rule_name=rules[i].name or f"rule[{i}]",
                        field="action",
                        evidence={"next_rule": rules[i + 1].name or f"rule[{i + 1}]"},
                    )
                )
        if r.action == "keep" and r.regex in ("$^", "(?!)"):
            if i < len(rules) - 1:
                findings.append(
                    Finding(
                        rule_id="RP014",
                        severity="warning",
                        message=(
                            "keep rule with never-matching regex drops everything; "
                            "subsequent rules unreachable"
                        ),
                        rule_name=rules[i].name or f"rule[{i}]",
                        field="regex",
                    )
                )

    # RP015 duplicate rule names
    seen: dict[str, int] = {}
    for idx, r in enumerate(rules):
        rn = r.name or f"rule[{idx}]"
        if rn in seen:
            findings.append(
                Finding(
                    rule_id="RP015",
                    severity="info",
                    message=f"duplicate rule name '{rn}' (also at index {seen[rn]})",
                    rule_name=rn,
                    field="name",
                    evidence={"first_index": seen[rn], "second_index": idx},
                )
            )
        else:
            seen[rn] = idx

    return findings
