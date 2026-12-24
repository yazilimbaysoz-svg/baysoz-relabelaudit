from relabelaudit.engine import analyze_rules
from relabelaudit.model import RelabelRule


def _ids(findings):
    return [f.rule_id for f in findings]


def test_valid_replace_rule_no_findings():
    rules = [
        RelabelRule(
            action="replace",
            source_labels=("__meta_kubernetes_pod_name",),
            target_label="pod",
            regex="(.*)",
            replacement="$1",
            name="pod-name",
        )
    ]
    assert analyze_rules(rules) == []


def test_rp001_unknown_action():
    f = analyze_rules([RelabelRule(action="rewritelabel", name="bad")])
    assert "RP001" in _ids(f)


def test_rp002_invalid_regex():
    f = analyze_rules([RelabelRule(action="keep", source_labels=("job",), regex="(", name="badre")])
    assert "RP002" in _ids(f)


def test_rp003_missing_target_label():
    f = analyze_rules([RelabelRule(action="replace", source_labels=("job",), name="no-target")])
    assert "RP003" in _ids(f)


def test_rp004_invalid_target_label():
    f = analyze_rules(
        [
            RelabelRule(
                action="replace",
                source_labels=("job",),
                target_label="9bad-name",
                name="bad",
            )
        ]
    )
    assert "RP004" in _ids(f)


def test_rp005_hashmod_bad_modulus():
    f = analyze_rules(
        [
            RelabelRule(
                action="hashmod",
                source_labels=("__address__",),
                target_label="shard",
                modulus=0,
                name="hm",
            )
        ]
    )
    assert "RP005" in _ids(f)


def test_rp006_labelmap_no_capture():
    f = analyze_rules(
        [RelabelRule(action="labelmap", regex="__meta_(.*)", replacement="static", name="lm")]
    )
    assert "RP006" in _ids(f)


def test_rp007_keep_without_source_labels():
    f = analyze_rules([RelabelRule(action="keep", regex=".*", name="keep-empty")])
    assert "RP007" in _ids(f)


def test_rp008_keepequal_missing_target():
    f = analyze_rules([RelabelRule(action="keepequal", source_labels=("a",), name="ke")])
    assert "RP008" in _ids(f)


def test_rp009_replacement_ref_out_of_range():
    f = analyze_rules(
        [
            RelabelRule(
                action="replace",
                source_labels=("job",),
                target_label="job2",
                regex="(.*)",
                replacement="$2",
                name="bad-ref",
            )
        ]
    )
    assert "RP009" in _ids(f)


def test_rp011_labeldrop_match_all():
    f = analyze_rules([RelabelRule(action="labeldrop", regex=".*", name="nuke")])
    assert "RP011" in _ids(f)
    assert any(x.severity == "error" for x in f if x.rule_id == "RP011")


def test_rp011_labelkeep_match_all_warning():
    f = analyze_rules([RelabelRule(action="labelkeep", regex=".*", name="noop")])
    assert "RP011" in _ids(f)
    assert any(x.severity == "warning" for x in f if x.rule_id == "RP011")


def test_rp012_clears_name():
    f = analyze_rules(
        [
            RelabelRule(
                action="replace",
                source_labels=("__name__",),
                target_label="__name__",
                regex=".*",
                replacement="",
                name="clear-name",
            )
        ]
    )
    assert "RP012" in _ids(f)


def test_rp014_unconditional_drop_makes_unreachable():
    rules = [
        RelabelRule(action="drop", regex=".*", name="drop-all"),
        RelabelRule(
            action="replace",
            source_labels=("job",),
            target_label="job",
            regex="(.*)",
            replacement="$1",
            name="never",
        ),
    ]
    f = analyze_rules(rules)
    assert "RP014" in _ids(f)


def test_rp015_duplicate_name():
    rules = [
        RelabelRule(
            action="replace",
            source_labels=("job",),
            target_label="job",
            regex="(.*)",
            replacement="$1",
            name="same",
        ),
        RelabelRule(
            action="replace",
            source_labels=("job",),
            target_label="job",
            regex="(.*)",
            replacement="$1",
            name="same",
        ),
    ]
    f = analyze_rules(rules)
    assert "RP015" in _ids(f)


def test_rp013_multisource_anchored_hint():
    f = analyze_rules(
        [
            RelabelRule(
                action="keep",
                source_labels=("job", "instance"),
                regex="^api$",
                name="multi",
            )
        ]
    )
    assert "RP013" in _ids(f)
