"""RAG pipeline: question -> (optional query rewrite) -> embedding -> vector search in ChromaDB -> re-ranking -> grounded answer."""
import json
import time
from pathlib import Path

import chromadb
from sentence_transformers import CrossEncoder

from embeddings import EmbeddingClient
from llm_client import LLMClient

COLLECTION = "qa_notes"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
REWRITE_CACHE = Path("rewrite_cache.json")

SYSTEM_PROMPT = """You are QA Knowledge Assistant, a helper for software testers.
Answer ONLY with facts from the context. Each context block starts with its source id in square brackets.
Rules:
- If the context does not contain the answer, reply exactly: "I don't have this in my knowledge base."
- Start with a direct answer in 1-2 sentences, then up to 5 short bullet points.
- After each fact, cite the source id, for example [qa-08-2].
- Do not invent tools, numbers or rules that are not in the context."""

REWRITE_PROMPT = """You prepare search queries for a knowledge base of English notes about software testing.
Rewrite the user's query as ONE clear English search query of 8-20 words.
- The query may be in Russian, in mixed languages, or just keywords. Translate it and spell out abbreviations.
- Use standard English QA terminology. Keep tool names and HTTP codes as they are.
- Do not answer the question and do not add facts. Output only the query text."""


class RAGPipeline:
    def __init__(self, top_k: int = 4, max_distance: float = 0.75,
                 use_reranker: bool = True, candidates: int = 12, rewrite_query: bool = False):
        self.top_k = top_k
        self.max_distance = max_distance
        self.use_reranker = use_reranker
        self.candidates = candidates
        self.rewrite_query = rewrite_query
        self.rewrite_cache = (json.loads(REWRITE_CACHE.read_text(encoding="utf-8"))
                              if REWRITE_CACHE.exists() else {})
        self.embedder = EmbeddingClient()
        self.reranker = CrossEncoder(RERANK_MODEL)
        self.llm = LLMClient()
        client = chromadb.HttpClient(host="localhost", port=8000)
        self.collection = client.get_collection(COLLECTION)

    @staticmethod
    def needs_rewrite(question: str) -> bool:
        """The embedding model and the re-ranker know only English. So rewrite when the query has
        non-English letters, or when it is a bare keyword query (3 words or fewer) with a weak vector."""
        non_english = any(ch.isalpha() and not ch.isascii() for ch in question)
        return non_english or len(question.split()) <= 3

    def prepare_query(self, question: str) -> str:
        """Query rewrite step: turn a Russian / mixed / keyword query into a clear English search query."""
        if not self.rewrite_query or not self.needs_rewrite(question):
            return question
        if question in self.rewrite_cache:
            return self.rewrite_cache[question]
        rewritten = self._rewrite_with_llm(question)
        if rewritten != question:  # a failed call is not cached
            self.rewrite_cache[question] = rewritten
            REWRITE_CACHE.write_text(json.dumps(self.rewrite_cache, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
        return rewritten

    def _rewrite_with_llm(self, question: str) -> str:
        for attempt in range(4):
            try:
                reply = self.llm.chat(REWRITE_PROMPT, question)
                return reply.strip().strip('"').splitlines()[0]
            except Exception as error:  # rate limit or network: wait and retry, then fall back
                print(f"rewrite retry {attempt + 1}: {error}")
                time.sleep(5 * (attempt + 1))
        return question

    def retrieve(self, question: str) -> list[dict]:
        """Vector search for candidates, then optional re-ranking with a cross-encoder."""
        query = self.prepare_query(question)
        query_vector = self.embedder.embed([query])[0]
        n_results = self.candidates if self.use_reranker else self.top_k
        result = self.collection.query(
            query_embeddings=[query_vector],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )
        chunks = []
        for chunk_id, text, meta, distance in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            # Cosine distance = 1 - similarity. Far chunks are noise, not context.
            if distance <= self.max_distance:
                chunks.append({"id": chunk_id, "text": text, "meta": meta, "distance": round(distance, 3)})

        if self.use_reranker and chunks:
            # The cross-encoder reads question and chunk together, so it judges the exact meaning,
            # not just the general topic. Slower, so it only sees the shortlisted candidates.
            scores = self.reranker.predict([(query, chunk["text"]) for chunk in chunks])
            for chunk, score in zip(chunks, scores):
                chunk["rerank_score"] = round(float(score), 3)
            chunks.sort(key=lambda chunk: chunk["rerank_score"], reverse=True)

        return chunks[: self.top_k]

    @staticmethod
    def build_prompt(question: str, chunks: list[dict]) -> str:
        context = "\n\n".join(f"[{c['id']}] {c['text']}" for c in chunks)
        return f"Context:\n{context}\n\nQuestion: {question}"

    def answer(self, question: str) -> dict:
        chunks = self.retrieve(question)
        if not chunks:
            # Nothing relevant found: skip the LLM call, so it has no chance to make things up.
            return {"answer": "I don't have this in my knowledge base.", "sources": []}
        reply = self.llm.chat(SYSTEM_PROMPT, self.build_prompt(question, chunks))
        return {"answer": reply, "sources": chunks}


if __name__ == "__main__":
    rag = RAGPipeline()
    for question in ["What is the difference between severity and priority?", "What is the capital of France?"]:
        result = rag.answer(question)
        print(f"\nQ: {question}\nA: {result['answer']}")
        for chunk in result["sources"]:
            print(f"   source: {chunk['id']} ({chunk['meta']['title']} / {chunk['meta']['section']}), distance {chunk['distance']}")