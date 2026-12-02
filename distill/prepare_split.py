"""Step 2a: clean the labelled questions and split them into train and dev.

- drop empty or too long rewrites (the teacher sometimes answers instead of rewriting)
- drop duplicates
- drop questions that are nearly the same as an evaluation question (cosine >= 0.85 with MiniLM):
  the evaluation must measure questions the student has never seen
- split by source passage, 10% dev
    python -m distill.prepare_split
"""
from collections import Counter

from sentence_transformers import SentenceTransformer

from distill.common import DEV, LABELS, ROOT, TRAIN, eval_questions, group_split, read_jsonl, too_similar, write_jsonl
from retrieval import EMBEDDING_MODEL

MAX_TARGET_CHARS = 300

if __name__ == "__main__":
    rows = read_jsonl(LABELS)
    print(f"{len(rows)} labelled questions")

    kept, seen, dropped = [], set(), Counter()
    for r in rows:
        key = r["question"].strip().lower()
        if not r["target"] or len(r["target"]) > MAX_TARGET_CHARS:
            dropped["empty or too long rewrite"] += 1
        elif key in seen:
            dropped["duplicate"] += 1
        else:
            seen.add(key)
            kept.append(r)

    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    embed = lambda texts: model.encode(texts, batch_size=64, convert_to_numpy=True)
    leaks = too_similar([r["question"] for r in kept], list(eval_questions()["question"]), embed)
    dropped["too similar to an eval question"] = sum(leaks)
    kept = [r for r, leak in zip(kept, leaks) if not leak]

    train, dev = group_split(kept)
    write_jsonl(TRAIN, train)
    write_jsonl(DEV, dev)
    print("dropped:", dict(dropped))
    print(f"train {len(train)}, dev {len(dev)}  ->  {TRAIN.relative_to(ROOT)}, {DEV.relative_to(ROOT)}")
    print("styles in train:", dict(Counter(r["style"] for r in train)))
    print("sources in train:", dict(Counter("IGU" if r["source"].startswith("igu") else "EU guide" for r in train)))
