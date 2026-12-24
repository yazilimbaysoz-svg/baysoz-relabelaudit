from __future__ import annotations

import hashlib
import re

from .model import RelabelRule, SimulationResult, SimulationStep


def _source_value(labels: dict[str, str], rule: RelabelRule) -> str:
    if not rule.source_labels:
        return ""
    return rule.separator.join(labels.get(s, "") for s in rule.source_labels)


def _expand_replacement(match: re.Match[str], replacement: str) -> str:
    """Expand Prometheus-style $1/${1} replacements using a Python regex match."""
    def subber(m: re.Match[str]) -> str:
        if m.group(0) == "$$":
            return "$"
        name = m.group("name") or m.group("num")
        if name is None:
            return m.group(0)
        if name.isdigit():
            idx = int(name)
            try:
                val = match.group(idx)
            except IndexError:
                return ""
            return val if val is not None else ""
        try:
            val = match.group(name)
        except (IndexError, KeyError):
            return ""
        return val if val is not None else ""
    return re.sub(r"\$\$|\$(?P<num>[0-9]+)|\$\{(?P<name>[^}]+)\}", subber, replacement)


def simulate(rules: list[RelabelRule], labels: dict[str, str]) -> SimulationResult:
    current = dict(labels)
    steps: list[SimulationStep] = []
    for r in rules:
        before = dict(current)
        action = r.action
        kept = True
        matched = False
        note = ""

        try:
            pattern = re.compile(r.regex)
        except re.error:
            pattern = re.compile("(?:)")

        if action == "replace":
            val = _source_value(current, r)
            m = pattern.fullmatch(val)
            matched = m is not None
            if matched:
                new_val = _expand_replacement(m, r.replacement)
                if new_val == "":
                    if r.target_label and r.target_label in current:
                        del current[r.target_label]
                        note = f"removed {r.target_label}"
                else:
                    if r.target_label:
                        current[r.target_label] = new_val
                        note = f"set {r.target_label}={new_val}"
            else:
                note = "no match"

        elif action == "keep":
            val = _source_value(current, r)
            matched = pattern.fullmatch(val) is not None
            if not matched:
                kept = False
                note = "dropped by keep"
                steps.append(
                    SimulationStep(r.name, action, matched, kept, before, dict(current), note)
                )
                return SimulationResult(labels, True, r.name, None, steps)
            note = "kept"

        elif action == "drop":
            val = _source_value(current, r)
            matched = pattern.fullmatch(val) is not None
            if matched:
                kept = False
                note = "dropped by drop"
                steps.append(
                    SimulationStep(r.name, action, matched, kept, before, dict(current), note)
                )
                return SimulationResult(labels, True, r.name, None, steps)
            note = "not matched"

        elif action == "hashmod":
            val = _source_value(current, r)
            try:
                mod = int(r.modulus)
            except (TypeError, ValueError):
                mod = 0
            if mod <= 0:
                matched = False
                note = "invalid modulus"
            else:
                            # Prometheus uses MD5 sum of the source value
                digest = hashlib.md5(val.encode("utf-8"), usedforsecurity=False).hexdigest()
                bucket = int(digest, 16) % mod
                matched = True
                if r.target_label:
                    current[r.target_label] = str(bucket)
                note = f"hashmod={bucket}"

        elif action == "labelmap":
            for k in list(current.keys()):
                m = pattern.fullmatch(k)
                if m:
                    matched = True
                    new_name = _expand_replacement(m, r.replacement)
                    if new_name and _is_valid_label_name(new_name):
                        current[new_name] = current[k]
                        note = f"mapped {k}->{new_name}"
            if not matched:
                note = "no label names matched"

        elif action == "labeldrop":
            for k in list(current.keys()):
                if pattern.fullmatch(k):
                    matched = True
                    del current[k]
                    note = (note + f" dropped {k};").strip()
            if not matched:
                note = "no label names matched"

        elif action == "labelkeep":
            for k in list(current.keys()):
                if not pattern.fullmatch(k):
                    matched = True
                    del current[k]
                    note = (note + f" dropped {k};").strip()
            if not matched:
                note = "all labels kept"

        elif action == "lowercase":
            val = _source_value(current, r)
            m = pattern.fullmatch(val)
            matched = m is not None
            if matched and r.target_label:
                current[r.target_label] = _expand_replacement(m, r.replacement).lower()
                note = f"lowercased {r.target_label}"

        elif action == "uppercase":
            val = _source_value(current, r)
            m = pattern.fullmatch(val)
            matched = m is not None
            if matched and r.target_label:
                current[r.target_label] = _expand_replacement(m, r.replacement).upper()
                note = f"uppercased {r.target_label}"

        elif action == "keepequal":
            src = _source_value(current, r)
            tgt = current.get(r.target_label or "", "")
            matched = src == tgt
            if not matched:
                kept = False
                note = "dropped by keepequal"
                steps.append(
                    SimulationStep(r.name, action, matched, kept, before, dict(current), note)
                )
                return SimulationResult(labels, True, r.name, None, steps)
            note = "kept (equal)"

        elif action == "dropequal":
            src = _source_value(current, r)
            tgt = current.get(r.target_label or "", "")
            matched = src == tgt
            if matched:
                kept = False
                note = "dropped by dropequal"
                steps.append(
                    SimulationStep(r.name, action, matched, kept, before, dict(current), note)
                )
                return SimulationResult(labels, True, r.name, None, steps)
            note = "not equal"

        else:
            note = f"unknown action {action}"

        steps.append(SimulationStep(r.name, action, matched, kept, before, dict(current), note))

    return SimulationResult(labels, False, None, dict(current), steps)


def _is_valid_label_name(name: str) -> bool:
    return bool(re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name))
