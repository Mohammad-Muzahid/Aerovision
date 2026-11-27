"""Monitoring and Kubernetes files: they parse, and every metric they query is one the API exports.

Full validation (kustomize build + kubeconform, promtool) runs in CI (.github/workflows/ci.yml, job
infrastructure); this test catches the common mistake of renaming a metric in code but not in a rule.
"""

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MON = ROOT / "infrastructure" / "monitoring"
K8S = ROOT / "infrastructure" / "kubernetes"
EXPORTED_IN = [ROOT / "backend" / "core" / "metrics.py", ROOT / "backend" / "core" / "middleware.py"]


def _queried() -> set[str]:
    text = (MON / "prometheus" / "rules.yml").read_text() + (
        MON / "grafana" / "dashboards" / "aerovision.json"
    ).read_text()
    return {re.sub(r"_(bucket|count|sum)$", "", m) for m in re.findall(r"\baerovision_[a-z_]+\b", text)}


def test_every_queried_metric_is_exported() -> None:
    source = "".join(p.read_text() for p in EXPORTED_IN)
    missing = sorted(m for m in _queried() if f'"{m}"' not in source)
    assert not missing, f"queried but not exported: {missing}"


def test_monitoring_files_parse() -> None:
    rules = yaml.safe_load((MON / "prometheus" / "rules.yml").read_text())
    assert all("expr" in r and "alert" in r for g in rules["groups"] for r in g["rules"])
    config = yaml.safe_load((MON / "prometheus" / "prometheus.yml").read_text())
    assert config["rule_files"] == ["rules.yml"]
    dash = json.loads((MON / "grafana" / "dashboards" / "aerovision.json").read_text())
    assert all(p["datasource"]["uid"] == "prometheus" for p in dash["panels"])


def test_kubernetes_manifests_parse_and_run_unprivileged() -> None:
    files = sorted(K8S.rglob("*.yaml"))
    assert files
    for f in files:
        for doc in yaml.safe_load_all(f.read_text()):
            if doc and doc.get("kind") in {"Deployment", "StatefulSet"}:
                pod = doc["spec"]["template"]["spec"]
                assert pod["securityContext"]["runAsNonRoot"] is True, f
                for c in pod["containers"]:
                    assert c["securityContext"]["allowPrivilegeEscalation"] is False, f
