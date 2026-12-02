# CLAUDE.md

Context for AI coding agents working in this repository. Read this before changing anything.

## What this project is

A bilingual (English/Turkish) retrieval-augmented question answering service over
Erasmus+ documents. It answers a question and cites the source page it used. When the
documents do not cover the question it says so, and any general advice it adds is
labelled as not coming from the sources.

Public demo: https://erasmus-assistant.streamlit.app

## Two ways it runs — keep both working

Any change must work in both configurations. Breaking the demo path is the easiest
mistake to make here, because it has no database.

| | `STORE=postgres` (default) | `STORE=memory` |
|---|---|---|
| Chunks | PostgreSQL + pgvector | `demo/chunks.json` + `demo/embeddings.npy` |
| Started with | `docker compose up` | Streamlit Cloud (`demo/app.py`) |
| Used for | local development | the public demo |

LLM backend is independent of the store: `LLM_BACKEND=ollama` (default, local) or
`groq` (hosted API).

## Module map

| File | Responsibility |
|---|---|
| `app.py` | FastAPI app. `/ask`, `/writing-feedback`, `/health`, `/`, `/exam.js`, `/kit.js`. Pydantic request/response models. `open_store()` picks the store from `STORE`. |
| `rag.py` | The generation half: prompt building, query rewriting, the LLM call (Ollama or Groq), structured JSON output, the not-found and fallback paths. |
| `retrieval.py` | The search half: `rrf_merge`, `BM25Index`, `rerank`, and `retrieve(..., method=...)`. |
| `chunking.py` | PDF/OCR loading, boilerplate removal, `split_pages(pages, size=150, overlap=30)`. |
| `db.py` | `PgStore`, schema, `insert_chunks`, vector `search`, `keyword_search` (PostgreSQL full-text). |
| `memory_store.py` | `MemoryStore`: the no-database store used by the demo. |
| `ingest.py`, `build_index.py` | Build the index from `data/`. |
| `export_index.py` | Export the index to `demo/chunks.json` and `demo/embeddings.npy`. |
| `evaluate.py` | Retrieval evaluation: recall@k per method. |
| `eval_answers.py` | Runs the question set through the full pipeline and writes `eval/answers_*.csv`. |
| `judge.py` | The LLM judge. Scores **correctness** and **groundedness** separately. |
| `metrics.py` | `parse_pages`, `numbers`, `summarize_verdicts`. |
| `groq_models.py` | Groq model names. |
| `web/index.html` | The chat page and the mode switch (chat / exam / kit). |
| `web/exam.js` | The exam practice screen. Tested by `tests/test_exam.js`. |
| `web/kit.js` | The application kit: CV builder, email templates, steps. Browser only, sends nothing to the server. Tested by `tests/test_kit.js`. |
| `demo/app.py` | The Streamlit public demo. |
| `distill/` | LoRA distillation of the query rewriter: `make_questions` → `label_rewrites` → `prepare_split` → `train_lora` → `eval_rewriters`. Run as modules from the repo root (`python -m distill.train_lora`). |

## Constants that have reasons — do not "tidy" them

Each of these was chosen by measurement. Changing one without re-running
`evaluate.py` is a regression waiting to happen.

- `retrieval.py`: `RRF_K = 60` (the usual Reciprocal Rank Fusion default),
  `CANDIDATES = 20` (results each search contributes to the fusion).
- `retrieval.py`: `EMBEDDING_MODEL = "all-MiniLM-L6-v2"` — 384 dimensions and it reads
  **at most 256 tokens**. This is the whole reason chunks are 150 words rather than
  whole pages: a page is roughly 600 tokens, so page-level chunking silently threw
  away most of each page. Page-level recall@5 was 0.41; 150 words with 30 overlap is 0.59.
- `retrieval.py`: `RERANKER_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"` — small,
  English, runs on CPU.
- `rag.py`: `TOP_K = 5` — 5 chunks of ~200 tokens fits comfortably in a 4096 context.
- `rag.py`: `DEFAULT_MODELS["ollama"] = "qwen2.5:3b"` — chosen over `llama3.2:3b`
  **on the evaluation set**, not by preference.
- `judge.py`: `PAGE_CHARS = 2500` — keeps each judge call under the free-tier limit.
- `chunking.py`: `BOILERPLATE` strips letterhead text that otherwise matched every query.

