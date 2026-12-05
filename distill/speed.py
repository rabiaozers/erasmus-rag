"""Time each rewriter on this machine, every model in its own fresh process.

eval_rewriters.py loads the models one after another in one process; on a small GPU that makes the later
ones slower. Here each model starts on an empty GPU, writes a warm-up query (not timed), then the first
N evaluation questions; reported is the median time per question.
    python -m distill.speed                (N=20; REWRITERS="hf:...,lora:..." to choose)
"""
import json
import os
import statistics
import subprocess
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from distill.common import ROOT, eval_questions  # noqa: E402

N = int(os.getenv("N", "20"))


def time_one(name):
    from distill.rewriters import make_rewriter
    rewrite = make_rewriter(name)
    rewrite("warm-up question")
    times, lengths = [], []
    for question in eval_questions()["question"].head(N):
        start = time.perf_counter()
        out = rewrite(question)
        times.append(time.perf_counter() - start)
        lengths.append(len(out.split()))
    return {"rewriter": name, "ms/question": round(1000 * statistics.median(times)),
            "words/query": round(statistics.mean(lengths), 1), "questions": len(times)}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "one":
        print("RESULT " + json.dumps(time_one(sys.argv[2])), flush=True)
        sys.exit(0)

    if os.getenv("REWRITERS"):
        names = os.getenv("REWRITERS").split(",")
    else:
        from distill.eval_rewriters import default_rewriters
        names = [n for n in default_rewriters() if n.startswith(("hf:", "lora:"))]
    rows = []
    for name in names:
        print(f"--- {name}", flush=True)
        done = subprocess.run([sys.executable, "-m", "distill.speed", "one", name], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", cwd=ROOT)
        result = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
        if not result:
            print("   failed:", (done.stderr or done.stdout).strip().splitlines()[-1:])
            continue
        rows.append(json.loads(result[-1][7:]))
        print("  ", rows[-1], flush=True)

    import pandas as pd
    table = pd.DataFrame(rows)
    out = ROOT / "distill" / "results"
    out.mkdir(exist_ok=True)
    (out / "speed.md").write_text(table.to_markdown(index=False) + "\n", encoding="utf-8")
    print("\n" + table.to_string(index=False))
    print(f"saved -> {out / 'speed.md'}")
