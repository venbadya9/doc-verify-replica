"""Streamlit app: AI document verification with human-in-the-loop (replica / portfolio demo).

Run:  streamlit run app.py
"""
import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from replica import audit, config, evaluate, rules
from replica.workflow import AUTO, CORRECTION, HUMAN, MISSING, files_for, list_sample_apps, process_application

st.set_page_config(page_title="AI Document Verification - replica", layout="wide")
config.ensure_samples()

BADGE = {AUTO: ("green", "Auto-approved"), HUMAN: ("orange", "Sent to human review"),
         MISSING: ("blue", "Missing documents requested"), CORRECTION: ("red", "Correction requested")}
STATUS_ICON = {"pass": "✅ pass", "fail": "❌ fail", "uncertain": "🟠 near match", "unreadable": "⚠️ unreadable"}

with st.sidebar:
    st.header("Settings")
    mode = config.mode()
    st.write(f"**Mode:** {'Azure (live services)' if mode == 'azure' else 'Demo (runs offline)'}")
    if mode == "demo":
        st.caption("Add your own Azure keys to .env to switch to Azure AI Document Intelligence and Azure OpenAI.")
    threshold = st.slider("Auto-approve threshold", 0.50, 0.99, config.DEFAULT_THRESHOLD, 0.01,
                          help="An application is approved automatically only if every rule passes and every value "
                               "used was read with at least this confidence.")
    st.divider()
    st.caption("All documents in this app are fictional samples. Never upload real personal documents.")

st.title("AI document verification with human-in-the-loop")
st.caption("A replica of an agentic document-verification workflow for a government licensing service, "
           "built on public tools and fictional data. Service: Media Activity Permit (fictional).")

tab_run, tab_queue, tab_audit, tab_eval, tab_rules = st.tabs(
    ["Process an application", "Review queue", "Audit log", "Evaluation", "Ask the service rules"])

# ---------------- Process ----------------
with tab_run:
    left, right = st.columns([1, 2])
    with left:
        source = st.radio("Documents", ["Sample application", "Upload PDFs"], horizontal=True)
        files, app_id = [], ""
        if source == "Sample application":
            labels = evaluate.load_labels()
            options = list_sample_apps()
            app_id = st.selectbox("Application", options,
                                  format_func=lambda a: f"{a} - {labels.get(a, {}).get('scenario', '')}")
            files = files_for(app_id)
            st.caption("Documents: " + ", ".join(f.name for f in files))
        else:
            ups = st.file_uploader("Upload the application's PDFs", type=["pdf"], accept_multiple_files=True)
            if ups:
                tmp = Path(tempfile.mkdtemp())
                for u in ups:
                    (tmp / u.name).write_bytes(u.getvalue())
                files = sorted(tmp.glob("*.pdf"))
                app_id = "UPLOAD-" + tmp.name[-6:]
        go = st.button("Run verification", type="primary", disabled=not files)

    with right:
        if go:
            with st.spinner("Running the workflow..."):
                res = process_application(app_id, files, threshold)
            st.session_state["last"] = res
        res = st.session_state.get("last")
        if res:
            colour, label = BADGE[res.decision]
            st.markdown(f"### :{colour}[{label}]")
            c1, c2, c3 = st.columns(3)
            c1.metric("Confidence", f"{res.confidence:.2f}")
            c2.metric("Threshold", f"{res.threshold:.2f}")
            c3.metric("Audit record", f"#{res.audit_id}")
            st.markdown("**Why:**\n" + "\n".join(f"- {r}" for r in res.reasons))
            if res.message:
                st.markdown("**Message drafted for the applicant** (sent only after a person approves it):")
                st.text(res.message)

            st.markdown("#### Agent trace")
            st.dataframe(pd.DataFrame(res.trace), hide_index=True, use_container_width=True)

            if res.checks:
                st.markdown("#### Rule checks")
                st.dataframe(pd.DataFrame([{"rule": c.rule_id, "check": c.title, "result": STATUS_ICON[c.status],
                                            "confidence": round(c.confidence, 2), "detail": c.detail}
                                           for c in res.checks]), hide_index=True, use_container_width=True)

            st.markdown("#### What was read from each document")
            for d in res.documents:
                with st.expander(f"{d.file} - {d.doc_type} (type confidence {d.type_confidence:.2f})"):
                    st.dataframe(pd.DataFrame([{"field": f.name, "value": f.value, "confidence": round(f.confidence, 2),
                                                "note": f.note, "evidence": f.evidence} for f in d.fields.values()]),
                                 hide_index=True, use_container_width=True)
                    st.caption(f"Reader: {d.read.engine}")
                    st.code(d.read.text, language=None)

