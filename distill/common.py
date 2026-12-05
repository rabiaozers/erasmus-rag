"""Shared pieces of the distillation experiment.

The idea: the RAG pipeline rewrites every question into a full English search query with a 120B model
on Groq (rag.rewrite_query). Can a 0.5B model, fine-tuned with LoRA on the 120B model's rewrites, do the
same job locally without losing retrieval quality? This module holds what the steps share: paths,
the Groq call, the chat format, the eval-leakage filter and the train/dev split.
"""
import json
import os
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from metrics import parse_pages
from rag import GROQ_URL, REWRITE_PROMPT, groq_api_key

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "distill" / "data"
QUESTIONS = DATA / "questions.jsonl"      # generated student questions (one per line)
LABELS = DATA / "labels.jsonl"            # the teacher's rewrite of each question
TRAIN = DATA / "train.jsonl"
DEV = DATA / "dev.jsonl"
ADAPTERS = ROOT / "distill" / "adapters"  # LoRA weights (not committed: they go to Hugging Face)

QUESTION_MODEL = "openai/gpt-oss-20b"     # writes the questions (its own daily quota)
TEACHER_MODEL = "openai/gpt-oss-120b"     # the production rewriter: what the student learns to copy
STUDENT_BASE = os.getenv("STUDENT_BASE", "Qwen/Qwen2.5-0.5B-Instruct")


# ---------- files ----------
def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:   # empty, or a line another process is still writing: skip it
                pass
    return rows


def append_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ---------- Groq ----------
class DailyLimit(Exception):
    """Groq's free tier allows a fixed number of tokens and requests per model per day."""


class BadJSON(Exception):
    """With json_mode on, Groq refuses (400 json_validate_failed) when the model writes invalid JSON."""


def parse_json(text):
    """The JSON object in a model's answer, also when it is wrapped in prose or ```json fences."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise BadJSON("no JSON object in the answer")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise BadJSON(str(error)) from error


def groq_call(model, system, user, json_mode=False, retries=6, **extra):
    """One chat completion. Waits on the per-minute limit; raises DailyLimit when the daily one is used up.
    Returns (text, tokens used)."""
    body = {"model": model, "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **extra}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    for attempt in range(retries):
        response = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {groq_api_key()}"}, json=body, timeout=90)
        if response.status_code == 429:
            message = response.text.lower()
            if "per day" in message:                     # e.g. "tokens per day (TPD): Limit 200000"
                raise DailyLimit(response.text[:300])
            wait = float(response.headers.get("retry-after", 10 * (attempt + 1)))
            time.sleep(min(wait, 60))
            continue
        if response.status_code == 400 and "json_validate_failed" in response.text:
            raise BadJSON(response.text[:200])
        if not response.ok:
            raise RuntimeError(f"Groq error {response.status_code}: {response.text[:300]}")
        data = response.json()
        return data["choices"][0]["message"]["content"] or "", data.get("usage", {}).get("total_tokens", 0)
    raise RuntimeError("Groq kept answering 429 (too many requests)")


def pause_for(tokens, per_minute=7000):
    """Stay under the free tier's 8,000 tokens per minute (with a margin)."""
    time.sleep(max(2.0, 60.0 * tokens / per_minute))


# ---------- chat format ----------
# Context distillation: the student can learn the task from examples instead of reading the ~250-token
# production prompt every time. A one-line instruction makes training and inference several times shorter.
SHORT_PROMPT = "Rewrite the student's Erasmus+ question as one English search query."


def messages(question, answer=None, prompt="full"):
    """The chat for one question. prompt="full": the production rewrite prompt (what the teacher and the
    untrained models get); prompt="short": one line, for a student that learned the task from examples."""
    if prompt not in ("full", "short"):
        raise ValueError(f"prompt must be 'full' or 'short', not {prompt!r}")
    system = REWRITE_PROMPT if prompt == "full" else SHORT_PROMPT
    rows = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    if answer is not None:
        rows.append({"role": "assistant", "content": answer})
    return rows


def dtype_arg(dtype):
    """from_pretrained's dtype keyword: `dtype` in new transformers, `torch_dtype` in old ones."""
    import transformers
    major, minor = (int(x) for x in transformers.__version__.split(".")[:2])
    return {"dtype": dtype} if (major, minor) >= (4, 56) else {"torch_dtype": dtype}


def chat_ids(tokenizer, rows, **kwargs):
    """Token ids of a chat as a plain list (transformers 4 returns a list, 5 returns a dict)."""
    out = tokenizer.apply_chat_template(rows, tokenize=True, return_dict=True, **kwargs)
    ids = out["input_ids"]
    return ids.tolist() if hasattr(ids, "tolist") else list(ids)


def target_from_raw(raw):
    """What the student learns to write: the teacher's first line, without quotes.
    rag.clean_rewrite then adds the same 'traineeship (internship)' rule to both models' outputs."""
    lines = raw.strip().strip('"').splitlines()
    return lines[0].strip().strip('"') if lines else ""


def mask_prompt(full_ids, prompt_len):
    """Labels for training: -100 (ignored by the loss) on the prompt, the real ids on the answer.
    The model is trained only to write the rewrite, not to repeat the question."""
    return [-100] * prompt_len + list(full_ids[prompt_len:])


# ---------- leakage and split ----------
def eval_questions(answerable_only=True):
    q = pd.read_csv(ROOT / "eval" / "questions.csv")
    return q[q["type"] != "none"] if answerable_only else q


def eval_pages():
    """(source, page) pairs that the evaluation questions are about: no training question comes from them."""
    pages = set()
    for p in eval_questions(answerable_only=False)["pages"].dropna():
        pages |= set(parse_pages(p))
    return pages


def too_similar(questions, references, embed, threshold=0.85):
    """For each question, True if it is nearly the same as one of the references (cosine >= threshold).
    `embed` turns a list of texts into an array of vectors. Used to keep eval questions out of training."""
    if not questions or not references:
        return [False] * len(questions)
    a = np.asarray(embed(questions), dtype=np.float32)
    b = np.asarray(embed(references), dtype=np.float32)
    a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9
    b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9
    return list((a @ b.T).max(axis=1) >= threshold)


def split_id(rows):
    """A short fingerprint of a set of questions. train_lora.py stores the dev set's, so the evaluation can
    tell whether an adapter's dev set is the current one (a re-split can move dev questions into training)."""
    import hashlib
    return hashlib.sha1("\n".join(sorted(r["question"] for r in rows)).encode("utf-8")).hexdigest()[:12]


def group_split(rows, key="chunk", dev_share=0.1, seed=0):
    """Split by source chunk, not by question: the 3 questions of one passage go to the same side,
    so the dev set measures questions about passages the model has not seen in training."""
    groups = sorted({r[key] for r in rows})
    random.Random(seed).shuffle(groups)
    dev_groups = set(groups[: max(1, round(len(groups) * dev_share))])
    train = [r for r in rows if r[key] not in dev_groups]
    dev = [r for r in rows if r[key] in dev_groups]
    return train, dev
