# IGU Erasmus Advisor: an Erasmus+ assistant (RAG)

An unofficial Erasmus+ assistant for students of my university, Istanbul Gelişim University (IGU). Ask about IGU's Erasmus language exam, the selection score, the minimum GPA, grants, or anything else in the Erasmus+ programme, in English or Turkish, even in a few words ("visa help?"), and get short answers **with page citations**. Every university runs its own selection (its own exam, score formula and deadlines), so the assistant answers from IGU's own public guides as well as the whole EU Programme Guide. When the documents do not cover a question, it says so and gives a short general tip, clearly labelled as not coming from the documents.

| Source | What it covers | Size |
|---|---|---|
| Erasmus+ Programme Guide 2027 (EU) | rules, grant ranges, durations, eligibility | 466 pages |
| Istanbul Gelişim University (IGU) step-by-step guide | what the student has to do before, during and after the traineeship | 9 pages |
| IGU orientation slides | grant amounts, documents, deadlines (slides are images, read with OCR) | 20 slides |
| IGU 2026 study mobility guide | application dates, language exam, selection score, who cannot apply, grants | 13 pages |
| IGU 2026 traineeship mobility guide | the same for traineeships, plus traineeship rules (who finds the company, acceptance letter bonus) | 12 pages |
| Application portal guide (translated by IGU) | how to fill in the national online application | 17 pages |
| IGU Erasmus exam subjects (2019) | what each part of IGU's English exam tests | 2 pages |

The IGU guides are for the 2026 project year, so the source labels on the page show the year; they have to be replaced when IGU publishes the next call. Only guides are used: result lists, which contain names and student numbers, are never added.
**Exam practice:** the page also has a "study for the exam" screen for IGU's Erasmus English exam: what IGU's guides say about the exam (with pages) and how its format changed over the years, a study checklist, a 20-question practice test in the question types of IGU's sample exam (two-blank tense questions, a reading passage, the irrelevant sentence, same meaning, completing a paragraph) with an explanation in English and Turkish after every question, and a writing task with a word counter and feedback from the LLM (a rough CEFR level and concrete corrections, clearly labelled as not a grade). The 50 practice questions are my own; they are not IGU's questions.

**Application kit:** a third screen helps with the application itself: a CV builder with a live one-page preview (saved as PDF through the browser's print dialog), eight templates for a traineeship application (the first email to a professor or company, a follow-up, asking for the Letter of Acceptance, a draft letter for the host, a motivation letter, asking the host for signatures, an email to IGU's Erasmus office in Turkish, and a thank-you with a reference request), filled in from the student's details, and a checklist of the steps with IGU's rules and pages. The templates follow the steps of my own Erasmus+ traineeship application. Everything stays in the browser; nothing on this screen is sent to the server.

