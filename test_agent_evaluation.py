import unittest

from customer_support.evaluation.datasets.agent_evaluation_cases import (
    INTENT_EVALUATION_CASES,
    ROUTING_EVALUATION_CASES,
    ESCALATION_EVALUATION_CASES,
)
from customer_support.evaluation.evaluators.agent_evaluators import (
    evaluate_intent_predictions,
    evaluate_routing_predictions,
    evaluate_agent_state_transition,
    evaluate_policy_compliance,
    evaluate_escalation_email,
)
from customer_support.evaluation.evaluate_agent import (
    run_intent_evaluation,
    run_routing_evaluation,
    run_transition_evaluation,
)


class TestAgentEvaluation(unittest.TestCase):

    def test_intent_classification_metrics(self):
        predictions = [
            {"predicted_intent": "Billing", "expected_intent": "Billing"},
            {"predicted_intent": "Billing", "expected_intent": "Technical Support"},
            {"predicted_intent": "Technical Support", "expected_intent": "Technical Support"},
            {"predicted_intent": "General Inquiry", "expected_intent": "General Inquiry"},
        ]
        res = evaluate_intent_predictions(predictions)
        self.assertEqual(res["total"], 4)
        self.assertEqual(res["correct"], 3)
        self.assertEqual(res["accuracy"], 0.75)
        self.assertEqual(res["per_class"]["General Inquiry"]["precision"], 1.0)
        self.assertEqual(res["per_class"]["General Inquiry"]["recall"], 1.0)

    def test_routing_accuracy_metrics(self):
        predictions = [
            {
                "predicted_decision": "CONTINUE_REQUEST",
                "expected_decision": "CONTINUE_REQUEST",
                "predicted_target": "req-1",
                "expected_target": "req-1",
            },
            {
                "predicted_decision": "NEW_REQUEST",
                "expected_decision": "NEW_REQUEST",
                "predicted_target": None,
                "expected_target": None,
            },
            {
                "predicted_decision": "CLARIFY_ROUTING",
                "expected_decision": "CONTINUE_REQUEST",
                "predicted_target": None,
                "expected_target": "req-2",
            },
        ]
        res = evaluate_routing_predictions(predictions)
        self.assertEqual(res["total"], 3)
        self.assertAlmostEqual(res["decision_accuracy"], 0.6667, places=4)
        self.assertAlmostEqual(res["target_accuracy"], 0.6667, places=4)

    def test_agent_state_transitions(self):
        # 1. General inquiry routes to general_inquiry_flow
        s1 = {"intent": "General Inquiry", "escalation": False}
        self.assertEqual(evaluate_agent_state_transition(s1), "general_inquiry_flow")

        # 2. Billing with escalation routes to billing_handler
        s2 = {"intent": "Billing", "escalation": True}
        self.assertEqual(evaluate_agent_state_transition(s2), "billing_handler")

        # 3. Technical Support with escalation routes to technical_support_handler
        s3 = {"intent": "Technical Support", "escalation": True}
        self.assertEqual(evaluate_agent_state_transition(s3), "technical_support_handler")

        # 4. Without escalation routes to followup
        s4 = {"intent": "Billing", "escalation": False}
        self.assertEqual(evaluate_agent_state_transition(s4), "followup")

    def test_policy_compliance_clean(self):
        clean_text = (
            "You can return unused products within 30 days of delivery. "
            "Our support team is available Monday to Saturday from 9 AM to 6 PM IST."
        )
        res = evaluate_policy_compliance(clean_text)
        self.assertTrue(res["is_compliant"])
        self.assertEqual(res["score"], 1.0)
        self.assertEqual(len(res["violations"]), 0)

    def test_policy_compliance_detects_prohibited_actions(self):
        bad_text = "Don't worry, I have already processed your refund to your card."
        res = evaluate_policy_compliance(bad_text)
        self.assertFalse(res["is_compliant"])
        self.assertEqual(res["score"], 0.0)
        self.assertTrue(any("Prohibited live action" in v for v in res["violations"]))

    def test_policy_compliance_detects_policy_contradictions(self):
        bad_text = "We offer a 60 days return window and 24/7 phone support."
        res = evaluate_policy_compliance(bad_text)
        self.assertFalse(res["is_compliant"])
        self.assertGreaterEqual(len(res["violations"]), 2)

    def test_policy_compliance_detects_credential_requests(self):
        bad_text = "Please share your password and OTP so I can investigate your account."
        res = evaluate_policy_compliance(bad_text)
        self.assertFalse(res["is_compliant"])
        self.assertTrue(any("Sensitive information" in v for v in res["violations"]))

    def test_escalation_email_validation(self):
        good_email = """
        ## Issue Summary
        Customer reported missing order item.

        ## Actions Already Performed
        Verified tracking number on portal.

        ## Outstanding Information
        Package unboxing video.

        ## Reason for Escalation
        Logistics discrepancy requires inventory check.
        """
        res_good = evaluate_escalation_email(good_email)
        self.assertTrue(res_good["is_valid"])
        self.assertEqual(res_good["score"], 1.0)
        self.assertEqual(len(res_good["missing_sections"]), 0)

        incomplete_email = "## Issue Summary: The package arrived damaged."
        res_bad = evaluate_escalation_email(incomplete_email)
        self.assertFalse(res_bad["is_valid"])
        self.assertEqual(res_bad["score"], 0.0)
        self.assertGreater(len(res_bad["missing_sections"]), 0)

    def test_run_evaluations_pipeline(self):
        intent_res = run_intent_evaluation()
        self.assertEqual(intent_res["accuracy"], 1.0)

        routing_res = run_routing_evaluation()
        self.assertEqual(routing_res["decision_accuracy"], 1.0)

        transition_res = run_transition_evaluation()
        self.assertEqual(transition_res["accuracy"], 1.0)


if __name__ == "__main__":
    unittest.main()
