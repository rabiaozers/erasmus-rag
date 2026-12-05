"""Step 2b: fine-tune Qwen2.5-0.5B-Instruct with LoRA to rewrite questions like the 120B teacher.

LoRA freezes the 0.5B base weights and trains small low-rank matrices next to the attention and MLP
layers (8.8M parameters, about 2% of the 494M), so it fits on a 4 GB GPU. The loss is computed only on the
rewrite, not on the prompt (see common.mask_prompt). The adapter with the lowest dev loss is kept.
    python -m distill.train_lora                 (N_TRAIN=300 for a learning-curve run, EPOCHS=3)
"""
import json
import math
import os
import sys
import random
import time

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup

from distill.common import (ADAPTERS, DEV, STUDENT_BASE, TRAIN, chat_ids, dtype_arg, mask_prompt, messages,
                            read_jsonl, split_id)

EPOCHS = int(os.getenv("EPOCHS", "3"))
# Not "PROMPT": on Windows that variable always exists (the cmd prompt, "$P$G").
PROMPT = os.getenv("DISTILL_PROMPT", "short")        # "short" (context distillation) or "full" (production prompt)
if PROMPT not in ("short", "full"):
    sys.exit(f"DISTILL_PROMPT must be 'short' or 'full', not {PROMPT!r}")
N_TRAIN = int(os.getenv("N_TRAIN", "0"))            # 0 = all training examples
LR = float(os.getenv("LR", "2e-4"))
BATCH, ACCUM = 4, 4                                  # 16 examples per optimizer step
MAX_ANSWER = 96                                      # tokens kept after the prompt (a rewrite is ~20-40)
LORA = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])


def encode(tokenizer, row):
    """Token ids of the full chat and labels that ignore everything before the answer."""
    prompt = chat_ids(tokenizer, messages(row["question"], prompt=PROMPT), add_generation_prompt=True)
    full = chat_ids(tokenizer, messages(row["question"], row["target"], prompt=PROMPT))
    assert full[:len(prompt)] == prompt, "the chat template changed the prompt part"
    full = full[:len(prompt) + MAX_ANSWER]                # never cut the prompt, only a runaway answer
    return {"input_ids": full, "labels": mask_prompt(full, len(prompt))}


def batches(examples, pad_id, shuffle):
    order = list(range(len(examples)))
    if shuffle:
        random.shuffle(order)
    for start in range(0, len(order), BATCH):
        chunk = [examples[i] for i in order[start:start + BATCH]]
        width = max(len(e["input_ids"]) for e in chunk)
        ids = torch.full((len(chunk), width), pad_id)
        labels = torch.full((len(chunk), width), -100)
        mask = torch.zeros((len(chunk), width), dtype=torch.long)
        for row, e in enumerate(chunk):
            n = len(e["input_ids"])
            ids[row, :n] = torch.tensor(e["input_ids"])
            labels[row, :n] = torch.tensor(e["labels"])
            mask[row, :n] = 1
        yield ids, labels, mask


@torch.no_grad()
def dev_loss(model, examples, pad_id, device):
    model.eval()
    total, count = 0.0, 0
    for ids, labels, mask in batches(examples, pad_id, shuffle=False):
        with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
            loss = model(input_ids=ids.to(device), attention_mask=mask.to(device), labels=labels.to(device)).loss
        total += loss.item() * len(ids)
        count += len(ids)
    model.train()
    return total / count


