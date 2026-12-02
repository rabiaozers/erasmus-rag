"""Step 1a: write the questions the student model will learn to rewrite.

gpt-oss-20b reads passages from the index and writes 3 questions per passage, in the ways students
actually type: casual Turkish, a short English query, and a full question. Passages on pages that the
evaluation set asks about are skipped, so no training question is a copy of an evaluation question.

Resumable: run it again and it continues where it stopped (also after Groq's daily limit).
    python -m distill.make_questions
"""
import json
import os
import random

from distill.common import (QUESTION_MODEL, QUESTIONS, ROOT, BadJSON, DailyLimit, append_jsonl, eval_pages,
                            groq_call, parse_json, pause_for, read_jsonl)

N_PASSAGES = int(os.getenv("N_PASSAGES", "400"))   # 3 questions each
PER_CALL = 4                                        # passages per request (fewer requests per day)
MIN_WORDS = 40

PROMPT = """You help build training data for a search assistant used by students of Istanbul Gelisim University (IGU)
in Türkiye who want to go on Erasmus+.
For each numbered passage, write 3 questions that a student might type into the assistant and that the passage answers:
- "tr": casual Turkish, the way students write in chat: often lowercase, sometimes without Turkish characters
  (e.g. "staj hibesi ne kadar"), sometimes only 2-5 words.
- "en_short": a short English question or keyword query of 2-6 words (e.g. "grant for italy?").
- "full": one complete, natural question, in Turkish or in English.
The questions must be answerable from the passage. Do not copy sentences from it, and never mention
"the passage", "the text" or "the document".
Return JSON only: {"items": [{"passage": 1, "tr": "...", "en_short": "...", "full": "..."}, ...]}"""


def ask(user):
    """The questions for one batch. The model sometimes writes invalid JSON: then Groq's JSON mode refuses
    the answer, so try once more without JSON mode and read the JSON out of the text. (None, tokens) if both fail."""
    tokens = 0
    for json_mode in (True, False):
        try:
            text, used = groq_call(QUESTION_MODEL, PROMPT, user, json_mode=json_mode, reasoning_effort="low")
            tokens += used
            items = parse_json(text).get("items", [])
            if isinstance(items, list):
                return items, tokens
        except BadJSON:
            pass
    return None, max(tokens, 1500)


def choose_passages(chunks):
    """All IGU passages (what students ask about most) and a random sample of the EU guide, minus eval pages."""
    banned = eval_pages()
    usable = [i for i, (source, page, text) in enumerate(chunks)
              if (source, page) not in banned and len(text.split()) >= MIN_WORDS]
    igu = [i for i in usable if chunks[i][0].startswith("igu")]
    guide = [i for i in usable if not chunks[i][0].startswith("igu")]
    random.Random(42).shuffle(guide)
    chosen = igu + guide[: max(0, N_PASSAGES - len(igu))]
    return chosen, len(chunks) - len(usable)


if __name__ == "__main__":
    chunks = json.load(open(ROOT / "demo" / "chunks.json", encoding="utf-8"))
    chosen, skipped = choose_passages(chunks)
    done = {row["chunk"] for row in read_jsonl(QUESTIONS)}
    todo = [i for i in chosen if i not in done]
    print(f"{len(chosen)} passages chosen ({skipped} skipped: eval pages or too short); {len(done)} done, {len(todo)} to go")

    written = 0
    try:
        for start in range(0, len(todo), PER_CALL):
            batch = todo[start:start + PER_CALL]
            user = "\n\n".join(f"Passage {n + 1}:\n{chunks[i][2]}" for n, i in enumerate(batch))
            items, tokens = ask(user)
            if items is None:
                print(f"  skipped passages {batch}: no valid JSON after two tries")
                continue
            rows = []
            for item in items:
                n = item.get("passage")
                if not isinstance(n, int) or not 1 <= n <= len(batch):
                    continue
                i = batch[n - 1]
                for style in ("tr", "en_short", "full"):
                    q = str(item.get(style, "")).strip()
                    if 3 <= len(q) <= 200:
                        rows.append({"chunk": i, "source": chunks[i][0], "page": chunks[i][1], "style": style, "question": q})
            append_jsonl(QUESTIONS, rows)
            written += len(rows)
            print(f"  {start + len(batch)}/{len(todo)} passages, +{len(rows)} questions ({tokens} tokens)")
            pause_for(tokens)
    except DailyLimit as error:
        print(f"\nGroq's daily limit for {QUESTION_MODEL} is used up. Run this again tomorrow; it continues from here.\n{error}")
    print(f"\n{written} questions written now, {len(read_jsonl(QUESTIONS))} in total -> {QUESTIONS.relative_to(ROOT)}")
