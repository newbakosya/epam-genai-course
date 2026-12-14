"""Measure retrieval quality on several question sets and save the result.

Usage:
    python eval_suite.py baseline             # current pipeline
    python eval_suite.py improved --rewrite   # with the query rewrite step (added later)
    add --misses to print every question that was not found
Saves results/<label>.json (metrics and per-question details) for the report."""
import json
import sys
from collections import defaultdict
from pathlib import Path

from rag import RAGPipeline

SETS = {
    "original": "eval_questions.json",
    "hard": "eval_questions_ru.json",
}


def prepared(rag, question):
    """The query that really goes into vector search (rewritten one when the rewrite step is on)."""
    return rag.prepare_query(question) if hasattr(rag, "prepare_query") else question


def diagnose(rag, question, expected):
    """Raw vector search before the distance filter: is the right note among candidates,
    and how close is the best chunk."""
    vector = rag.embedder.embed([prepared(rag, question)])[0]
    result = rag.collection.query(query_embeddings=[vector], n_results=rag.candidates,
                                  include=["metadatas", "distances"])
    notes = [meta["note_id"] for meta in result["metadatas"][0]]
    return {"best_distance": round(result["distances"][0][0], 3),
            "expected_in_candidates": expected in notes}


def evaluate(rag, cases):
    rows = []
    for case in cases:
        expected = case["expected"]
        found = [chunk["meta"]["note_id"] for chunk in rag.retrieve(case["question"])]
        rank = found.index(expected) + 1 if expected in found else None
        row = {
            "question": case["question"],
            "type": "oos" if expected == "none" else case.get("type", "en"),
            "expected": expected,
            "found": found,
            "rank": rank,
        }
        if expected != "none":
            row.update(diagnose(rag, case["question"], expected))
        rows.append(row)
    return rows


def summarise(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["type"]].append(row)
    summary = {}
    for kind, items in groups.items():
        n = len(items)
        if kind == "oos":
            summary[kind] = {"n": n, "rejected": sum(not r["found"] for r in items)}
        else:
            summary[kind] = {
                "n": n,
                "hit@1": sum(r["rank"] == 1 for r in items) / n,
                "hit@4": sum(r["rank"] is not None for r in items) / n,
                "MRR": sum(1 / r["rank"] for r in items if r["rank"]) / n,
                "recall@12_before_filter": sum(r["expected_in_candidates"] for r in items) / n,
            }
    return summary


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    rag = RAGPipeline()
    if "--rewrite" in sys.argv:
        rag.rewrite_query = True

    report = {
        "label": label,
        "params": {"top_k": rag.top_k, "max_distance": rag.max_distance, "candidates": rag.candidates,
                   "use_reranker": rag.use_reranker, "rewrite_query": getattr(rag, "rewrite_query", False)},
        "sets": {},
    }
    print(f"\n=== {label}: {report['params']} ===")
    print(f"{'set / type':16} | {'n':>3} | {'hit@1':>6} | {'hit@4':>6} | {'MRR':>5} | recall@12 before filter")
    for name, file in SETS.items():
        cases = json.loads(Path(file).read_text(encoding="utf-8"))
        rows = evaluate(rag, cases)
        summary = summarise(rows)
        report["sets"][name] = {"summary": summary, "rows": rows}
        for kind, m in summary.items():
            title = f"{name}/{kind}"
            if kind == "oos":
                print(f"{title:16} | {m['n']:>3} | out-of-scope rejected: {m['rejected']}/{m['n']}")
            else:
                print(f"{title:16} | {m['n']:>3} | {m['hit@1']:>6.0%} | {m['hit@4']:>6.0%} | "
                      f"{m['MRR']:>5.2f} | {m['recall@12_before_filter']:>6.0%}")
        if "--misses" in sys.argv:
            for row in rows:
                if row["expected"] != "none" and row["rank"] is None:
                    print(f"   MISS {row['expected']} dist={row['best_distance']} | {row['question']}")

    Path("results").mkdir(exist_ok=True)
    Path(f"results/{label}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved results/{label}.json")


if __name__ == "__main__":
    main()