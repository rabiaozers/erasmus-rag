"""The question rewriters compared in the experiment. Each one is a function question -> search query,
cleaned with the same rule as production (rag.clean_rewrite).

    none              no rewriting: search with the question as it is
    teacher           gpt-oss-120b on Groq (production); read from eval/rewrites.csv when it is there
    ollama:<model>    a local model through Ollama, with the production prompt, no fine-tuning
    hf:<model>        a Hugging Face model with the production prompt, no fine-tuning (e.g. the 0.5B base)
    lora:<adapter>    the base model + a LoRA adapter from distill/adapters/
"""
import json
import os

import pandas as pd
import requests

from distill.common import ADAPTERS, ROOT, STUDENT_BASE, chat_ids, dtype_arg, messages
from rag import REWRITE_PROMPT, clean_rewrite

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


def teacher_rewriter():
    cached = {}
    path = ROOT / "eval" / "rewrites.csv"
    if path.exists():
        cached = dict(zip(*[pd.read_csv(path)[c] for c in ("question", "rewritten")]))

    def rewrite(question):
        if question not in cached:                  # not in the file yet: ask Groq (production settings)
            from distill.common import TEACHER_MODEL, groq_call
            raw, _ = groq_call(TEACHER_MODEL, REWRITE_PROMPT, question)
            cached[question] = clean_rewrite(question, raw)
        return cached[question]
    return rewrite


def ollama_rewriter(model):
    def rewrite(question):
        body = {"model": model, "stream": False, "options": {"temperature": 0},
                "messages": [{"role": "system", "content": REWRITE_PROMPT}, {"role": "user", "content": question}]}
        response = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=120)
        response.raise_for_status()
        return clean_rewrite(question, response.json()["message"]["content"])
    return rewrite


def unload_ollama(model):
    """Ask Ollama to drop the model from (GPU) memory now instead of after its 5-minute keep-alive."""
    try:
        requests.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=30)
    except requests.RequestException:
        pass


def hf_rewriter(base=STUDENT_BASE, adapter=None, prompt="full"):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(base)
    model = AutoModelForCausalLM.from_pretrained(base, **dtype_arg(torch.float16 if device == "cuda" else torch.float32))
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter).merge_and_unload()   # merged: as fast as the base model
    model.to(device).eval()

    @torch.no_grad()
    def rewrite(question):
        ids = torch.tensor([chat_ids(tokenizer, messages(question, prompt=prompt), add_generation_prompt=True)], device=device)
        out = model.generate(ids, max_new_tokens=64, do_sample=False, pad_token_id=tokenizer.eos_token_id)
        return clean_rewrite(question, tokenizer.decode(out[0, ids.shape[1]:], skip_special_tokens=True))
    return rewrite


def make_rewriter(name):
    if name == "none":
        return None
    if name == "teacher":
        return teacher_rewriter()
    if name.startswith("ollama:"):
        return ollama_rewriter(name.split(":", 1)[1])
    if name.startswith("hf:"):
        return hf_rewriter(name.split(":", 1)[1])
    if name.startswith("lora:"):
        adapter = name.split(":", 1)[1]
        path = ADAPTERS / adapter if (ADAPTERS / adapter).exists() else adapter
        log = path / "train_log.json"
        info = json.load(open(log)) if os.path.exists(log) else {}
        # the adapter is used with the prompt it was trained with (old adapters: the full one)
        prompt = info.get("prompt", "full")
        if prompt not in ("full", "short"):
            # one early run read the Windows PROMPT variable ("$P$G"); messages() then used the short prompt
            prompt = "short"
        return hf_rewriter(info.get("base", STUDENT_BASE), str(path), prompt)
    raise ValueError(f"unknown rewriter {name}")