# ---------------- Review queue ----------------
with tab_queue:
    st.subheader("Applications waiting for a person")
    pending = audit.pending_reviews()
    if not pending:
        st.info("Nothing waiting. Run an application that needs review (e.g. APP-008, APP-012, APP-013, APP-016).")
    for p in pending:
        with st.container(border=True):
            st.markdown(f"**{p['app_id']}** - record #{p['id']} - confidence {p['confidence']:.2f} - {p['created_at']}")
            for r in json.loads(p["reasons"]):
                st.markdown(f"- {r}")
            reviewer = st.text_input("Reviewer", "Case officer", key=f"who{p['id']}")
            note = st.text_input("Note", key=f"note{p['id']}")
            a, b, c = st.columns(3)
            if a.button("Approve", key=f"ap{p['id']}"):
                audit.record_review(p["id"], reviewer, "Approved", note); st.rerun()
            if b.button("Request correction", key=f"rc{p['id']}"):
                audit.record_review(p["id"], reviewer, "Correction requested", note); st.rerun()
            if c.button("Reject", key=f"rj{p['id']}"):
                audit.record_review(p["id"], reviewer, "Rejected", note); st.rerun()

# ---------------- Audit ----------------
with tab_audit:
    st.subheader("Every decision, automatic and human")
    rows = audit.all_decisions()
    if rows:
        df = pd.DataFrame(rows)[["id", "app_id", "created_at", "mode", "decision", "confidence", "threshold",
                                 "reviewer", "review_decision", "review_note", "reviewed_at"]]
        st.dataframe(df, hide_index=True, use_container_width=True)
        st.download_button("Download audit log (CSV)", df.to_csv(index=False), "audit_log.csv", "text/csv")
        if st.button("Clear the log"):
            audit.clear(); st.rerun()
    else:
        st.info("No decisions yet.")

# ---------------- Evaluation ----------------
with tab_eval:
    st.subheader("Evaluation on the labelled test set")
    st.caption("16 fictional applications, each with the outcome a case officer would expect. "
               "The routing is replayed at every threshold to show the trade-off between automation and safety.")
    if st.button("Run evaluation", type="primary"):
        st.session_state["eval"] = evaluate.run(threshold)
    ev = st.session_state.get("eval")
    if ev:
        s = ev["summary"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Routing accuracy", f"{s['routing_accuracy']:.0%}")
        c2.metric("Automation rate", f"{s['automation_rate']:.0%}")
        c3.metric("Auto-approve precision", "-" if s["auto_approve_precision"] is None else f"{s['auto_approve_precision']:.0%}")
        c4.metric("Wrong auto-approvals", s["wrong_auto_approvals"])
        st.dataframe(pd.DataFrame(ev["rows"]), hide_index=True, use_container_width=True)
        sw = pd.DataFrame(ev["sweep"]).set_index("threshold")
        st.markdown("**Threshold sweep**")
        st.line_chart(sw[["routing_accuracy", "automation_rate"]])
        st.dataframe(sw, use_container_width=True)

# ---------------- Rules (RAG) ----------------
with tab_rules:
    st.subheader("Ask the service rules")
    st.caption("Retrieval over the service rules (RAG). In Azure mode the answer is written by Azure OpenAI from the "
               "retrieved rules only, with rule IDs cited.")
    q = st.text_input("Question", "How long must the office lease still run?")
    if st.button("Ask"):
        text, hits = rules.answer(q)
        st.write(text)
        st.caption("Retrieved: " + ", ".join(f"{h.rule_id} {h.title}" for h in hits))
