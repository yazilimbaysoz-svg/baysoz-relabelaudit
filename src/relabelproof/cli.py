from __future__ import annotations

import argparse
import json
import sys

from . import __email__, __version__
from .engine import (
    RelabelProofError,
    analyze_file,
    report_to_sarif,
    report_to_text,
    simulate_file,
)


VENDOR_BANNER = f"relabelproof {__version__} — Baysöz Labs <{__email__}>"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="relabelproof",
        description=(
            "Offline Prometheus relabel config conformance, footgun, and simulation oracle "
            "with deterministic SARIF 2.1.0 CI gates by Baysöz Labs (baysozlabs@proton.me)."
        ),
        epilog="Baysöz Labs <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg/baysoz-relabelproof",
    )
    p.add_argument("--version", action="version", version=VENDOR_BANNER)

    sub = p.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Lint a relabel config file for conformance and footguns.")
    check.add_argument(
        "file",
        help="Path to YAML file containing relabel_configs/relabelings/rules.",
    )
    check.add_argument(
        "--format",
        choices=["text", "json", "sarif"],
        default="text",
        help="Output format (default: text).",
    )
    check.add_argument("--output", "-o", help="Write output to file instead of stdout.")
    check.add_argument(
        "--fail-on",
        choices=["error", "warning", "never"],
        default="error",
        help="Exit non-zero on this severity or higher (default: error).",
    )

    sim = sub.add_parser("simulate", help="Simulate relabel rules against a label set.")
    sim.add_argument("file", help="Path to YAML relabel config file.")
    sim.add_argument(
        "--labels",
        required=True,
        help='Label set as JSON object, e.g. \'{"__name__":"up","job":"api","instance":"h:9090"}\'',
    )
    sim.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text).",
    )
    sim.add_argument("--output", "-o", help="Write output to file instead of stdout.")

    rules = sub.add_parser("rules", help="List built-in rule IDs and descriptions.")
    rules.add_argument("--format", choices=["text", "json"], default="text")

    return p


def _emit(text: str, output: str | None) -> None:
    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(text)
            if not text.endswith("\n"):
                f.write("\n")
    else:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")


def _rule_catalog() -> list[dict[str, str]]:
    return [
        {"id": "RP001", "severity": "error", "description": "Unknown relabel action."},
        {"id": "RP002", "severity": "error", "description": "Invalid regular expression."},
        {"id": "RP003", "severity": "error", "description": "Action requires target_label."},
        {"id": "RP004", "severity": "error", "description": "Invalid target_label name."},
        {"id": "RP005", "severity": "error", "description": "hashmod requires modulus > 0."},
        {
            "id": "RP006",
            "severity": "warning",
            "description": "labelmap missing capture group reference.",
        },
        {
            "id": "RP007",
            "severity": "warning/error",
            "description": "Match action missing source_labels.",
        },
        {
            "id": "RP008",
            "severity": "error",
            "description": "keepequal/dropequal require target_label and source_labels.",
        },
        {
            "id": "RP009",
            "severity": "error",
            "description": "Replacement references non-existent capture group.",
        },
        {
            "id": "RP010",
            "severity": "warning",
            "description": "Rule unconditionally sets a static target label.",
        },
        {
            "id": "RP011",
            "severity": "error/warning",
            "description": "labeldrop/labelkeep uses match-all regex.",
        },
        {
            "id": "RP012",
            "severity": "warning",
            "description": "Rule clears __name__ via empty replacement.",
        },
        {
            "id": "RP013",
            "severity": "info",
            "description": "Multi-source anchored regex may miss separator semantics.",
        },
        {
            "id": "RP014",
            "severity": "warning",
            "description": "Unconditional drop/never-keep makes later rules unreachable.",
        },
        {"id": "RP015", "severity": "info", "description": "Duplicate rule name."},
    ]


def cmd_check(args: argparse.Namespace) -> int:
    try:
        report = analyze_file(args.file)
    except RelabelProofError as e:
        print(f"relabelproof: error: {e}", file=sys.stderr)
        return 2

    if args.format == "json":
        out = json.dumps(report, indent=2, ensure_ascii=False)
    elif args.format == "sarif":
        out = json.dumps(report_to_sarif(report), indent=2, ensure_ascii=False)
    else:
        out = report_to_text(report)
    _emit(out, args.output)

    s = report["summary"]
    if args.fail_on == "never":
        return 0
    if args.fail_on == "warning" and (s["errors"] > 0 or s["warnings"] > 0):
        return 1
    if args.fail_on == "error" and s["errors"] > 0:
        return 1
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    try:
        labels = json.loads(args.labels)
    except json.JSONDecodeError as e:
        print(f"relabelproof: error: --labels must be valid JSON: {e}", file=sys.stderr)
        return 2
    if not isinstance(labels, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in labels.items()
    ):
        print(
            "relabelproof: error: --labels must be a JSON object of string keys/values",
            file=sys.stderr,
        )
        return 2
    try:
        report = simulate_file(args.file, labels)
    except RelabelProofError as e:
        print(f"relabelproof: error: {e}", file=sys.stderr)
        return 2
    if args.format == "json":
        out = json.dumps(report, indent=2, ensure_ascii=False)
    else:
        out = report_to_text(report)
    _emit(out, args.output)
    return 0


def cmd_rules(args: argparse.Namespace) -> int:
    catalog = _rule_catalog()
    if args.format == "json":
        payload = {"tool": "relabelproof", "vendor": "Baysöz Labs", "rules": catalog}
        _emit(json.dumps(payload, indent=2, ensure_ascii=False), None)
    else:
        lines = [VENDOR_BANNER, "Built-in rules:"]
        for r in catalog:
            lines.append(f"- {r['id']} [{r['severity']}] {r['description']}")
        _emit("\n".join(lines), None)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "simulate":
        return cmd_simulate(args)
    if args.command == "rules":
        return cmd_rules(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
