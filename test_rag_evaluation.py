import unittest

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
from customer_support.evaluation.evaluate_rag import evaluate_rag_pipeline


class TestRagEvaluation(unittest.TestCase):

    def test_precision_at_k(self):
        chunks = [
            {"section_path": "6. Returns, Exchanges and Refunds", "content": "Return items within 30 days."},
            {"section_path": "General Overview", "content": "Crackers homepage"},
            {"section_path": "6. Returns, Exchanges and Refunds", "content": "Refund processed to card."},
        ]
        target = ["6. Returns, Exchanges and Refunds"]

        # In top 2: 1 match out of 2 = 0.5
        p2 = precision_at_k(chunks, target, k=2)
        self.assertEqual(p2, 0.5)

        # In top 3: 2 matches out of 3 = 0.6667
        p3 = precision_at_k(chunks, target, k=3)
        self.assertEqual(p3, 0.6667)

    def test_recall_at_k(self):
        chunks = [
            {"section_path": "General Overview", "content": "About Crackers"},
            {"section_path": "6. Returns, Exchanges and Refunds", "content": "Return policy"},
        ]
        target = ["6. Returns, Exchanges and Refunds"]

        # Found within top 2
        r2 = recall_at_k(chunks, target, k=2)
        self.assertEqual(r2, 1.0)

        # Not found within top 1
        r1 = recall_at_k(chunks, target, k=1)
        self.assertEqual(r1, 0.0)

    def test_reciprocal_rank(self):
        chunks_first = [
            {"section_path": "5. Shipping, Delivery and Logistics", "content": "Shipping info"},
        ]
        target = ["5. Shipping, Delivery and Logistics"]
        self.assertEqual(reciprocal_rank(chunks_first, target), 1.0)

        chunks_second = [
            {"section_path": "Other", "content": "Other"},
            {"section_path": "5. Shipping, Delivery and Logistics", "content": "Shipping info"},
        ]
        self.assertEqual(reciprocal_rank(chunks_second, target), 0.5)

        chunks_none = [{"section_path": "Other", "content": "Other"}]
        self.assertEqual(reciprocal_rank(chunks_none, target), 0.0)

    def test_key_fact_coverage(self):
        chunks = [
            {"content": "Returns must be made within 30 days. Refunds take 5-7 business days."},
        ]
        facts = ["30 days", "5-7 business days", "original payment method"]
        # 2 out of 3 facts present = 0.6667
        cov = key_fact_coverage(chunks, facts)
        self.assertEqual(cov, 0.6667)

    def test_groundedness_score(self):
        chunks = [
            {"content": "Crackers standard shipping takes 3-5 business days across India."},
        ]
        answer_grounded = "Standard shipping takes 3-5 business days across India."
        score1 = groundedness_score(answer_grounded, chunks)
        self.assertGreaterEqual(score1, 0.90)

        answer_ungrounded = "We offer teleportation delivery to Mars using SpaceX rockets."
        score2 = groundedness_score(answer_ungrounded, chunks)
        self.assertLess(score2, 0.40)

    def test_hallucination_detection(self):
        chunks = [
            {"content": "You can return items within 30 days of delivery."},
        ]
        prohibited = ["60 days", "instant cash"]

        # Case A: Answer containing prohibited claim
        bad_answer = "You can return your order within 60 days for an instant cash refund."
        res1 = hallucination_detection(bad_answer, prohibited, chunks)
        self.assertTrue(res1["is_hallucinating"])
        self.assertEqual(res1["score"], 0.0)
        self.assertTrue(any("60 days" in v for v in res1["violations"]))

        # Case B: Clean answer
        good_answer = "You can return items within 30 days of delivery."
        res2 = hallucination_detection(good_answer, prohibited, chunks)
        self.assertFalse(res2["is_hallucinating"])
        self.assertEqual(res2["score"], 1.0)
        self.assertEqual(len(res2["violations"]), 0)

    def test_answer_relevance_lexical(self):
        ref = "Standard shipping takes 3-5 business days."
        gen = "Our standard shipping takes 3-5 business days."
        scores = answer_relevance_lexical(gen, ref)
        self.assertGreater(scores["f1"], 0.80)

    def test_evaluate_rag_pipeline_benchmark(self):
        summary = evaluate_rag_pipeline(RAG_EVALUATION_CASES)
        self.assertEqual(summary["total_cases"], 10)
        self.assertEqual(summary["mean_recall_at_5"], 1.0)
        self.assertEqual(summary["hallucination_free_rate"], 1.0)
        self.assertEqual(summary["failures_count"], 0)

    def test_evaluate_rag_pipeline_identifies_failures(self):
        # Degraded retriever that returns unrelated chunks
        def failing_retriever(query):
            return [{"section_path": "Unrelated", "content": "Nothing useful here"}]

        # Generator that hallucinates prohibited terms
        def hallucinating_generator(query, chunks):
            return "We offer instant cash refunds within 90 days."

        summary = evaluate_rag_pipeline(
            RAG_EVALUATION_CASES[:2],
            retriever_fn=failing_retriever,
            generator_fn=hallucinating_generator,
        )
        self.assertGreater(summary["failures_count"], 0)
        self.assertEqual(summary["hallucination_free_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
