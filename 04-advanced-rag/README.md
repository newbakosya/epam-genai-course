# QA Knowledge Assistant: Advanced RAG (Module 4)

Module 4 practical task: improve the RAG system from Module 3 (folder `03-rag`) and prove the improvement with measurements.

**Full report:** [REPORT.md](REPORT.md)

**Demo video:** (https://www.loom.com/share/78578dacb29a4847a71c39178227fe0b)

## What I did

1. Defined the metrics: hit@4 (main), MRR, hit@1, recall@12 before the filter, and the rejection of out-of-scope questions as a guard.
2. Built an automated test (`eval_suite.py` and `make_report.py`) with two question sets: the English control set from Module 3 and a new hard set with Russian questions and short keyword queries.
3. Measured the baseline. The English set works well (hit@4 92%), but Russian questions get hit@4 3%, because the embedding model and the re-ranker know only English.
4. Added a query rewrite step: before the search, the LLM turns a Russian, mixed or very short query into a clear English search query. Rewrites are cached, so the measurements are repeatable.
5. Measured again and generated the report.

## Result

| | Before | After |
|---|---|---|
| hit@4 on the hard set (46 questions, main metric) | 20% | 100% |
| hit@1 on the hard set | 17% | 93% |
| MRR on the hard set | 0.18 | 0.97 |
| English control set (hit@1 / hit@4 / MRR) | 75% / 92% / 0.83 | no change |
| Out-of-scope questions rejected | 7 of 7 | 6 of 7 |

One out-of-scope question (about Kubernetes) is not rejected any more after the change. The reason is explained in the report.

## How to run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your Gemini API key into .env

# terminal 1: vector database
chroma run --path chroma_data --port 8000

# terminal 2
python ingest.py                          # build the vector index
python eval_suite.py baseline             # measure the Module 3 pipeline
python eval_suite.py improved --rewrite   # measure with the rewrite step
python make_report.py                     # update the results in REPORT.md
```

## Files

| File | What it does |
|---|---|
| `rag.py` | RAG pipeline from Module 3 plus the rewrite step (`rewrite_query=True`) |
| `eval_suite.py` | Runs both question sets, calculates metrics by question type, saves `results/<label>.json` |
| `make_report.py` | Builds the result tables and puts them into `REPORT.md` |
| `eval_questions.json` | Control set: 24 English questions and 3 out-of-scope questions |
| `eval_questions_ru.json` | Hard set: 32 Russian questions, 14 keyword queries and 4 out-of-scope questions |
| `rewrite_cache.json` | Saved rewrites of queries |
| `results/` | Measurements: `baseline.json`, `improved.json`, `measurements.md` |
| `REPORT.md` | Kick-off report, enhancement description and results |
| `embeddings.py`, `llm_client.py`, `ingest.py`, `eval.py` | Unchanged from Module 3 |
| `data/` | The 32 knowledge base notes |