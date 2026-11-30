# QA Knowledge Assistant (RAG)

Module 3 practical task: a RAG-based AI tool. It answers questions about software testing using only my own QA knowledge base and shows the sources for every answer.

**Demo video:** https://www.loom.com/share/8b36118dd06e422291bbf24112e520eb

## Main idea

I work as a QA engineer. Testers often need a quick, practical reminder: how to design boundary tests, what goes into a good bug report, how to test duplicate payments or webhooks. A general chatbot answers these questions, but it can mix in wrong details and you can't see where an answer came from.

This assistant answers only from a curated set of QA notes. Every fact in the answer has a source id, and the UI shows the exact chunks that were used. If the knowledge base has nothing relevant, it says so instead of guessing.

## How it works

```mermaid
flowchart LR
    Q[User question] --> E1[Embedding model<br>all-MiniLM-L6-v2]
    E1 --> V[(ChromaDB<br>vector search)]
    V -->|12 candidates| R[Cross-encoder<br>re-ranking]
    R -->|top 4 chunks| P[Prompt: question + context]
    P --> L[LLM<br>Gemini]
    L --> A[Answer with source ids]
    D[data/*.md notes] --> C[Chunking by section] --> E2[Embedding model] --> V
```

**Indexing (once):** notes from `data/` are split into chunks, every chunk is turned into a vector and stored in ChromaDB with metadata.

**Answering (every question):**
1. The question is converted into a vector with the same embedding model.
2. ChromaDB returns the 12 closest chunks by cosine distance. Chunks with distance above 0.75 are dropped as noise.
3. A cross-encoder re-ranks the candidates and keeps the best 4.
4. The original question and the 4 chunks go to the LLM in one prompt. The system prompt allows answering only from the context and asks for a source id after each fact.
5. If no chunk passes the distance threshold, the LLM is not called at all and the user gets "I don't have this in my knowledge base."

## Dataset

- 32 Markdown notes in `data/`, one topic per note, 128 chunks in total.
- Topics come from my daily QA work: test design, bug reporting, test documentation, process, API testing, web, mobile, payments and tools (Postman, DevTools, Charles, SQL).
- The topic list and annotation are in `topics.json`. The notes were generated from it with an LLM (`generate_dataset.py`) and reviewed by me.
- Every note has front matter metadata: `id`, `title`, `category`, `tags`, `level`, `source`.
- Every note has the same structure: Summary, Key points, Example, Common mistakes. This keeps chunks uniform.

The dataset is small on purpose, but it is representative: 9 categories, junior and middle level topics, and examples with realistic values (status codes, field names, amounts).

## Design decisions

| Decision | Why |
|---|---|
| Chunking by `##` section, not by character count | Every chunk is one complete idea. Fixed-size chunks would cut examples in half. No overlap is needed because the borders follow the meaning. |
| Note title added to every chunk text | A chunk like "Common mistakes" means nothing on its own. With the title, both search and the LLM know what it is about. |
| Local embedding model `all-MiniLM-L6-v2`, 384 dimensions | Free, runs on CPU, no rate limits, the data stays on my machine. 384 dimensions is enough for 128 short chunks and keeps search fast. |
| Normalised vectors and cosine distance | Similarity becomes a simple measure of meaning closeness from 0 to 1, independent of text length. |
| ChromaDB running as a local server | A real database process with storage on disk and vector search, used by the scripts over HTTP. No Docker needed on Windows. |
| Distance threshold 0.75 | Protects against answers built on unrelated context. Out-of-scope questions are rejected before the LLM call. |
| Cross-encoder re-ranking (`ms-marco-MiniLM-L-6-v2`) | Embeddings compare the general topic; the cross-encoder reads question and chunk together and judges the exact meaning. It raised hit@1 from 67% to 75% (see Evaluation). |
| LLM behind an OpenAI-compatible client | The provider is set in `.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`). Moving to EPAM DIAL or another provider does not need code changes in the RAG logic. |
| Low temperature (0.2) for answers | RAG answers should repeat facts from the context, not be creative. |

## Evaluation

`eval.py` checks retrieval quality on `eval_questions.json`: 24 QA questions with the expected note and 3 out-of-scope questions. The questions are worded differently from the note titles, so the test checks search by meaning, not by matching words. The LLM is not called, so the test is free and repeatable.

| Mode | hit@1 | hit@4 | MRR | Out-of-scope rejected |
|---|---|---|---|---|
| Vector search only | 67% | 88% | 0.74 | 3/3 |
| Vector search + re-ranking | **75%** | **92%** | **0.83** | 3/3 |

- **hit@1**: the expected note is the first result.
- **hit@4**: the expected note is among the 4 chunks sent to the LLM. This is the most important metric for RAG.
- **MRR**: mean reciprocal rank. 1st place = 1, 2nd = 0.5, 3rd = 0.33, miss = 0.

## Limitations

- **Small embedding model.** It sometimes matches by topic words instead of meaning. Example: "How do I see the requests a mobile app sends to the server?" finds HTTP notes instead of the Charles Proxy note.
- **Dataset bias.** Many "Example" sections use payment scenarios, so payment questions also pull in examples from unrelated notes (for example pairwise testing). The fix would be more varied examples in the dataset.
- **Free LLM tier.** Gemini free quota is limited per day, so heavy testing can hit rate limits.
- **No conversation memory.** Every question is answered on its own; follow-up questions don't use previous answers.
- **English only.** The notes and the embedding model are English.

## Requirements

**Functional:** answer QA questions from the knowledge base only; show source ids and the retrieved chunks; refuse out-of-scope questions; let the user change top_k, the distance threshold and re-ranking in the UI.

**Non-functional:** runs locally on Windows without Docker or admin rights; API keys are kept in `.env` and never committed; indexing is repeatable (the collection is rebuilt on every run).

## Tech stack

Python 3.13, ChromaDB 1.x (local server), sentence-transformers (embeddings and cross-encoder), OpenAI Python SDK pointed at the Gemini API (`gemini-3.5-flash-lite`), Streamlit, python-dotenv.

## How to run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your Gemini API key into .env

# terminal 1: vector database
chroma run --path chroma_data --port 8000

# terminal 2
python generate_dataset.py  # optional: data/ is already in the repo
python ingest.py            # build the vector index
python eval.py              # retrieval metrics
streamlit run app.py        # UI at http://localhost:8501
```

## Project structure

| File | What it does |
|---|---|
| `topics.json` | Topic list with metadata (dataset annotation) |
| `generate_dataset.py` | Generates one note per topic with the LLM |
| `data/*.md` | The knowledge base: 32 notes |
| `embeddings.py` | Embedding client (local sentence-transformers model) |
| `ingest.py` | Parses notes, chunks them, creates embeddings, loads ChromaDB |
| `llm_client.py` | LLM client for any OpenAI-compatible API |
| `rag.py` | RAG pipeline: embed question, vector search, re-rank, prompt, answer |
| `app.py` | Streamlit UI |
| `eval.py`, `eval_questions.json` | Retrieval quality evaluation |

## Task steps and artifacts

| Step | Artifact |
|---|---|
| 1. Project description | `README.md` |
| 2. Dataset | `topics.json`, `generate_dataset.py`, `data/` |
| 3. Local database with vector search | ChromaDB server (`chroma run`), collection `qa_notes` |
| 4. Embeddings client | `embeddings.py` (384 dims) |
| 5. Fill the database | `ingest.py` |
| 6. LLM client | `llm_client.py` |
| 7. UI | `app.py` (Streamlit) |
| 8. Join the RAG system | `rag.py` + `app.py` |
| 9. Video | link at the top of this file |
