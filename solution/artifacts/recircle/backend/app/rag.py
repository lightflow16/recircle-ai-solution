"""Policy RAG over pgvector: cosine similarity search (<=>) on policy clause embeddings."""
import re

from . import llm
from .agents.base import prompt
from .db import meta_get, q, vec


def search(question: str, category: str | None = None, k: int = 4) -> list[dict]:
    space = meta_get("embedding_space", "hashed")
    [v], _ = llm.embed([question], prefer="hashed" if space == "hashed" else None)
    rows = q("""SELECT id, category, title, text, version, 1 - (embedding <=> %s::vector) AS score
                FROM policies WHERE (%s::text IS NULL OR category IN (%s, 'general'))
                ORDER BY embedding <=> %s::vector LIMIT %s""", (vec(v), category, category, vec(v), k * 3))
    for r in rows:
        # small boost for clauses specific to the requested category over general ones
        r["score"] = round(float(r["score"]) + (0.1 if category and r["category"] == category else 0.0), 3)
    rows.sort(key=lambda r: -r["score"])
    return rows[:k]


def answer(question: str, category: str | None = None) -> dict:
    hits = search(question, category)
    citations = [{"id": h["id"], "title": h["title"], "version": h["version"], "excerpt": h["text"][:220], "score": h["score"]} for h in hits]
    if not hits:
        return {"answer": "No approved policy covers this question; hold the case for returns operations [POL-GEN-004].", "citations": [], "mode": llm.mode()}
    # Extractive fallback: the most relevant sentences from the top clauses, each with its citation.
    words = set(re.findall(r"[a-z]+", question.lower())) - {"the", "a", "an", "is", "can", "do", "we", "what", "how", "if", "of", "for", "to", "and"}
    parts = []
    for h in hits[:2]:
        sents = re.split(r"(?<=\.)\s+", h["text"])
        best = max(sents, key=lambda s: len(words & set(re.findall(r"[a-z]+", s.lower()))))
        parts.append(f"{best} [{h['id']}]")
    fallback = {"answer": " ".join(parts)}
    out, meta = llm.call_json(prompt("policy_assistant"), {"question": question, "clauses": [{"id": h["id"], "title": h["title"], "text": h["text"]} for h in hits]}, fallback)
    text = out.get("answer") if isinstance(out.get("answer"), str) and out.get("answer").strip() else fallback["answer"]
    return {"answer": text, "citations": citations, "mode": meta.mode, "model": meta.model, "tokens": meta.tokens_in + meta.tokens_out, "cost_usd": meta.cost_usd}
