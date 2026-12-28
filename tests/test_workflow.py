"""Smoke tests. Run: python -m pytest -q  (or python tests/test_workflow.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replica import config, evaluate, extract, llm, rules  # noqa: E402
from replica.workflow import files_for, process_application  # noqa: E402


def test_demo_mode_routes_every_sample_correctly():
    r = evaluate.run(0.92)
    assert r["summary"]["routing_accuracy"] == 1.0
    assert r["summary"]["wrong_auto_approvals"] == 0


def test_low_threshold_lets_misreads_through():
    sweep = {row["threshold"]: row for row in evaluate.run(0.92)["sweep"]}
    assert sweep[0.7]["wrong_auto_approvals"] == 2


def test_azure_code_path_with_stand_in_services(monkeypatch=None):
    """Exercise the Azure branches with stand-in responses (no network)."""
    orig_mode = config.mode
    config.mode = lambda: "azure"
    extract.config.mode = config.mode
    orig_read = extract._read_azure
    extract._read_azure = extract._read_local

    def fake_json(system, user, temperature=0.0):
        if "classify" in system:
            head = user.lower()[:300]
            for k, spec in extract.DOC_TYPES.items():
                if any(w in head for w in spec["keywords"]):
                    return {"doc_type": k, "confidence": 0.97}
            return {"doc_type": "other", "confidence": 0.3}
        out = {}
        for line in user.splitlines():
            if ":" in line:
                label, val = line.split(":", 1)
                out[label.strip().lower()] = (val.strip(), line)
        res = {}
        for spec in extract.DOC_TYPES.values():
            for name, label in spec["fields"].items():
                if label.lower() in out:
                    res[name] = {"value": out[label.lower()][0], "evidence": out[label.lower()][1]}
        return res

    llm.chat_json = fake_json
    llm.chat_text = lambda s, u, temperature=0.2: "Stand-in message citing [R1]."
    try:
        res = process_application("APP-006", files_for("APP-006"), 0.92, log=False)
        assert res.decision == "Request missing documents" and "R1" in res.message
        res = process_application("APP-001", files_for("APP-001"), 0.92, log=False)
        assert res.decision == "Auto-approve", res.reasons
        text, hits = rules.answer("How long must the lease run?")
        assert hits and hits[0].rule_id == "R6"
    finally:
        config.mode = orig_mode
        extract.config.mode = orig_mode
        extract._read_azure = orig_read


if __name__ == "__main__":
    test_demo_mode_routes_every_sample_correctly()
    test_low_threshold_lets_misreads_through()
    test_azure_code_path_with_stand_in_services()
    print("all tests passed")
