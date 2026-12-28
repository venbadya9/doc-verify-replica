"""Evaluate the workflow on the labelled test set, and replay the routing at different thresholds."""
import json

from . import config
from .workflow import AUTO, decide, files_for, process_application


def load_labels() -> dict:
    return json.loads((config.DATA / "testset.json").read_text())


def run(threshold: float | None = None) -> dict:
    config.ensure_samples()
    threshold = config.DEFAULT_THRESHOLD if threshold is None else threshold
    labels = load_labels()
    rows, raw = [], []
    for app_id, lab in labels.items():
        res = process_application(app_id, files_for(app_id), threshold, log=False)
        raw.append((app_id, lab, res))
        rows.append({"application": app_id, "scenario": lab["scenario"], "expected": lab["expected"],
                     "decision": res.decision, "confidence": round(res.confidence, 2),
                     "correct": res.decision == lab["expected"]})
    return {"rows": rows, "summary": summarise(rows), "sweep": sweep(raw), "threshold": threshold}


def summarise(rows: list[dict]) -> dict:
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    auto = [r for r in rows if r["decision"] == AUTO]
    auto_ok = sum(r["expected"] == AUTO for r in auto)
    return {
        "applications": n,
        "routing_accuracy": correct / n if n else 0,
        "automation_rate": len(auto) / n if n else 0,
        "auto_approve_precision": (auto_ok / len(auto)) if auto else None,
        "wrong_auto_approvals": len(auto) - auto_ok,
    }


def sweep(raw) -> list[dict]:
    """Replay the routing policy at each threshold without re-reading documents."""
    out = []
    for t in [0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.90, 0.92, 0.95, 0.99]:
        rows = []
        for app_id, lab, res in raw:
            d, _, _ = decide(res.missing, res.checks, t)
            rows.append({"expected": lab["expected"], "decision": d, "correct": d == lab["expected"]})
        s = summarise(rows)
        out.append({"threshold": t, "routing_accuracy": round(s["routing_accuracy"], 3),
                    "automation_rate": round(s["automation_rate"], 3),
                    "wrong_auto_approvals": s["wrong_auto_approvals"]})
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps(r["summary"], indent=2))
    for row in r["rows"]:
        print(row)
    for row in r["sweep"]:
        print(row)
