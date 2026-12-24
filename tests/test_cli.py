import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "relabelproof", *args],
        cwd=str(cwd or ROOT),
        text=True,
        capture_output=True,
        check=False,
    )


def test_version():
    r = run("--version")
    assert r.returncode == 0
    assert "Baysöz Labs" in r.stdout
    assert "baysozlabs@proton.me" in r.stdout
    assert "relabelproof" in r.stdout


def test_help():
    r = run("--help")
    assert r.returncode == 0
    assert "Baysöz Labs" in r.stdout
    assert "baysozlabs@proton.me" in r.stdout


def test_check_good_file():
    r = run("check", str(FIX / "good.yml"), "--format", "json")
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["summary"]["ok"] is True
    assert data["vendor"] == "Baysöz Labs"


def test_check_bad_file_fails():
    r = run("check", str(FIX / "bad.yml"), "--format", "json")
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert data["summary"]["errors"] >= 1
    ids = [f["rule_id"] for f in data["findings"]]
    assert "RP011" in ids
    assert "RP005" in ids


def test_check_sarif_output():
    r = run("check", str(FIX / "bad.yml"), "--format", "sarif")
    # fail-on error default -> exit 1 but SARIF still emitted
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert data["version"] == "2.1.0"
    run0 = data["runs"][0]
    assert run0["tool"]["driver"]["name"] == "relabelproof"
    assert run0["tool"]["driver"]["organization"] == "Baysöz Labs"
    assert len(run0["results"]) >= 1


def test_check_fail_on_never():
    r = run("check", str(FIX / "bad.yml"), "--fail-on", "never")
    assert r.returncode == 0


def test_simulate_cli():
    labels = json.dumps({"__name__": "up", "job": "api", "instance": "localhost:9090"})
    r = run("simulate", str(FIX / "good.yml"), "--labels", labels, "--format", "json")
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["simulation"]["dropped"] is False
    assert data["vendor"] == "Baysöz Labs"


def test_rules_command():
    r = run("rules", "--format", "json")
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["vendor"] == "Baysöz Labs"
    ids = [x["id"] for x in data["rules"]]
    assert "RP001" in ids
    assert "RP014" in ids