**Live demo:** [erasmus-assistant.streamlit.app](https://erasmus-assistant.streamlit.app) (a chat page I designed in pastel pixel-art style, from Istanbul to Europe: the Maiden's Tower, the Bosphorus Bridge and Galata next to the Colosseum and the Eiffel Tower; the free server sleeps when idle, so the first visit takes a minute)

<!-- demo GIF: ![demo](demo.gif) -->

Locally everything runs on a laptop: PostgreSQL + pgvector in Docker and a 3B-parameter LLM with Ollama on a 4 GB GPU. The public demo runs on Streamlit Community Cloud: it keeps the chunks in memory and uses a 120B model through Groq's free API.

```mermaid
flowchart LR
    Q[Question<br/>EN or TR] --> W[LLM rewrites it as a<br/>full English search query]
    W --> E[Embedding search<br/>pgvector]
    W --> B[BM25 keyword search]
    E --> R[RRF fusion<br/>20 candidates]
    B --> R
    R --> X[Cross-encoder reranker<br/>top 5]
    X --> L[LLM, structured JSON<br/>answer + citations + found]
    L -->|found| A[Answer + cited pages]
    L -->|not found| G[Labelled general tip<br/>'not from the documents']
```

## Example

```
POST /ask  {"question": "How much monthly grant does IGU pay for a traineeship in Italy?"}

{"found": true, "answer": "750 EUR",
 "sources": [{"source": "igu-slides", "page": 15}], ...}

POST /ask  {"question": "Can I have a relationship during Erasmus?"}

{"found": false, "answer_type": "general",
 "answer": "Erasmus+ has no rules about your personal life...", "sources": []}
   -> shown in a yellow bubble: "not from the documents, please check with your Erasmus office"

POST /ask  {"question": "vize yardımı?", "lang": "tr"}

{"found": true, "search_query": "What help do Erasmus+ participants get with their visa application?",
 "answer": "Vize başvurusu öğrencinin sorumluluğundadır; İGÜ ofisi ... sponsorluk mektubu hazırlar.",
 "sources": [{"source": "igu-steps", "page": 3}], ...}
```

## How I worked

**1. Evaluation set first.** Before building anything, I wrote 34 questions (most of them things I wanted to know before my own traineeship) and looked up the correct page for each in the source PDFs ([eval/questions.csv](eval/questions.csv)). 31 have an answer; 3 are not covered by the documents and the system should say so. Later I added 7 short questions the way people really type them ("can i go to italy") and 5 Turkish questions, for 46 in total. The tables in steps 2 and 3 use the first 34; step 4 uses all 46.

**2. Retrieval: measured, diagnosed, improved.** `recall@k` = the share of questions where a correct page is among the top-k chunks.

Chunking (first 22 questions, Programme Guide only):

| Chunks | recall@1 | recall@3 | recall@5 |
|---|---|---|---|
| one chunk per page | 0.23 | 0.36 | 0.41 |
| 150 words, 30-word overlap | 0.27 | 0.50 | 0.59 |

Most misses with page-level chunks were the *neighbouring* page: the embedding model (all-MiniLM-L6-v2) only reads the first 256 tokens of a ~600-token page, and one vector for a page full of different topics matches none of them well.

Search method (final set, 31 answerable questions, 3 sources):

| Method | recall@1 | recall@3 | recall@5 |
|---|---|---|---|
| embedding (pgvector) | 0.19 | 0.39 | 0.48 |
| BM25 (with stemming) | 0.32 | 0.45 | 0.61 |
| hybrid: embedding + BM25 with Reciprocal Rank Fusion | 0.19 | 0.58 | 0.68 |
| **hybrid + cross-encoder reranker** | **0.35** | **0.68** | **0.71** |

What I learned along the way:
- PostgreSQL's `ts_rank` has no IDF, so "Erasmus" (on every page) outweighed "visa" (the actual topic). BM25 fixed this, but only after adding stemming and stop words: without them BM25 alone scored 0.27.
- The embedding search almost never found the small IGU documents (2 of 9 questions): the 466-page guide has glossary pages about "grant agreements" and "bank accounts" that look similar in meaning. Keyword search finds the specific words (Ziraat, orientation), so hybrid search helps most here.
- RRF combines ranks instead of scores, so it needs no weight to tune. With only 31 questions, tuning a weight on the evaluation set would have overfitted it.
- The reranker almost doubled recall@1 (0.19 → 0.35); it re-orders the 20 hybrid candidates by reading question and chunk together.

**3. Generation.** The LLM gets the top 5 chunks as numbered passages and must return JSON with a Pydantic schema (`answer`, `citations`, `found`); citation numbers are mapped back to source and page in code. Results on all 34 questions ([eval/](eval/)):

| | llama3.2:3b (local) | qwen2.5:3b (local, chosen) | gpt-oss-120b (Groq API) |
|---|---|---|---|
| says "not found" for the 3 uncovered questions | 3/3 | 3/3 | 3/3 |
| cites a correct page (31 answerable) | 15/31 | 16/31 | 15/31 |
| all key numbers of the expected answer present | 6/20 | 7/20 | 8/20 |
| time per answer | 9.6 s (GTX 1650) | 8.7 s (GTX 1650) | ~2.5 s |

**A 40x larger model did not cite the right page more often.** This was the most useful result of the project: the limit is retrieval, not the LLM. With recall@5 = 0.71, about 9 of 31 questions never get the right page, and on those every model either says "not found" or answers from a wrong passage. For example, all three models answered the application-deadline question with another programme's date (11 instead of 18 February), and the grant question with the Erasmus Mundus scholarship (1,400 EUR), because those were the passages they were given. The 120B model writes more complete answers (it lists all four return documents, and it even corrected an extraction typo, "Zraat" to "Ziraat"), which the strict key-number check only partly rewards.

For the local setup I kept Qwen: same quality as Llama, a bit faster, and identical answers when run twice at temperature 0. The public demo uses gpt-oss-120b through Groq's free tier, because the free demo server has no GPU.

Two fixes came from reading the answers, not from the metrics:
- Sometimes the flag and the text disagreed (`found: true` with the answer "no answer found"). I moved `found` to the end of the schema, so the model writes the answer before deciding, and the code now trusts the text when it says "not found".
- When the model said "not found" it sometimes still wrote a misleading explanation, so the code replaces the text with a fixed message.

**4. Real users type short questions, sometimes in Turkish.** Testing the live demo, "can i go to italy" got "not found", although Italy is listed on page 80. A three-word question is a poor search query. So before searching, the LLM rewrites the question as a full English query ("Is Italy an eligible destination country for an Erasmus+ mobility?"); both versions are searched and fused with RRF, and the reranker reads the rewritten one. The same step translates Turkish questions, so Turkish works without a second model or index, and the answer is written in the language of the question.

<!-- RESULTS_REWRITE -->

**5. Not found: say it, then help.** If the documents do not answer, the system first says so and then gives a 2-3 sentence general tip in a separate, clearly labelled yellow bubble. The tip may not invent amounts, dates or rules; for those it sends the student to their Erasmus office. The system can guess, but it always says when it is guessing.

**6. An auditor for the answers.** "Cites a correct page" says nothing about whether the answer itself is right. So a second LLM grades every answer without knowing how it was produced ([judge.py](judge.py)). It sees the question, my reference answer, the system's answer and the text of the cited pages, and gives two verdicts: **correctness** (correct / partial / incorrect, against the reference) and **groundedness** (do the cited pages really contain what the answer says?). The two differ: an answer can be right but not supported by the page it cites (the model knew it anyway), or supported by its page and still wrong (the wrong page was retrieved, like the 11 vs 18 February deadline). Questions the documents do not cover, and answers where the system said "not found", are scored by rules, without the judge.

<!-- RESULTS_JUDGE -->

**7. Making it IGU's assistant.** Erasmus selection differs from school to school, so I added IGU's public 2026 guides for study and traineeship mobility (English versions) and 11 IGU questions to the evaluation set (exam date, passing score, score formula, minimum GPA, who finds the company, acceptance letter bonus, ...). Two changes came with them:

- The repeated letterhead on every page (address, phone, e-mail) is removed before chunking ([chunking.py](chunking.py)); otherwise every IGU chunk starts with the same 30 words and they all look alike to the search.
- The reranker now keeps **one chunk per page**. The study and traineeship guides share whole paragraphs, so the top 5 was often the same page twice and the same rule from both guides, pushing the EU guide out.

Retrieval with the reranker (no query rewriting, measured on the demo index):

| | IGU questions (11) | earlier questions (43) |
|---|---|---|
| old index, old reranker | - | 0.60 |
| old index, one chunk per page | - | 0.63 |
| **with the IGU guides, one chunk per page** | **0.82** | 0.58 |

All 9 English IGU questions find the right page; the 2 Turkish ones need the rewriting step, which translates them on the live site. The cost: two general questions ("How much is the Erasmus+ grant for studies?", "How many days can I stay on Erasmus?") now get IGU pages about IGU's grants and durations instead of the EU guide's ranges. For an IGU student that is often the more useful answer, but it is not the page my reference expects, so I count it as a miss. The LLM is told which passages are IGU's own rules, so it says when a rule is IGU's.
The judge (gpt-oss-120b) also grades its own model's answers and may be too kind to itself, so I checked a sample of its verdicts by hand.

## Distilling the query rewriter with LoRA (in progress)

Every question is first rewritten into a full English search query by gpt-oss-120b on Groq. That is the
step that makes short and Turkish questions work, and it is also the pipeline's only dependency on a
large hosted model. The experiment in [`distill/`](distill/): can a 0.5B model, fine-tuned with LoRA on
the 120B model's rewrites, do this job on my 4 GB GPU without losing retrieval quality?

1. **Training questions** ([make_questions.py](distill/make_questions.py)): gpt-oss-20b writes 3 questions
   per passage, the way students type them (casual Turkish, a short English query, a full question).
   Passages on pages that the evaluation set asks about are skipped.
2. **Teacher labels** ([label_rewrites.py](distill/label_rewrites.py)): gpt-oss-120b rewrites each question
   with exactly the production prompt and settings. The free tier allows about 200K tokens a day for this
   model, so labelling takes a few days; the script continues where it stopped.
3. **Clean and split** ([prepare_split.py](distill/prepare_split.py)): questions nearly identical to an
   evaluation question (cosine >= 0.85) are dropped, and the split is by passage, so dev questions come
   from passages the model never saw.
4. **LoRA fine-tuning** ([train_lora.py](distill/train_lora.py)): Qwen2.5-0.5B-Instruct, r=16 on all
   attention and MLP projections, loss only on the rewrite, best adapter by dev loss.
5. **Evaluation** ([eval_rewriters.py](distill/eval_rewriters.py)): the comparison that matters is retrieval,
   not text similarity. Each rewriter (none, the 120B teacher, qwen2.5:3b through Ollama without
   fine-tuning, the 0.5B base, the LoRA models) rewrites the evaluation questions, and recall@1/@5 is
   measured with the production search, plus the time per question.

<!-- RESULTS_DISTILL -->

## Known weaknesses

- **Retrieval caps everything.** recall@5 is 0.71, so for about 9 of 31 questions the right page never reaches the LLM. Questions whose answer is spread over several pages (how the grant is calculated) or sits in a table (travel distance bands) are the hardest.
- **A 3B model misreads tables and mixes up programmes**, e.g. it answered "up to 24 months" for a study period (correct: 2-12 months). A larger model would help but does not fit in 4 GB of VRAM.
- **Text extraction noise:** the IGU slides are images, and tesseract misread some numbers in the travel table. The IGU step-by-step PDF loses some letters on extraction ("Zraat", "vsa" instead of "Ziraat", "visa"), which also hurts keyword search for those words.
- **Rules change every year:** the IGU guides are for the 2026 project year. The page shows the year in every source label and tells students to check with IGU's Erasmus office.
- **Small evaluation set:** with 31 questions one question is 3 percentage points, so small differences are not significant.
- The key-number check is strict (every number of the expected answer must appear) and some correct but shorter answers fail it; I also read the answers by hand.

## How to run

Requirements: Docker Desktop, [Ollama](https://ollama.com), Python 3.12+.

```bash
# 1. Documents (not in the repository)
#    data/programme-guide.pdf       from https://erasmus-plus.ec.europa.eu/programme-guide/erasmusplus-programme-guide
#    data/igu-application-steps.pdf and data/igu-documents-ocr.json  (IGU documents, available to IGU students)
#    data/igu-2026-study-guide.pdf, data/igu-2026-internship-guide.pdf, data/igu-application-portal-guide.pdf
#                                    (IGU's public 2026 Erasmus+ guides, linked from udio-k.gelisim.edu.tr)

# 2. Database and LLM
docker compose up -d db
ollama pull qwen2.5:3b

# 3. Index the documents and evaluate
pip install -r requirements.txt
python ingest.py            # ~2 min on CPU: 1,861 chunks into pgvector
python evaluate.py          # retrieval recall@k for every method
#   STORE=memory METHODS=hybrid,rerank python evaluate.py   -> same, on the demo index (no database, no LLM)
#   python build_index.py   -> rebuild the demo index straight from data/, without PostgreSQL
python eval_answers.py      # answers to all 34 questions -> eval/answers_<model>.csv

# 4. Chat page at http://localhost:8000 (API docs at /docs)
uvicorn app:app
#    or everything in Docker (Ollama stays on the host for the GPU):
docker compose up --build
```

## Files

| File | What it does |
|---|---|
| `chunking.py` | reads the PDFs / OCR text and splits pages into 150-word chunks with page numbers |
| `ingest.py` | embeds every chunk and stores it in PostgreSQL |
| `db.py` | table schema, pgvector search, PostgreSQL full-text search |
| `retrieval.py` | BM25, Reciprocal Rank Fusion, reranker |
| `rag.py` | prompt, Ollama call with a JSON schema, citations |
| `app.py` | FastAPI: chat page at `/`, `POST /ask`, `POST /writing-feedback`, `GET /health` |
| `web/index.html` | the chat page: HTML, CSS and JavaScript, English and Turkish, with pixel-art sprites (landmarks, flags) drawn in code |
| `web/exam.js` | the exam practice screen: exam info, study checklist, practice test (question pool), writing task |
| `web/kit.js` | the application kit: CV builder, application email templates, steps |
| `memory_store.py`, `export_index.py`, `build_index.py` | the demo keeps chunks and embeddings in memory instead of PostgreSQL |
| `demo/app.py` | the public demo on Streamlit Community Cloud: the same chat page runs as a Streamlit component, Python answers with the same retrieval code, the LLM runs on Groq |
| `evaluate.py`, `eval_answers.py`, `metrics.py` | retrieval and answer evaluation |
| `judge.py` | the auditor: an LLM grades answer correctness and groundedness |
| `eval/questions.csv` | 59 questions with answers and correct pages (types: easy, number, table, list, partial, none, short, turkish, igu) |
| `distill/` | the LoRA distillation experiment for the query rewriter (questions, teacher labels, training, evaluation) |
| `tests/` | unit tests (chunking, RRF, tokenizer, metrics) a check of every practice question (`node tests/test_exam.js`) and of the application kit (`node tests/test_kit.js`), run by GitHub Actions |

The IGU documents belong to Istanbul Gelişim University's International Exchange and Cooperation Office and are not included in this repository. This is a student project, not an official IGU or European Commission service.
