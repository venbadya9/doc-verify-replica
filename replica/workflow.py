"""The agentic workflow: read -> classify -> check completeness -> extract -> retrieve rules -> verify
-> score -> route -> act (draft a message to the applicant or refer to a person) -> log.

Each step is recorded in a trace so a reviewer (or an interviewer) can see exactly what happened.
"""
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import audit, config, rules
from .checks import Check, run_checks
from .extract import Document, process_file
from .schema import DOC_TYPES

AUTO = "Auto-approve"
HUMAN = "Human review"
MISSING = "Request missing documents"
CORRECTION = "Request correction"


@dataclass
class Result:
    app_id: str
    mode: str
    threshold: float
    documents: list[Document]
    missing: list[str]
    checks: list[Check]
    confidence: float
    decision: str
    reasons: list[str]
    message: str = ""
    trace: list[dict] = field(default_factory=list)
    audit_id: int | None = None


def decide(missing: list[str], checks: list[Check], threshold: float) -> tuple[str, float, list[str]]:
    """Routing policy (rule R10). Pure function, so the evaluation can replay it at any threshold."""
    if missing:
        return MISSING, 0.0, [f"Missing: {DOC_TYPES[m]['title']}" for m in missing]
    conf = min((c.confidence for c in checks), default=0.0)
    if any(c.status == "uncertain" for c in checks):
        conf = min(conf, 0.80)
    unreadable = [c for c in checks if c.status == "unreadable"]
    uncertain = [c for c in checks if c.status == "uncertain"]
    fails = [c for c in checks if c.status == "fail"]
    if unreadable:
        return HUMAN, conf, [f"{c.rule_id}: could not read a value it needs" for c in unreadable]
    if fails and all(c.confidence >= threshold for c in fails):
        return CORRECTION, conf, [f"{c.rule_id} {c.title}: {c.detail}" for c in fails]
    if fails:
        return HUMAN, conf, [f"{c.rule_id} failed on a low-confidence reading ({c.confidence:.2f})" for c in fails]
    if uncertain:
        return HUMAN, conf, [f"{c.rule_id} {c.title}: near match, needs a person ({c.detail})" for c in uncertain]
    if conf >= threshold:
        return AUTO, conf, ["All rules pass and every value used was read with confidence at or above the threshold."]
    low = [c for c in checks if c.confidence < threshold]
    return HUMAN, conf, [f"{c.rule_id}: confidence {c.confidence:.2f} is below the {threshold:.2f} threshold" for c in low]


def _draft_message(decision: str, app_company: str, reasons: list[str], cited: list) -> str:
    if decision not in (MISSING, CORRECTION):
        return ""
    if config.mode() == "azure":
        from . import llm
        context = "\n".join(f"[{r.rule_id}] {r.title}: {r.text}" for r in cited)
        return llm.chat_text(
            "You write short, polite messages from a government licensing service to an applicant. "
            "Use only the facts and rules given. Plain English, under 120 words, no promises about timelines.",
            f"Company: {app_company}\nOutcome: {decision}\nIssues:\n- " + "\n- ".join(reasons) + f"\n\nRules:\n{context}")
    lines = "\n".join(f"- {r}" for r in reasons)
    ask = ("please upload the missing document(s) below" if decision == MISSING
           else "please correct the following and resubmit")
    refs = ", ".join(r.rule_id for r in cited)
    return (f"Dear {app_company or 'applicant'},\n\nThank you for your Media Activity Permit application. "
            f"Before we can continue, {ask}:\n{lines}\n\n(Service rules {refs}.)\n\nDemo Media Authority (fictional)")


def process_application(app_id: str, files: list[Path], threshold: float | None = None, log: bool = True) -> Result:
    threshold = config.DEFAULT_THRESHOLD if threshold is None else threshold
    trace = []

    def step(name, detail, t0):
        trace.append({"step": name, "detail": detail, "ms": int((time.perf_counter() - t0) * 1000)})

    t0 = time.perf_counter()
    docs = [process_file(Path(f)) for f in files]
    step("Read and classify", "; ".join(f"{d.file} -> {d.doc_type} ({d.type_confidence:.2f})" for d in docs), t0)

    t0 = time.perf_counter()
    by_type = {d.doc_type: d for d in docs if d.doc_type in DOC_TYPES}
    missing = [dt for dt in DOC_TYPES if dt not in by_type]
    step("Check completeness (R1)", "all five documents present" if not missing
         else "missing: " + ", ".join(DOC_TYPES[m]["title"] for m in missing), t0)

    t0 = time.perf_counter()
    nfields = sum(len(d.fields) for d in docs)
    low = [f"{d.doc_type}.{f.name}={f.confidence:.2f}" for d in docs for f in d.fields.values() if f.confidence < threshold]
    step("Extract fields", f"{nfields} fields read" + (f"; low confidence: {', '.join(low)}" if low else ""), t0)

    checks: list[Check] = []
    if not missing:
        t0 = time.perf_counter()
        checks = run_checks(by_type)
        step("Verify against service rules", ", ".join(f"{c.rule_id}:{c.status}" for c in checks), t0)

    t0 = time.perf_counter()
    decision, conf, reasons = decide(missing, checks, threshold)
    step("Score and route (R10)", f"{decision} (confidence {conf:.2f}, threshold {threshold:.2f})", t0)

    t0 = time.perf_counter()
    company = by_type.get("application_form").fields.get("company_name").value if "application_form" in by_type and by_type["application_form"].fields.get("company_name") else ""
    cited_ids = ["R1"] if missing else [c.rule_id for c in checks if c.status != "pass"] or ["R10"]
    cited = [rules.rule(i) for i in dict.fromkeys(cited_ids)]
    # RAG: also pull rules related to the reasons, so the message quotes the right rule text
    for rsn in reasons[:2]:
        for r, s in rules.retrieve(rsn, 1):
            if s > 0 and r not in cited:
                cited.append(r)
    message = _draft_message(decision, company or "", reasons, cited)
    step("Act", {AUTO: "permit can be issued; no human step",
                 HUMAN: "referred to the review queue with the reasons",
                 MISSING: "drafted a request to the applicant",
                 CORRECTION: "drafted a correction request to the applicant"}[decision], t0)

    res = Result(app_id, config.mode(), threshold, docs, missing, checks, conf, decision, reasons, message, trace)
    if log:
        res.audit_id = audit.log_decision(res)
        trace.append({"step": "Log", "detail": f"audit record #{res.audit_id}", "ms": 0})
    return res


def list_sample_apps() -> list[str]:
    return sorted(p.name for p in config.APPS.iterdir() if p.is_dir()) if config.APPS.exists() else []


def files_for(app_id: str) -> list[Path]:
    return sorted((config.APPS / app_id).glob("*.pdf"))
