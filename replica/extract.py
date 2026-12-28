"""Read a document, classify it, and pull out its fields with a confidence for each.

Demo mode : pypdf reads the text; a simple OCR-quality heuristic scores each line
            (characters that look like misread digits, e.g. 'O' or 'l' inside a date, lower it).
Azure mode: Azure AI Document Intelligence (prebuilt-layout) reads the page and gives a confidence
            per word; Azure OpenAI classifies the document and extracts the fields, quoting the line
            it used, and the confidence of that line becomes the field's confidence.
"""
import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config
from .schema import CODE_FIELDS, DATE_FIELDS, DOC_TYPES

SUSPECT = re.compile(r"(?<=\d)[OolI]|[OolI](?=\d)")


@dataclass
class Line:
    text: str
    confidence: float


@dataclass
class ReadResult:
    file: str
    lines: list[Line]
    engine: str

    @property
    def text(self) -> str:
        return "\n".join(l.text for l in self.lines)


@dataclass
class Field:
    name: str
    value: str | None
    confidence: float
    evidence: str = ""
    note: str = ""


@dataclass
class Document:
    file: str
    doc_type: str
    type_confidence: float
    fields: dict[str, Field] = field(default_factory=dict)
    read: ReadResult | None = None


# ---------- reading ----------

def read_pdf(path: Path) -> ReadResult:
    if config.mode() == "azure":
        return _read_azure(path)
    return _read_local(path)


def _read_local(path: Path) -> ReadResult:
    from pypdf import PdfReader
    lines = []
    for page in PdfReader(str(path)).pages:
        for raw in (page.extract_text() or "").splitlines():
            t = raw.strip()
            if not t:
                continue
            conf = 0.70 if SUSPECT.search(t.split(":", 1)[-1]) else 0.99
            lines.append(Line(t, conf))
    return ReadResult(path.name, lines, "pypdf + OCR-quality heuristic (demo mode)")


def _read_azure(path: Path) -> ReadResult:
    from azure.ai.documentintelligence import DocumentIntelligenceClient
    from azure.core.credentials import AzureKeyCredential
    client = DocumentIntelligenceClient(config.DOCINTEL_ENDPOINT, AzureKeyCredential(config.DOCINTEL_KEY))
    with open(path, "rb") as f:
        poller = client.begin_analyze_document("prebuilt-layout", body=f, content_type="application/octet-stream")
    result = poller.result()
    lines = []
    for page in result.pages or []:
        words = page.words or []
        for ln in page.lines or []:
            span_start = ln.spans[0].offset if ln.spans else -1
            span_end = span_start + (ln.spans[0].length if ln.spans else 0)
            confs = [w.confidence for w in words
                     if w.span and span_start <= w.span.offset < span_end and w.confidence is not None]
            lines.append(Line(ln.content.strip(), round(sum(confs) / len(confs), 3) if confs else 0.5))
    return ReadResult(path.name, lines, "Azure AI Document Intelligence prebuilt-layout")


# ---------- classifying ----------

def classify(read: ReadResult) -> tuple[str, float]:
    if config.mode() == "azure":
        from . import llm
        options = ", ".join(DOC_TYPES)
        out = llm.chat_json(
            "You classify documents submitted to a government licensing service. "
            f"Answer as JSON {{\"doc_type\": one of [{options}, \"other\"], \"confidence\": 0-1}}.",
            read.text[:4000])
        dt = out.get("doc_type", "other")
        return (dt if dt in DOC_TYPES else "other"), float(out.get("confidence", 0.5))
    head = " ".join(l.text.lower() for l in read.lines[:6])
    for dt, spec in DOC_TYPES.items():
        if any(k in head for k in spec["keywords"]):
            return dt, 0.99
    return "other", 0.4


# ---------- extracting ----------

def _clean(name: str, value: str) -> tuple[str, bool]:
    """Normalise a value; return (value, changed) where changed means OCR repair was needed."""
    v = value.strip()
    if name in DATE_FIELDS or name in CODE_FIELDS:
        repaired = re.sub(r"(?<=\d)[Oo]|[Oo](?=\d)", "0", v)
        repaired = re.sub(r"(?<=\d)[lI]|[lI](?=\d)", "1", repaired)
        return repaired, repaired != v
    return v, False


def extract_fields(doc_type: str, read: ReadResult) -> dict[str, Field]:
    if doc_type not in DOC_TYPES:
        return {}
    if config.mode() == "azure":
        return _extract_azure(doc_type, read)
    return _extract_local(doc_type, read)


def _extract_local(doc_type: str, read: ReadResult) -> dict[str, Field]:
    out = {}
    for name, label in DOC_TYPES[doc_type]["fields"].items():
        hit = next((l for l in read.lines if l.text.lower().startswith(label.lower() + ":")), None)
        if not hit:
            out[name] = Field(name, None, 0.0, note="not found on the document")
            continue
        value, repaired = _clean(name, hit.text.split(":", 1)[1])
        conf = min(hit.confidence, 0.70) if repaired else hit.confidence
        out[name] = Field(name, value or None, conf if value else 0.0, evidence=hit.text,
                          note="characters repaired (possible misread)" if repaired else "")
    return out


def _extract_azure(doc_type: str, read: ReadResult) -> dict[str, Field]:
    from . import llm
    spec = DOC_TYPES[doc_type]["fields"]
    schema = ", ".join(f'"{k}": {{"value": string|null, "evidence": exact line copied from the text}}' for k in spec)
    out_json = llm.chat_json(
        "You extract fields from one document. Copy values exactly as printed; dates as YYYY-MM-DD. "
        "Never guess: if a field is not on the document, use null. "
        f"Answer as JSON {{{schema}}}. Field meanings: " + "; ".join(f"{k} = {v}" for k, v in spec.items()),
        read.text[:6000])
    out = {}
    for name in spec:
        item = out_json.get(name) or {}
        value, evidence = item.get("value"), (item.get("evidence") or "").strip()
        if not value:
            out[name] = Field(name, None, 0.0, note="not found on the document")
            continue
        value, repaired = _clean(name, str(value))
        best = max(read.lines, key=lambda l: difflib.SequenceMatcher(None, l.text, evidence).ratio(), default=None)
        conf = best.confidence if best and evidence else 0.5
        if repaired:
            conf = min(conf, 0.70)
        out[name] = Field(name, value, round(conf, 3), evidence=evidence or (best.text if best else ""),
                          note="characters repaired (possible misread)" if repaired else "")
    return out


def process_file(path: Path) -> Document:
    read = read_pdf(path)
    dt, tconf = classify(read)
    return Document(path.name, dt, tconf, extract_fields(dt, read), read)
