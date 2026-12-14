"""Retrieval quality check: does search find the right note? Compares plain vector search and re-ranking."""
import json
from pathlib import Path

from rag import RAGPipeline

QUESTIONS_FILE = Path("eval_questions.json")


def evaluate(rag: RAGPipeline, cases: list[dict], verbose: bool) -> dict:
    in_scope = [c for c in cases if c["expected"] != "none"]
    out_scope = [c for c in cases if c["expected"] == "none"]

    hits_top1, hits_topk, reciprocal_ranks = 0, 0, []
    for case in in_scope:
        found = [chunk["meta"]["note_id"] for chunk in rag.retrieve(case["question"])]
        rank = found.index(case["expected"]) + 1 if case["expected"] in found else None
        hits_top1 += rank == 1
        hits_topk += rank is not None
        reciprocal_ranks.append(1 / rank if rank else 0)
        if verbose:
            status = f"rank {rank}" if rank else "MISS"
            print(f"{status:7} | expected {case['expected']} | got {found[:2]} | {case['question']}")

    rejected = sum(not rag.retrieve(case["question"]) for case in out_scope)
    total = len(in_scope)
    return {
        "hit@1": hits_top1 / total,
        f"hit@{rag.top_k}": hits_topk / total,
        "MRR": sum(reciprocal_ranks) / total,
        "rejected": f"{rejected}/{len(out_scope)}",
    }


def main():
    cases = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    rag = RAGPipeline()

    results = {}
    for use_reranker in (False, True):
        rag.use_reranker = use_reranker
        mode = "vector + re-rank" if use_reranker else "vector only"
        print(f"\n--- {mode} ---")
        results[mode] = evaluate(rag, cases, verbose=True)

    print(f"\n=== Retrieval metrics: {len(cases)} questions, top_k={rag.top_k}, "
          f"max_distance={rag.max_distance}, candidates={rag.candidates} ===")
    print(f"{'mode':18} | {'hit@1':>6} | {'hit@4':>6} | {'MRR':>5} | out-of-scope rejected")
    for mode, m in results.items():
        print(f"{mode:18} | {m['hit@1']:>6.0%} | {m['hit@4']:>6.0%} | {m['MRR']:>5.2f} | {m['rejected']}")


if __name__ == "__main__":
    main()