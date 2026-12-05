"""Are the recall@5 differences between rewriters real, or noise from 56 questions?

Reads the queries that eval_rewriters.py saved (eval/rewrites_<name>.csv), searches again with each, and
compares rewriters question by question with an exact McNemar test: only the questions where one rewriter
finds the page and the other does not count, and under "no difference" each side wins those half the time.
    python -m distill.paired            (after python -m distill.eval_rewriters)
"""
import os
from math import comb

import pandas as pd

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from sentence_transformers import CrossEncoder, SentenceTransformer  # noqa: E402

from distill.common import ROOT, eval_questions  # noqa: E402
from distill.eval_rewriters import recall  # noqa: E402
from memory_store import MemoryStore  # noqa: E402
from retrieval import EMBEDDING_MODEL, RERANKER_NAME, BM25Index  # noqa: E402


def mcnemar_p(only_a, only_b):
    """Exact two-sided McNemar p-value from the discordant counts."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def load_hits():
    questions = eval_questions()
    store = MemoryStore(ROOT / "demo" / "chunks.json", ROOT / "demo" / "embeddings.npy")
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    reranker = CrossEncoder(RERANKER_NAME, device="cpu")
    bm25 = BM25Index(store)
    hits = {"none": recall(questions, {}, store, model, bm25, reranker)}
    for path in sorted((ROOT / "eval").glob("rewrites_*.csv")):
        rows = pd.read_csv(path)
        queries = dict(zip(rows["id"], rows["rewritten"].fillna("")))
        hits[path.stem.removeprefix("rewrites_")] = recall(questions, queries, store, model, bm25, reranker)
    return hits


if __name__ == "__main__":
    hits = load_hits()
    names = list(hits)
    found = {n: {i: h[1] for i, h in hits[n].items()} for n in names}
    print("recall@5:", {n: f"{sum(f.values())}/{len(f)}" for n, f in found.items()})

    reference = os.getenv("REFERENCE", "teacher")
    lines = [f"| A | B | A finds, B not | B finds, A not | p (exact McNemar) |", "|---|---|---|---|---|"]
    pairs = [(reference, n) for n in names if n != reference]
    pairs += [(a, b) for a in names for b in names
              if a < b and a.startswith("lora-") and b.startswith("lora-") and a.split("-")[-1] == b.split("-")[-1]]
    for a, b in pairs:
        if a not in found or b not in found:
            continue
        only_a = sum(found[a][i] and not found[b][i] for i in found[a])
        only_b = sum(found[b][i] and not found[a][i] for i in found[a])
        lines.append(f"| {a} | {b} | {only_a} | {only_b} | {mcnemar_p(only_a, only_b):.2f} |")
    table = "\n".join(lines)
    print(table)
    out = ROOT / "distill" / "results"
    out.mkdir(exist_ok=True)
    (out / "paired.md").write_text(table + "\n", encoding="utf-8")
    print(f"saved -> {out / 'paired.md'}")
