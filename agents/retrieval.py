"""Lightweight retrieval: no vector DB needed for a hackathon demo."""
import re
from collections import Counter

STOP = set("""a an the and or of to in on for with is are was were be been it this that these those as by at from
which what who how why when where can could would should will do does did not no yes you your i we they he she
them his her its our their there here than then so if but about into over under also more most such""".split())


def _tokens(text):
    return [w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9\-]+", text.lower()) if w not in STOP and len(w) > 2]


def chunk(text, size=900, overlap=150):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= size:
        return [text] if text else []
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i : i + size])
        i += size - overlap
    return chunks


def top_chunks(text, query, k=3, size=900):
    chunks = chunk(text, size=size)
    if len(chunks) <= k:
        return chunks
    q = Counter(_tokens(query))
    if not q:
        return chunks[:k]
    scored = []
    for idx, c in enumerate(chunks):
        ct = Counter(_tokens(c))
        score = sum(min(ct[w], 3) * n for w, n in q.items())
        scored.append((score, -idx, c))
    scored.sort(reverse=True)
    best = [c for s, _, c in scored[:k]]
    return best


def overview(text, max_chars=4000):
    """Evenly sampled slices of the material, for agents that need the whole picture."""
    chunks = chunk(text, size=800, overlap=0)
    if sum(len(c) for c in chunks) <= max_chars:
        return "\n\n".join(chunks)
    n = max(1, max_chars // 800)
    step = len(chunks) / n
    return "\n\n[...]\n\n".join(chunks[int(i * step)] for i in range(n))