if __name__ == "__main__":
    random.seed(0)
    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("No CUDA GPU found: this PyTorch is the CPU build, or the NVIDIA driver is missing.")
        print("Training on the CPU takes hours. Install the CUDA build first (distill-0-gpu.bat),")
        print("or set ALLOW_CPU=1 to train on the CPU anyway.")
        if os.getenv("ALLOW_CPU") != "1":
            raise SystemExit(1)
    else:
        print("GPU:", torch.cuda.get_device_name(0))

    train_rows, dev_rows = read_jsonl(TRAIN), read_jsonl(DEV)
    if N_TRAIN:
        train_rows = random.Random(0).sample(train_rows, min(N_TRAIN, len(train_rows)))
    name = f"qwen0.5b-rewriter-{PROMPT}-{len(train_rows)}"
    print(f"train {len(train_rows)}, dev {len(dev_rows)}, epochs {EPOCHS} -> {name}")
    if (ADAPTERS / name / "train_log.json").exists() and os.getenv("FORCE") != "1":
        print("  already trained (train_log.json exists), skipping. FORCE=1 to train again.")
        sys.exit(0)

    tokenizer = AutoTokenizer.from_pretrained(STUDENT_BASE)
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    train = [encode(tokenizer, r) for r in train_rows]
    dev = [encode(tokenizer, r) for r in dev_rows]

    # The frozen base in fp16 on the GPU (1 GB, faster on a GTX 1650, which has no bfloat16); the LoRA
    # weights stay fp32 and the loss is scaled (GradScaler). Gradient checkpointing (slower, less memory)
    # is only needed for the long production prompt.
    base_dtype = torch.float16 if device == "cuda" else torch.float32
    model = AutoModelForCausalLM.from_pretrained(STUDENT_BASE, **dtype_arg(base_dtype)).to(device)
    if PROMPT == "full":
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    model = get_peft_model(model, LORA)
    for p in model.parameters():                     # trainable LoRA weights in fp32, whatever the base dtype
        if p.requires_grad:
            p.data = p.data.float()
    model.print_trainable_parameters()

    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=0.0)
    steps = EPOCHS * math.ceil(len(train) / (BATCH * ACCUM))
    scheduler = get_cosine_schedule_with_warmup(optimizer, max(1, steps // 20), steps)
    scaler = (torch.amp.GradScaler("cuda", enabled=device == "cuda") if hasattr(torch.amp, "GradScaler")
              else torch.cuda.amp.GradScaler(enabled=device == "cuda"))

    log = {"name": name, "base": STUDENT_BASE, "prompt": PROMPT, "train": len(train), "dev": len(dev),
           "dev_id": split_id(dev_rows),
           "epochs": EPOCHS, "lr": LR, "prompt_tokens": len(chat_ids(tokenizer, messages("?", prompt=PROMPT))),
           "lora": {"r": LORA.r, "alpha": LORA.lora_alpha}, "dev_loss": [dev_loss(model, dev, pad_id, device)]}
    print(f"dev loss before training: {log['dev_loss'][0]:.3f}")
    best, start = log["dev_loss"][0], time.time()
    model.train()
    for epoch in range(1, EPOCHS + 1):
        running, seen = 0.0, 0
        for step, (ids, labels, mask) in enumerate(batches(train, pad_id, shuffle=True), start=1):
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
                loss = model(input_ids=ids.to(device), attention_mask=mask.to(device), labels=labels.to(device)).loss
            scaler.scale(loss / ACCUM).backward()
            if step % ACCUM == 0:
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad()
                scheduler.step()
            running += loss.item() * len(ids)
            seen += len(ids)
        loss_dev = dev_loss(model, dev, pad_id, device)
        log["dev_loss"].append(loss_dev)
        print(f"epoch {epoch}: train loss {running / seen:.3f}, dev loss {loss_dev:.3f}, {time.time() - start:.0f} s")
        if loss_dev < best:
            best = loss_dev
            model.save_pretrained(ADAPTERS / name)
            tokenizer.save_pretrained(ADAPTERS / name)
            print(f"  saved the adapter (best dev loss so far) -> {ADAPTERS / name}")

    log["minutes"] = round((time.time() - start) / 60, 1)
    log["gpu"] = torch.cuda.get_device_name(0) if device == "cuda" else "cpu"
    (ADAPTERS / name).mkdir(parents=True, exist_ok=True)
    with open(ADAPTERS / name / "train_log.json", "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)
    print(f"done in {log['minutes']} min, best dev loss {best:.3f}")
