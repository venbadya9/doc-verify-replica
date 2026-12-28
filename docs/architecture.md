# Architecture

```mermaid
flowchart LR
    A[Applicant uploads PDFs] --> B[Read<br/>Document Intelligence / pypdf<br/>text + confidence per line]
    B --> C[Classify<br/>which of 5 document types]
    C --> D{All 5 present? R1}
    D -- no --> M[Draft request for missing documents]
    D -- yes --> E[Extract fields<br/>LLM quotes its evidence line<br/>field confidence = line confidence]
    E --> F[Retrieve service rules<br/>RAG: embeddings or BM25]
    F --> G[Verify<br/>deterministic rule checks R2-R9<br/>pass / fail / near match / unreadable]
    G --> H{Route R10<br/>threshold 0.92}
    H -- all pass, high confidence --> I[Auto-approve]
    H -- clear failure --> J[Draft correction request]
    H -- low confidence / near match / unreadable --> K[Human review queue]
    K --> L[Case officer decides]
    I & J & M & L --> N[(Audit log: every decision,<br/>reasons, checks, trace, reviewer)]
```

## Components

| Layer | Demo mode (offline) | Azure mode |
|---|---|---|
| Reading (OCR) | pypdf text + OCR-quality heuristic | Azure AI Document Intelligence `prebuilt-layout`, word confidence |
| Classification | keyword match on the title | Azure OpenAI, JSON output |
| Field extraction | label: value parsing | Azure OpenAI, JSON with an evidence quote per field |
| Rule retrieval (RAG) | BM25 over `knowledge/service_rules.md` | Azure OpenAI embeddings + cosine (BM25 fallback) |
| Verification | deterministic Python checks | same deterministic checks (the model never decides alone) |
| Routing | confidence threshold policy (R10) | same |
| Applicant messages | template | Azure OpenAI, grounded on the retrieved rules |
| Audit | SQLite | SQLite (swap for Azure SQL / Cosmos DB in production) |
| UI | Streamlit | Streamlit |

## Design decisions

1. **The model reads, code decides.** The LLM extracts and explains; pass/fail calls are deterministic code, so they are testable and auditable.
2. **Confidence flows from the page.** A field's confidence is the OCR confidence of the line it came from; a decision's confidence is the lowest confidence of the values it used.
3. **Humans see the hard cases.** Low confidence, near-match names and unreadable values go to a review queue with the reasons; nothing ambiguous is auto-approved.
4. **One threshold, replayable.** Routing is a pure function, so the evaluation replays it at any threshold to show the automation-versus-safety trade-off.
5. **RAG over rules, not fine-tuning.** Rules change without retraining; messages and answers cite rule IDs.
6. **Everything is logged.** Each decision stores its reasons, checks, agent trace, threshold, mode and any reviewer action.
