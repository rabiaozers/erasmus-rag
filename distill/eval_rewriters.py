"""Step 3: compare the rewriters where it matters, in retrieval.

For every answerable evaluation question, each rewriter writes a search query, and the production
retrieval (BM25 + embeddings + reranker, on the demo index) searches with [question, query].
Reported: recall@1 and recall@5 overall and for the short / Turkish / IGU questions, the median time
per rewrite on this machine, and, on the dev set, how often the rewrite matches the teacher's.
    python -m distill.eval_rewriters        (REWRITERS="none,teacher,lora:qwen0.5b-rewriter-1200" to choose)

Each finished rewriter's row is saved in distill/results/rows/, and a later run reuses it (FORCE=1 to
measure again), so an interrupted run only redoes what did not finish.
"""
import json
import os
import re
import statistics
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")         # every model is already downloaded; never wait on the network

import pandas as pd
from sentence_transformers import CrossEncoder, SentenceTransformer

from distill.common import ADAPTERS, DEV, ROOT, eval_questions, read_jsonl
from distill.rewriters import make_rewriter, unload_ollama
from memory_store import MemoryStore
from metrics import parse_pages
from rag import clean_rewrite
from retrieval import EMBEDDING_MODEL, RERANKER_NAME, BM25Index, retrieve

SUBSETS = ("short", "turkish", "igu")
DEV_N = int(os.getenv("DEV_N", "150"))


def default_rewriters():
    # only finished runs: train_lora.py writes train_log.json at the very end
    adapters = sorted((p.name for p in ADAPTERS.glob("*") if (p / "train_log.json").exists()),
                      key=lambda n: int(re.sub(r"\D", "", n.split("-")[-1]) or 0))
    return ["none", "teacher", "ollama:qwen2.5:3b", "hf:Qwen/Qwen2.5-0.5B-Instruct"] + [f"lora:{a}" for a in adapters]


def words(text):
    return re.findall(r"\w+", text.lower())


def token_f1(a, b):
    a, b = words(a), words(b)
    common = sum(min(a.count(w), b.count(w)) for w in set(a))
    if not common:
        return 0.0
    precision, recall = common / len(a), common / len(b)
    return 2 * precision * recall / (precision + recall)


def recall(questions, queries, store, model, bm25, reranker):
    """{question id: (hit@1, hit@5)} with the same search as rag.answer."""
    hits = {}
    for _, q in questions.iterrows():
        query = queries.get(q["id"])
        extra = {"search_queries": [q["question"], query]} if query else {}
        rows = retrieve(store, model, q["question"], k=5, method="rerank", bm25=bm25, reranker=reranker, **extra)
        found = [(r[0], r[1]) for r in rows]
        correct = parse_pages(q["pages"])
        hits[q["id"]] = (any(p in found[:1] for p in correct), any(p in found[:5] for p in correct))
    return hits


if __name__ == "__main__":
    names = os.getenv("REWRITERS", "").split(",") if os.getenv("REWRITERS") else default_rewriters()
    questions = eval_questions()
    dev = read_jsonl(DEV)[:DEV_N]
    store = MemoryStore(ROOT / "demo" / "chunks.json", ROOT / "demo" / "embeddings.npy")
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    reranker = CrossEncoder(RERANKER_NAME, device="cpu")
    bm25 = BM25Index(store)
    print(f"{len(questions)} answerable eval questions, {len(dev)} dev questions; rewriters: {names}")

    rows_dir = ROOT / "distill" / "results" / "rows"
    rows_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for name in names:
        print(f"\n--- {name} ---")
        safe = re.sub(r"[^\w.-]+", "-", name)
        cached = rows_dir / f"{safe}.json"
        if cached.exists() and os.getenv("FORCE") != "1":
            row = json.loads(cached.read_text(encoding="utf-8"))
            print("   (already measured)", row)
            results.append(row)
            continue
        try:
            rewrite = make_rewriter(name)
        except Exception as error:                      # e.g. Ollama is not running
            print(f"  skipped: {error}")
            continue
        queries, times = {}, []
        if rewrite:
            try:
                rewrite("warm-up question")             # the first call loads things; not timed
                for _, q in questions.iterrows():
                    t0 = time.perf_counter()
                    queries[q["id"]] = rewrite(q["question"])
                    times.append(time.perf_counter() - t0)
            except Exception as error:
                print(f"  skipped: {error}")
                continue
            pd.DataFrame({"id": list(queries), "question": [questions.set_index("id").loc[i, "question"] for i in queries],
                          "rewritten": list(queries.values())}).to_csv(ROOT / "eval" / f"rewrites_{safe}.csv", index=False)

        hits = recall(questions, queries, store, model, bm25, reranker)
        row = {"rewriter": name, "recall@1": sum(h[0] for h in hits.values()) / len(hits),
               "recall@5": sum(h[1] for h in hits.values()) / len(hits)}
        for subset in SUBSETS:
            ids = set(questions[questions["type"] == subset]["id"])
            row[f"r@5 {subset}"] = sum(hits[i][1] for i in ids) / len(ids) if ids else None
        row["ms/question"] = round(1000 * statistics.median(times)) if times else 0
        if rewrite and name != "teacher" and dev:
            outs = [rewrite(d["question"]) for d in dev]
            refs = [clean_rewrite(d["question"], d["target"]) for d in dev]
            row["dev exact"] = sum(o.strip().lower() == r.strip().lower() for o, r in zip(outs, refs)) / len(dev)
            row["dev token F1"] = statistics.mean(token_f1(o, r) for o, r in zip(outs, refs))
        print("  ", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()})
        results.append(row)
        cached.write_text(json.dumps(row), encoding="utf-8")
        if name.startswith("ollama:"):
            unload_ollama(name.split(":", 1)[1])        # free the GPU for the Hugging Face models that follow
        del rewrite
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass

    table = pd.DataFrame(results)
    out = ROOT / "distill" / "results"
    out.mkdir(exist_ok=True)
    table.to_csv(out / "rewriters.csv", index=False)
    with open(out / "rewriters.md", "w", encoding="utf-8") as f:
        f.write(table.to_markdown(index=False, floatfmt=".2f"))
    print("\n" + table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    print(f"\nsaved -> {out / 'rewriters.md'}")
