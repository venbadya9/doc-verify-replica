"""Service rules as a small knowledge base, with retrieval (RAG).

Demo mode : BM25 keyword retrieval.
Azure mode: embeddings (if an embeddings deployment is set) with cosine similarity, else BM25;
            answers are written by Azure OpenAI from the retrieved rules only, citing rule IDs.
"""
import math
import re
from dataclasses import dataclass
from functools import lru_cache

from . import config


@dataclass
class Rule:
    rule_id: str
    title: str
    text: str


@lru_cache(maxsize=1)
def load_rules() -> list[Rule]:
    raw = config.RULES_FILE.read_text(encoding="utf-8")
    rules = []
    for block in re.split(r"\n## ", raw)[1:]:
        head, _, body = block.partition("\n")
        rid, _, title = head.partition(" ")
        rules.append(Rule(rid.strip(), title.strip(), body.strip()))
    return rules


def rule(rule_id: str) -> Rule:
    return next(r for r in load_rules() if r.rule_id == rule_id)


def _tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def _bm25(query: str, k: int) -> list[tuple[Rule, float]]:
    docs = [_tok(r.title + " " + r.text) for r in load_rules()]
    avg = sum(map(len, docs)) / len(docs)
    q = _tok(query)
    scores = []
    for r, d in zip(load_rules(), docs):
        s = 0.0
        for t in set(q):
            df = sum(1 for x in docs if t in x)
            if not df:
                continue
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            tf = d.count(t)
            s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / avg))
        scores.append((r, s))
    return sorted(scores, key=lambda x: -x[1])[:k]


@lru_cache(maxsize=1)
def _rule_vectors():
    from . import llm
    return llm.embed([r.title + "\n" + r.text for r in load_rules()])


def retrieve(query: str, k: int = 3) -> list[tuple[Rule, float]]:
    if config.mode() == "azure" and config.EMBED_DEPLOYMENT:
        from . import llm
        qv = llm.embed([query])[0]
        def cos(a, b):
            return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))
        scored = [(r, cos(qv, v)) for r, v in zip(load_rules(), _rule_vectors())]
        return sorted(scored, key=lambda x: -x[1])[:k]
    return _bm25(query, k)


def answer(question: str) -> tuple[str, list[Rule]]:
    hits = [r for r, s in retrieve(question, 3) if s > 0]
    if not hits:
        return "None of the service rules covers that question.", []
    if config.mode() == "azure":
        from . import llm
        context = "\n\n".join(f"[{r.rule_id}] {r.title}\n{r.text}" for r in hits)
        text = llm.chat_text(
            "Answer only from the rules given. Cite rule IDs in square brackets. "
            "If the rules do not answer the question, say so.",
            f"Rules:\n{context}\n\nQuestion: {question}")
        return text, hits
    top = hits[0]
    return f"[{top.rule_id}] {top.title}: {top.text}", hits
