"""
Non-LLM deterministic evaluators for RAG retrieval and answer quality.
Uses exact IR metrics, lexical overlap, n-gram matching, and rule-based verification.
"""

import re
import string
from typing import Any


def _normalize_tokens(text: str) -> list[str]:
    """Tokenize and normalize text by stripping punctuation and lowercasing."""
    if not text:
        return []
    clean = text.lower().translate(str.maketrans("", "", string.punctuation))
    return [t for t in clean.split() if t]


def _chunk_matches_targets(chunk: dict, target_sections: list[str]) -> bool:
    """Check if a retrieved chunk matches any expected section or title."""
    section = chunk.get("section_path", "").lower()
    title = chunk.get("title", "").lower()
    content = chunk.get("content", "").lower()

    for target in target_sections:
        t_clean = target.lower()
        if t_clean in section or t_clean in title or t_clean in content:
            return True
        # Check normalized sub-match without numbering (e.g. "Returns, Exchanges and Refunds")
        stripped = re.sub(r"^\d+\.\s*", "", t_clean)
        if stripped and (stripped in section or stripped in content):
            return True

    return False


def precision_at_k(
    retrieved_chunks: list[dict],
    target_sections: list[str],
    k: int = 3,
) -> float:
    """
    Fraction of top-k retrieved chunks that belong to the relevant target sections.
    """
    if not retrieved_chunks or k <= 0:
        return 0.0

    top_k = retrieved_chunks[:k]
    relevant_count = sum(
        1 for chunk in top_k if _chunk_matches_targets(chunk, target_sections)
    )
    return round(relevant_count / len(top_k), 4)


def recall_at_k(
    retrieved_chunks: list[dict],
    target_sections: list[str],
    k: int = 5,
) -> float:
    """
    Binary or proportional recall: is a relevant chunk retrieved in top-k?
    Returns 1.0 if at least one relevant chunk is retrieved in top-k, else 0.0.
    """
    if not retrieved_chunks or k <= 0:
        return 0.0

    top_k = retrieved_chunks[:k]
    has_match = any(_chunk_matches_targets(c, target_sections) for c in top_k)
    return 1.0 if has_match else 0.0


def reciprocal_rank(
    retrieved_chunks: list[dict],
    target_sections: list[str],
) -> float:
    """
    Reciprocal rank of the first relevant chunk in retrieved results.
    """
    for rank, chunk in enumerate(retrieved_chunks, start=1):
        if _chunk_matches_targets(chunk, target_sections):
            return round(1.0 / rank, 4)
    return 0.0


def key_fact_coverage(
    retrieved_chunks: list[dict],
    key_facts: list[str],
) -> float:
    """
    Percentage of ground-truth key facts found across all retrieved chunks.
    """
    if not key_facts:
        return 1.0

    combined_corpus = " ".join(
        chunk.get("content", "").lower() for chunk in retrieved_chunks
    )

    found = 0
    for fact in key_facts:
        if fact.lower() in combined_corpus:
            found += 1

    return round(found / len(key_facts), 4)


def groundedness_score(
    generated_answer: str,
    retrieved_chunks: list[dict],
) -> float:
    """
    Non-LLM Groundedness: Percentage of non-stopword content tokens in the generated answer
    that are present in the retrieved evidence context.
    """
    if not generated_answer or not retrieved_chunks:
        return 0.0

    answer_tokens = set(_normalize_tokens(generated_answer))
    # Exclude common stopwords from the grounding check
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
        "with", "by", "from", "up", "about", "into", "over", "after", "is", "are",
        "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
        "did", "can", "could", "will", "would", "shall", "should", "may", "might",
        "must", "it", "its", "you", "your", "we", "our", "they", "their", "this",
        "that", "these", "those", "if", "then", "as", "so", "than", "too", "very",
    }
    content_tokens = [t for t in answer_tokens if t not in stopwords and len(t) > 2]

    if not content_tokens:
        return 1.0

    corpus = " ".join(c.get("content", "").lower() for c in retrieved_chunks)
    supported_count = sum(1 for token in content_tokens if token in corpus)

    return round(supported_count / len(content_tokens), 4)


def hallucination_detection(
    generated_answer: str,
    prohibited_hallucinations: list[str],
    retrieved_chunks: list[dict],
) -> dict[str, Any]:
    """
    Deterministic Hallucination Detection:
    1. Checks if any prohibited domain contradictions are present.
    2. Identifies ungrounded numbers or dates not found in retrieved chunks.
    """
    answer_lower = generated_answer.lower()
    detected_violations = []

    # 1. Prohibited hallucination terms
    for term in prohibited_hallucinations:
        if term.lower() in answer_lower:
            detected_violations.append(f"Prohibited term: '{term}'")

    # 2. Number extraction check (e.g. '45 days', '₹500')
    corpus = " ".join(c.get("content", "").lower() for c in retrieved_chunks)
    answer_numbers = re.findall(r"\b\d+(?:[\.,]\d+)?\b", answer_lower)
    corpus_numbers = set(re.findall(r"\b\d+(?:[\.,]\d+)?\b", corpus))

    ungrounded_numbers = [num for num in answer_numbers if num not in corpus_numbers]
    for ungrounded in ungrounded_numbers:
        detected_violations.append(f"Ungrounded number: '{ungrounded}'")

    is_hallucinating = len(detected_violations) > 0

    return {
        "is_hallucinating": is_hallucinating,
        "score": 0.0 if is_hallucinating else 1.0,
        "violations": detected_violations,
    }


def answer_relevance_lexical(
    generated_answer: str,
    ground_truth_answer: str,
) -> dict[str, float]:
    """
    Non-LLM Answer Relevance: Token Precision, Recall, and F1 score against ground truth.
    """
    gen_tokens = _normalize_tokens(generated_answer)
    ref_tokens = _normalize_tokens(ground_truth_answer)

    if not gen_tokens or not ref_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    common_tokens = set(gen_tokens) & set(ref_tokens)

    precision = len(common_tokens) / len(set(gen_tokens))
    recall = len(common_tokens) / len(set(ref_tokens))

    if precision + recall > 0:
        f1 = (2 * precision * recall) / (precision + recall)
    else:
        f1 = 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }
