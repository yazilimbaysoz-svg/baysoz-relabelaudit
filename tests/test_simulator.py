from relabelaudit.engine import load_rules_from_yaml_text
from relabelaudit.simulator import simulate


def test_simulate_drop():
    rules = load_rules_from_yaml_text(
        """
- action: drop
  source_labels: [job]
  regex: "bad.*"
  name: drop-bad
"""
    )
    r = simulate(rules, {"__name__": "up", "job": "badjob", "instance": "h:1"})
    assert r.dropped is True
    assert r.dropped_by == "drop-bad"


def test_simulate_keep():
    rules = load_rules_from_yaml_text(
        """
- action: keep
  source_labels: [job]
  regex: "api"
  name: keep-api
"""
    )
    r = simulate(rules, {"job": "api"})
    assert r.dropped is False
    assert r.final_labels["job"] == "api"

    r2 = simulate(rules, {"job": "other"})
    assert r2.dropped is True


def test_simulate_replace_and_labeldrop():
    rules = load_rules_from_yaml_text(
        """
- action: replace
  source_labels: [__meta_kubernetes_pod_name]
  target_label: pod
  regex: "(.*)"
  replacement: "$1"
  name: pod
- action: labeldrop
  regex: "__meta_.*"
  name: drop-meta
"""
    )
    labels = {"__name__": "up", "__meta_kubernetes_pod_name": "mypod-1", "job": "k8s"}
    r = simulate(rules, labels)
    assert r.dropped is False
    assert r.final_labels["pod"] == "mypod-1"
    assert "__meta_kubernetes_pod_name" not in r.final_labels
    assert r.final_labels["job"] == "k8s"


def test_simulate_hashmod():
    rules = load_rules_from_yaml_text(
        """
- action: hashmod
  source_labels: [__address__]
  modulus: 10
  target_label: shard
  name: shard
"""
    )
    r = simulate(rules, {"__address__": "1.2.3.4:9090"})
    assert r.dropped is False
    assert r.final_labels["shard"] in {str(i) for i in range(10)}


def test_simulate_labelmap():
    rules = load_rules_from_yaml_text(
        """
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(.+)"
  replacement: "$1"
  name: map-labels
"""
    )
    r = simulate(rules, {"__meta_kubernetes_pod_label_app": "web", "job": "k8s"})
    assert r.final_labels["app"] == "web"


def test_simulate_keepequal_dropequal():
    rules = load_rules_from_yaml_text(
        """
- action: keepequal
  source_labels: [tmp]
  target_label: job
  name: keep-eq
"""
    )
    r = simulate(rules, {"job": "api", "tmp": "api"})
    assert r.dropped is False
    r2 = simulate(rules, {"job": "api", "tmp": "other"})
    assert r2.dropped is True

    rules2 = load_rules_from_yaml_text(
        """
- action: dropequal
  source_labels: [tmp]
  target_label: job
  name: drop-eq
"""
    )
    r3 = simulate(rules2, {"job": "api", "tmp": "api"})
    assert r3.dropped is True


def test_simulate_lowercase_uppercase():
    rules = load_rules_from_yaml_text(
        """
- action: lowercase
  source_labels: [job]
  target_label: job
  name: lower
"""
    )
    r = simulate(rules, {"job": "API"})
    assert r.final_labels["job"] == "api"
