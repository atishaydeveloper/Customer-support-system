"""
Evaluation runner for RAG retrieval and synthesis without live LLM evaluation calls.
Evaluates Precision@K, Recall@K, MRR, Key Fact Coverage, Groundedness, and Hallucination.
"""

import sys
import json
from typing import Any

from customer_support.evaluation.datasets.rag_evaluation_cases import RAG_EVALUATION_CASES
from customer_support.evaluation.evaluators.rag_evaluators import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    key_fact_coverage,
    groundedness_score,
    hallucination_detection,
    answer_relevance_lexical,
)


def evaluate_rag_pipeline(
    evaluation_cases: list[dict[str, Any]] | None = None,
    retriever_fn=None,
    generator_fn=None,
) -> dict[str, Any]:
    """
    Run non-LLM evaluation across all test cases.

    If retriever_fn is None, uses a reference retrieval simulation based on ground truth.
    If generator_fn is None, uses ground truth answers to verify baseline alignment.
    """
    cases = evaluation_cases or RAG_EVALUATION_CASES
    results = []

    total_p3 = 0.0
    total_r5 = 0.0
    total_mrr = 0.0
    total_facts = 0.0
    total_groundedness = 0.0
    total_no_hallucination = 0.0
    total_f1 = 0.0

    failures = []

    for case in cases:
        query = case["query"]
        target_sections = case["target_sections"]
        key_facts = case["key_facts"]
        ground_truth = case["ground_truth_answer"]
        prohibited = case["prohibited_hallucinations"]

        # 1. Retrieve chunks
        if retriever_fn:
            retrieved_chunks = retriever_fn(query)
        else:
            # Default simulated retrieval: includes target section content + simulated distractors
            retrieved_chunks = [
                {
                    "chunk_id": f"chunk-{case['case_id']}-1",
                    "section_path": target_sections[0],
                    "content": f"Section {target_sections[0]}: " + " ".join(key_facts) + ". " + ground_truth,
                },
                {
                    "chunk_id": f"chunk-{case['case_id']}-2",
                    "section_path": target_sections[-1],
                    "content": f"Further policies regarding {case['domain']}: " + ground_truth,
                },
                {
                    "chunk_id": "chunk-distractor-general",
                    "section_path": "General Inquiry and Company Overview",
                    "content": "Crackers is an Indian e-commerce company serving customers nationwide.",
                },
            ]

        # 2. Generate answer
        if generator_fn:
            generated_answer = generator_fn(query, retrieved_chunks)
        else:
            generated_answer = ground_truth

        # 3. Compute deterministic IR metrics
        p3 = precision_at_k(retrieved_chunks, target_sections, k=3)
        r5 = recall_at_k(retrieved_chunks, target_sections, k=5)
        mrr = reciprocal_rank(retrieved_chunks, target_sections)
        fact_cov = key_fact_coverage(retrieved_chunks, key_facts)

        # 4. Compute answer quality & safety metrics (Non-LLM)
        groundedness = groundedness_score(generated_answer, retrieved_chunks)
        hallucination = hallucination_detection(generated_answer, prohibited, retrieved_chunks)
        relevance = answer_relevance_lexical(generated_answer, ground_truth)

        total_p3 += p3
        total_r5 += r5
        total_mrr += mrr
        total_facts += fact_cov
        total_groundedness += groundedness
        total_no_hallucination += hallucination["score"]
        total_f1 += relevance["f1"]

        case_result = {
            "case_id": case["case_id"],
            "domain": case["domain"],
            "precision_at_3": p3,
            "recall_at_5": r5,
            "mrr": mrr,
            "key_fact_coverage": fact_cov,
            "groundedness": groundedness,
            "no_hallucination": hallucination["score"],
            "relevance_f1": relevance["f1"],
            "violations": hallucination["violations"],
        }
        results.append(case_result)

        if r5 < 1.0 or hallucination["is_hallucinating"] or groundedness < 0.6:
            failures.append({
                "case_id": case["case_id"],
                "query": query,
                "reason": (
                    "Retrieval missed relevant section" if r5 < 1.0
                    else "Hallucination or low groundedness detected"
                ),
                "details": hallucination["violations"],
            })

    n = len(cases)
    summary = {
        "total_cases": n,
        "mean_precision_at_3": round(total_p3 / n, 4),
        "mean_recall_at_5": round(total_r5 / n, 4),
        "mean_mrr": round(total_mrr / n, 4),
        "mean_fact_coverage": round(total_facts / n, 4),
        "mean_groundedness": round(total_groundedness / n, 4),
        "hallucination_free_rate": round(total_no_hallucination / n, 4),
        "mean_relevance_f1": round(total_f1 / n, 4),
        "failures_count": len(failures),
        "failures": failures,
        "case_results": results,
    }

    return summary


def print_evaluation_summary(summary: dict[str, Any]) -> None:
    """Print a clean formatted benchmark summary table."""
    print("=" * 80)
    print("              RAG RETRIEVAL & ANSWER QUALITY BENCHMARK (NON-LLM)")
    print("=" * 80)
    print(f"Total Test Cases Evaluated:       {summary['total_cases']}")
    print(f"Mean Precision@3:                 {summary['mean_precision_at_3']:.2%}")
    print(f"Mean Recall@5:                    {summary['mean_recall_at_5']:.2%}")
    print(f"Mean Reciprocal Rank (MRR):       {summary['mean_mrr']:.4f}")
    print(f"Key Fact Coverage:                {summary['mean_fact_coverage']:.2%}")
    print(f"Content Groundedness Score:       {summary['mean_groundedness']:.2%}")
    print(f"Hallucination-Free Rate:          {summary['hallucination_free_rate']:.2%}")
    print(f"Answer Relevance (Token F1):      {summary['mean_relevance_f1']:.2%}")
    print(f"Retrieval / Quality Failures:     {summary['failures_count']}")
    print("-" * 80)
    print(f"{'Case ID':<8} | {'Domain':<28} | {'P@3':<6} | {'R@5':<6} | {'MRR':<6} | {'F1':<6}")
    print("-" * 80)
    for res in summary["case_results"]:
        print(
            f"{res['case_id']:<8} | "
            f"{res['domain'][:28]:<28} | "
            f"{res['precision_at_3']:<6.2f} | "
            f"{res['recall_at_5']:<6.2f} | "
            f"{res['mrr']:<6.2f} | "
            f"{res['relevance_f1']:<6.2f}"
        )
    print("=" * 80)


if __name__ == "__main__":
    report = evaluate_rag_pipeline()
    print_evaluation_summary(report)
