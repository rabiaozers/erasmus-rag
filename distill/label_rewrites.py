"""Step 1b: the teacher (gpt-oss-120b, the production rewriter) rewrites every generated question.

Same model, same prompt and same settings as rag.rewrite_query, one question per request, so the
student copies exactly what production does. Groq's free tier allows about 200,000 tokens a day for
this model, which is a few hundred questions: run it once a day until everything is labelled.
    python -m distill.label_rewrites            (LIMIT=100 to label at most 100 this time)
"""
import os

from distill.common import (LABELS, QUESTIONS, ROOT, TEACHER_MODEL, DailyLimit, append_jsonl, groq_call, pause_for,
                            read_jsonl, target_from_raw)
from rag import REWRITE_PROMPT

LIMIT = int(os.getenv("LIMIT", "100000"))

if __name__ == "__main__":
    questions = read_jsonl(QUESTIONS)
    done = {row["question"] for row in read_jsonl(LABELS)}
    todo = [q for q in questions if q["question"] not in done]
    print(f"{len(questions)} questions, {len(done)} labelled, {len(todo)} to go")

    labelled, tokens_total = 0, 0
    try:
        for q in todo[:LIMIT]:
            raw, tokens = groq_call(TEACHER_MODEL, REWRITE_PROMPT, q["question"])
            append_jsonl(LABELS, [{**q, "raw": raw, "target": target_from_raw(raw)}])
            labelled += 1
            tokens_total += tokens
            if labelled % 20 == 0:
                print(f"  {labelled} labelled ({tokens_total} tokens so far)")
            pause_for(tokens)
    except DailyLimit as error:
        print(f"\nGroq's daily limit for {TEACHER_MODEL} is used up. Run this again tomorrow; it continues from here.\n{error}")

    total = len(read_jsonl(LABELS))
    print(f"\n{labelled} labelled now ({tokens_total} tokens), {total}/{len(questions)} in total -> {LABELS.relative_to(ROOT)}")
    if labelled:
        print(f"about {tokens_total // labelled} tokens per question")
