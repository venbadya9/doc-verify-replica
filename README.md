# AI document verification with human-in-the-loop (replica)

[![CI](https://github.com/venbadya9/doc-verify-replica/actions/workflows/ci.yml/badge.svg)](https://github.com/venbadya9/doc-verify-replica/actions/workflows/ci.yml) [![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://doc-verify-replica.streamlit.app)

**Live demo:** https://doc-verify-replica.streamlit.app (demo mode, fictional data; the app may take ~30 seconds to wake up)

A working replica of an agentic document-verification workflow for a government licensing service.
It reads an applicant's documents, checks them against service rules, scores its own confidence,
approves the clear cases automatically, sends the unclear ones to a person, drafts messages to the
applicant, and logs every decision.

Built by Venkatesh Badya as a portfolio project on **public tools and fictional data**. It recreates the
*pattern* of production work, not any organisation's system: the service ("Media Activity Permit"),
the authority, companies, people and documents are all invented.

![Process an application](docs/process_012.png)

| Review queue | Evaluation |
|---|---|
| ![Review queue](docs/queue.png) | ![Evaluation](docs/eval.png) |

Screenshots are captured from the running app by the CI workflow on every push.

## What it shows

| Capability | Where |
|---|---|
| OCR reading with per-line confidence | `replica/extract.py` |
| Document classification and field extraction with evidence | `replica/extract.py` |
| RAG over service rules (embeddings or BM25) | `replica/rules.py`, `knowledge/service_rules.md` |
| Deterministic rule checks: pass / fail / near match / unreadable | `replica/checks.py` |
| Agentic workflow with a step-by-step trace | `replica/workflow.py` |
| Confidence threshold routing (auto-approve vs human review) | `decide()` in `replica/workflow.py` |
| Human review queue and audit log | `app.py`, `replica/audit.py` |
| Evaluation on a labelled test set + threshold sweep | `replica/evaluate.py` |

Architecture and design decisions: [docs/architecture.md](docs/architecture.md)

## Run it (demo mode, no accounts needed)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/generate_samples.py                     # 16 fictional applications (the app also does this on first run)
streamlit run app.py
```
Open http://localhost:8501. Try APP-001 (auto-approve), APP-006 (missing document), APP-008 (OCR misread),
APP-012 (near-match name), then the Review queue, Audit log and Evaluation tabs.

Tests: `python tests/test_workflow.py`

## Azure mode (real services)

Use **your own** Azure subscription (a free account works). Never use an employer's subscription or real applicant data.

1. Create an **Azure AI Document Intelligence** resource (free F0 tier) and copy its endpoint and key.
2. Create an **Azure OpenAI** resource (or an Azure AI Foundry project) and deploy a chat model, e.g. `gpt-4o-mini`.
   Optionally deploy `text-embedding-3-small` for embedding-based rule retrieval.
3. `cp .env.example .env` and fill in the endpoints, keys and deployment names.
4. `streamlit run app.py` - the sidebar shows **Mode: Azure**.

In Azure mode Document Intelligence reads the PDFs (word-level confidence), Azure OpenAI classifies them,
extracts fields with an evidence quote, retrieves rules by embeddings and drafts the applicant messages.
Pass/fail decisions stay in deterministic code in both modes.

## Project layout

```
app.py                     Streamlit UI (5 tabs)
replica/config.py          settings, demo/Azure mode switch
replica/schema.py          document types and fields
replica/extract.py         read, classify, extract (demo + Azure)
replica/rules.py           rule knowledge base + retrieval (RAG)
replica/checks.py          deterministic rule checks R2-R9
replica/workflow.py        agentic workflow, routing policy, messages, trace
replica/audit.py           SQLite audit log and review queue
replica/evaluate.py        test-set evaluation and threshold sweep
knowledge/service_rules.md fictional service rules R1-R10
scripts/generate_samples.py fictional sample PDFs + expected outcomes
data/applications/         16 sample applications (generated on first run)
data/testset.json          expected outcome per application
tests/test_workflow.py     smoke tests (demo and Azure code paths)
scripts/screenshots.py     captures the README screenshots (run by CI)
.github/workflows/ci.yml   tests + screenshots on every push
```

## Live demo on Streamlit Community Cloud (free)

1. Sign in at https://share.streamlit.io with GitHub and choose **Create app → Deploy a public app from GitHub**.
2. Repository `venbadya9/doc-verify-replica`, branch `main`, main file `app.py`. Deploy.
3. It starts in **demo mode** (no keys needed). For Azure mode, open the app's **Settings → Secrets** and paste
   the same names as `.env.example`, in TOML form:

```toml
AZURE_DOCINTEL_ENDPOINT = "https://<your-resource>.cognitiveservices.azure.com/"
AZURE_DOCINTEL_KEY = "..."
AZURE_OPENAI_ENDPOINT = "https://<your-resource>.openai.azure.com/"
AZURE_OPENAI_KEY = "..."
AZURE_OPENAI_API_VERSION = "2024-10-21"
AZURE_OPENAI_CHAT_DEPLOYMENT = "gpt-4o-mini"
AZURE_OPENAI_EMBED_DEPLOYMENT = ""
```
Streamlit exposes these as environment variables, so the app switches to Azure mode on its next start.
Keys live only in Streamlit's secret store or your local `.env`, never in the repository (`.env` is git-ignored).

## Limits

- The test set is 16 designed scenarios, not a benchmark; it proves the routing logic, not field accuracy at scale.
- Demo mode simulates OCR confidence with a heuristic; real confidence comes from Document Intelligence in Azure mode.
- English only in the samples; Document Intelligence also reads Arabic.
- Single-user Streamlit app with SQLite; production would add authentication, role-based access, encryption and a managed database.
