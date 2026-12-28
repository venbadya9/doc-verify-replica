"""Rule checks. Deterministic code makes every pass/fail call; the model never decides alone.

Each check returns a status:
  pass       - the rule is met
  fail       - the rule is clearly not met
  uncertain  - a near match a person should look at (e.g. two spellings of a name)
  unreadable - a value the rule needs could not be read
and a confidence: the lowest confidence of the values it relied on.
"""
import difflib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .extract import Document

MEDIA_WORDS = ("media", "publishing", "advertising", "content production", "broadcasting")
SUFFIXES = re.compile(r"\b(l\.?l\.?c|fz-?llc|fze|fzco|co|company|ltd|limited)\b\.?", re.I)


@dataclass
class Check:
    rule_id: str
    title: str
    status: str
    detail: str
    confidence: float
    fields: list[str] = field(default_factory=list)


def _date(v):
    try:
        return date.fromisoformat(v.strip()[:10])
    except (AttributeError, ValueError):
        return None


def similarity(a: str, b: str) -> float:
    na = " ".join(re.sub(r"[^a-z0-9 ]", " ", SUFFIXES.sub(" ", a.lower())).split())
    nb = " ".join(re.sub(r"[^a-z0-9 ]", " ", SUFFIXES.sub(" ", b.lower())).split())
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _get(docs: dict[str, Document], dt: str, name: str):
    d = docs.get(dt)
    return d.fields.get(name) if d else None


def _need(*fs):
    """Return (values, confidence) or None if any value is missing."""
    if any(f is None or f.value is None for f in fs):
        return None
    return [f.value for f in fs], min(f.confidence for f in fs)


def _unreadable(rid, title, names):
    return Check(rid, title, "unreadable", "A value this rule needs could not be read: " + ", ".join(names), 0.0, names)


def run_checks(docs: dict[str, Document]) -> list[Check]:
    g = lambda dt, n: _get(docs, dt, n)
    out: list[Check] = []
    app_date_f = g("application_form", "application_date")
    app_date = _date(app_date_f.value) if app_date_f and app_date_f.value else None

    # R2 licence valid on application date
    r = _need(g("trade_licence", "expiry_date"), app_date_f)
    if not r or not app_date or not _date(r[0][0]):
        out.append(_unreadable("R2", "Trade licence validity", ["trade_licence.expiry_date", "application_form.application_date"]))
    else:
        exp = _date(r[0][0])
        ok = exp > app_date
        out.append(Check("R2", "Trade licence validity", "pass" if ok else "fail",
                         f"Licence expires {exp}; application dated {app_date}.", r[1],
                         ["trade_licence.expiry_date", "application_form.application_date"]))

    # R3 media activity licensed
    r = _need(g("trade_licence", "activities"))
    if not r:
        out.append(_unreadable("R3", "Licensed activity", ["trade_licence.activities"]))
    else:
        acts = r[0][0].lower()
        ok = any(w in acts for w in MEDIA_WORDS)
        out.append(Check("R3", "Licensed activity", "pass" if ok else "fail",
                         f"Licensed activities: {r[0][0]}.", r[1], ["trade_licence.activities"]))

    # R4 company name consistent everywhere
    base = g("application_form", "company_name")
    others = [("trade_licence", "company_name"), ("office_lease", "tenant_name"),
              ("manager_appointment", "company_name"), ("content_declaration", "company_name")]
    if not base or base.value is None:
        out.append(_unreadable("R4", "Company name consistency", ["application_form.company_name"]))
    else:
        worst, worst_status, notes, confs = 1.0, "pass", [], [base.confidence]
        for dt, n in others:
            f = g(dt, n)
            if f is None or f.value is None:
                worst_status = "unreadable"
                notes.append(f"{dt}.{n} unreadable")
                continue
            s = similarity(base.value, f.value)
            confs.append(f.confidence)
            worst = min(worst, s)
            if s < 0.92:
                notes.append(f"'{f.value}' on the {dt.replace('_', ' ')} (match {s:.0%})")
        if worst_status != "unreadable":
            worst_status = "pass" if worst >= 0.92 else ("uncertain" if worst >= 0.75 else "fail")
        detail = (f"'{base.value}' matches on all documents." if worst_status == "pass"
                  else f"Form says '{base.value}'; " + "; ".join(notes) + ".")
        out.append(Check("R4", "Company name consistency", worst_status, detail,
                         0.0 if worst_status == "unreadable" else min(confs), ["company names"]))

    # R5 licence number matches
    r = _need(g("application_form", "licence_number"), g("trade_licence", "licence_number"))
    if not r:
        out.append(_unreadable("R5", "Licence number", ["application_form.licence_number", "trade_licence.licence_number"]))
    else:
        a, b = (re.sub(r"\s", "", x).upper() for x in r[0])
        out.append(Check("R5", "Licence number", "pass" if a == b else "fail",
                         f"Form: {r[0][0]}; licence: {r[0][1]}.", r[1], ["licence numbers"]))

    # R6 lease valid 180 days after application
    r = _need(g("office_lease", "lease_end_date"), app_date_f)
    if not r or not app_date or not _date(r[0][0]):
        out.append(_unreadable("R6", "Office lease period", ["office_lease.lease_end_date"]))
    else:
        end = _date(r[0][0])
        ok = end >= app_date + timedelta(days=180)
        out.append(Check("R6", "Office lease period", "pass" if ok else "fail",
                         f"Lease ends {end}: {(end - app_date).days} days after the application.", r[1],
                         ["office_lease.lease_end_date"]))

    # R7 office emirate matches
    r = _need(g("office_lease", "emirate"), g("application_form", "emirate"))
    if not r:
        out.append(_unreadable("R7", "Office location", ["office_lease.emirate", "application_form.emirate"]))
    else:
        ok = r[0][0].strip().lower() == r[0][1].strip().lower()
        out.append(Check("R7", "Office location", "pass" if ok else "fail",
                         f"Lease in {r[0][0]}; application for {r[0][1]}.", r[1], ["emirates"]))

    # R8 manager matches appointment letter
    r = _need(g("application_form", "manager_name"), g("manager_appointment", "manager_name"))
    if not r:
        out.append(_unreadable("R8", "Appointed manager", ["manager names"]))
    else:
        s = similarity(*r[0])
        st = "pass" if s >= 0.92 else ("uncertain" if s >= 0.75 else "fail")
        out.append(Check("R8", "Appointed manager", st,
                         f"Form: {r[0][0]}; appointment letter: {r[0][1]} (match {s:.0%}).", r[1], ["manager names"]))

    # R9 declaration signed within 30 days before application
    r = _need(g("content_declaration", "signed"), g("content_declaration", "signature_date"), app_date_f)
    if not r or not app_date or not _date(r[0][1]):
        out.append(_unreadable("R9", "Content policy declaration", ["content_declaration.signed", "content_declaration.signature_date"]))
    else:
        signed = r[0][0].strip().lower() in ("yes", "signed", "true")
        sd = _date(r[0][1])
        in_window = app_date - timedelta(days=30) <= sd <= app_date
        ok = signed and in_window
        why = [] if ok else (["not signed"] if not signed else []) + ([] if in_window else [f"signed {sd}, outside the 30 days before {app_date}"])
        out.append(Check("R9", "Content policy declaration", "pass" if ok else "fail",
                         "Signed on " + str(sd) + "." if ok else "Declaration " + " and ".join(why) + ".", r[1],
                         ["content_declaration.signed", "content_declaration.signature_date"]))
    return out