## Measured baselines — do not regress these

recall@5 by retrieval method, on the answerable questions of the evaluation set:

| method | recall@1 | recall@5 |
|---|---|---|
| embedding only | 0.19 | 0.48 |
| BM25 (with stemming) | 0.32 | 0.61 |
| hybrid (RRF) | 0.19 | 0.68 |
| hybrid + cross-encoder reranker | 0.35 | 0.71 |

Generation: a 120B model through Groq did **not** cite the correct page more often than
a local 3B model (15/31 against 16/31). The bottleneck is retrieval, not the LLM. Do not
propose "use a bigger model" as a fix for a citation problem here — it was tested and
it did not help.

If a change moves any of these numbers, say so explicitly and show the new table.

## The evaluation set is the ground truth

`eval/questions.csv` has columns `id,question,answer,pages,type`. `pages` is
semicolon-separated `source:page`, e.g. `programme-guide-2027:80;programme-guide-2027:81`.
`type` is the task kind (`table`, `list`, `short`, Turkish, partial) so weakness per
task type stays visible instead of being averaged away. Three questions are
deliberately unanswerable and act as controls: the system must refuse them.

Rules:
- **Do not edit, reorder or regenerate `eval/questions.csv`** unless that is the explicit
  task. Everything measured here is relative to it.
- `eval/answers_*.csv` are generated outputs, one file per model. Do not hand-edit them.
- After any retrieval or chunking change, re-run `evaluate.py` and report the table.

## Hard rules

- **Never commit `data/`.** The Programme Guide is downloaded from the EU website and the
  IGU files belong to Istanbul Gelisim University. `.gitignore` already excludes it.
- **Never commit `.streamlit/secrets.toml`** or any API key, in code, tests or examples.
  Read keys from the environment (`groq_api_key()` in `rag.py`).
- **Never add IGU result lists or any document containing student names or student
  numbers.** Only guides are used. This is a privacy rule, not a preference.
- Dependencies live in **two** files: `requirements.txt` and `demo/requirements.txt`.
  Adding a package to one and not the other breaks the demo.
- **Never train on the evaluation questions.** `distill/` skips passages on eval pages and drops training
  questions with cosine >= 0.85 to any eval question. `eval/rewrites.csv` holds the teacher's rewrites
  of the eval questions: it is for evaluation only, never training data.
- `distill/requirements.txt` (peft, accelerate) is only for the experiment: do not add it to the demo.
  LoRA adapters (`distill/adapters/`) are not committed; they go to Hugging Face.
- `rag.clean_rewrite` is shared by the Groq rewriter and the distilled one. Change it only knowing that
  it changes both sides of the comparison.
- Changing chunking or the embedding model means `demo/chunks.json` and
  `demo/embeddings.npy` must be regenerated with `export_index.py`, or the demo serves a
  stale index.

## Local setup gotchas

- Postgres is published on **5433**, not 5432, because 5432 is taken by a local
  PostgreSQL install. `DB_URL` defaults to `postgresql://rag:rag@localhost:5433/rag`.
- Inside Docker the database host is `db`, and Ollama is reached at
  `host.docker.internal:11434` because it runs on the host for the GPU.
- The GPU here is 4 GB, so only small quantized models run locally.

## Tests

`.github/workflows/tests.yml` runs on every push and pull request, Python 3.12:

```
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt pytest
python -m pytest -q
node tests/test_exam.js
node tests/test_kit.js
```

`tests/test_distill.py` checks the leakage filter, the split by passage and the label mask.

All three must pass. `tests/` covers chunking, retrieval, metrics and the memory
store; `tests/test_exam.js` covers the exam screen's practice questions; `tests/test_kit.js` checks that every
template uses only known fields and is bilingual, and that the CV escapes HTML. The kit's example CV
is a made-up person: never put a real student's data in the code. Add a test
with any behaviour change.

## How to work in this repo

- Scope the task, state the plan, and name which files you will touch before editing.
- Run the tests and report the real output. Do not describe a test run that did not happen.
- Do not invent numbers. Every figure in the README is measured; if you cannot measure it,
  say so instead of estimating.
- Prefer a programmatic check over an LLM judgement wherever one is possible. The judge
  is itself a model and needs validating.
- If something here is out of date, say so in your reply rather than silently working
  around it.
