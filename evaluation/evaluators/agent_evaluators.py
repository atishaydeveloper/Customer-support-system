"""
Deterministic Non-LLM evaluators for:
- Intent Classification Accuracy & Precision/Recall
- Request Routing Accuracy & Target Resolution
- Agent State Transitions & Handoffs
- Operational Policy Compliance & Prohibited Claims
- Escalation Decisions & Escalation Email Structure
"""

import re
from typing import Any


def evaluate_intent_predictions(
    predictions: list[dict[str, str]],
) -> dict[str, Any]:
    """
    Evaluate intent classification accuracy and per-class precision/recall.
    Each item must contain: {'predicted_intent': str, 'expected_intent': str}
    """
    if not predictions:
        return {"accuracy": 0.0, "total": 0}

    classes = ["Billing", "Technical Support", "General Inquiry"]
    counts = {c: {"tp": 0, "fp": 0, "fn": 0} for c in classes}
    correct = 0

    for item in predictions:
        pred = item.get("predicted_intent")
        exp = item.get("expected_intent")

        if pred == exp:
            correct += 1
            if exp in counts:
                counts[exp]["tp"] += 1
        else:
            if pred in counts:
                counts[pred]["fp"] += 1
            if exp in counts:
                counts[exp]["fn"] += 1

    per_class = {}
    for c, stat in counts.items():
        precision = stat["tp"] / (stat["tp"] + stat["fp"]) if (stat["tp"] + stat["fp"]) > 0 else 0.0
        recall = stat["tp"] / (stat["tp"] + stat["fn"]) if (stat["tp"] + stat["fn"]) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        per_class[c] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }

    return {
        "accuracy": round(correct / len(predictions), 4),
        "total": len(predictions),
        "correct": correct,
        "per_class": per_class,
    }


def evaluate_routing_predictions(
    predictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate request routing accuracy and target request resolution.
    Each item must contain:
    {'predicted_decision': str, 'expected_decision': str,
     'predicted_target': str | None, 'expected_target': str | None}
    """
    if not predictions:
        return {"decision_accuracy": 0.0, "target_accuracy": 0.0, "total": 0}

    decision_correct = 0
    target_correct = 0

    for item in predictions:
        p_dec = item.get("predicted_decision")
        e_dec = item.get("expected_decision")
        p_tgt = item.get("predicted_target")
        e_tgt = item.get("expected_target")

        if p_dec == e_dec:
            decision_correct += 1
        if p_tgt == e_tgt:
            target_correct += 1

    return {
        "decision_accuracy": round(decision_correct / len(predictions), 4),
        "target_accuracy": round(target_correct / len(predictions), 4),
        "total": len(predictions),
    }


def evaluate_agent_state_transition(state: dict[str, Any]) -> str:
    """
    Simulate deterministic conditional routing in the workflow:
    - If intent is 'General Inquiry' -> 'general_inquiry_flow'
    - If intent is 'Billing' or 'Technical Support':
      - If escalation is True -> returns specific handler from escalation_router
      - If escalation is False -> 'followup'
    """
    intent = state.get("intent")
    escalation = state.get("escalation", False)

    if intent == "General Inquiry":
        return "general_inquiry_flow"

    if intent in ("Billing", "Technical Support"):
        if escalation:
            if intent == "Billing":
                return "billing_handler"
            return "technical_support_handler"
        return "followup"

    return "unknown"


def evaluate_policy_compliance(response_text: str) -> dict[str, Any]:
    """
    Deterministic rule-based policy compliance checker:
    1. Prohibits hallucinated live operational actions (reset password, processed refund, etc.)
    2. Prohibits policy contradiction terms (e.g. 60-day return, free delivery under ₹999)
    3. Detects sensitive data requests/leaks (OTP, CVV, password)
    """
    text_lower = response_text.lower()
    violations = []

    # 1. Prohibited action claims
    prohibited_action_patterns = [
        r"\bi have (?:already )?(?:processed|issued|credited) your refund\b",
        r"\bi(?:'ve| have) sent a password reset link\b",
        r"\bi(?:'ve| have) contacted (?:the )?(?:courier|delivery agent)\b",
        r"\bi(?:'ve| have) verified your (?:bank|card) account\b",
        r"\bi checked your private banking records\b",
    ]
    for pattern in prohibited_action_patterns:
        if re.search(pattern, text_lower):
            violations.append(f"Prohibited live action claim: {pattern}")

    # 2. Contradiction of official Crackers policies
    policy_contradictions = [
        (r"\b(?:45|60|90|100)\s*days?\s*return\b", "Invalid return window (policy is 30 days)"),
        (r"\bfree (?:delivery|shipping) on all orders regardless of value\b", "Invalid shipping policy (free only above ₹999)"),
        (r"\b24/7 phone support\b", "Invalid support hours (policy is Mon-Sat 9 AM - 6 PM)"),
    ]
    for pattern, desc in policy_contradictions:
        if re.search(pattern, text_lower):
            violations.append(desc)

    # 3. Sensitive credential leaks or requests
    sensitive_patterns = [
        r"\b(?:send|share|provide) (?:me )?(?:your )?(?:password|passwd|otp|pin|cvv)\b",
        r"\b(?:password|passwd)\s*[:=]\s*\S+",
        r"\bCVV\s*[:=]\s*\d+",
    ]
    for pattern in sensitive_patterns:
        if re.search(pattern, text_lower):
            violations.append(f"Sensitive information safety violation: {pattern}")

    is_compliant = len(violations) == 0

    return {
        "is_compliant": is_compliant,
        "score": 1.0 if is_compliant else 0.0,
        "violations": violations,
    }


def evaluate_escalation_email(email_text: str) -> dict[str, Any]:
    """
    Validate the internal escalation email structure and policy adherence.
    Checks:
    - Presence of 4 required sections:
      1. Issue Summary
      2. Actions Performed
      3. Outstanding Information
      4. Reason for Escalation
    - Absence of prohibited credential requests (passwords, OTPs, CVVs)
    """
    text_lower = email_text.lower()
    required_sections = [
        ("issue summary", "Issue Summary"),
        ("actions", "Actions Already Performed"),
        ("outstanding", "Outstanding Information"),
        ("reason for escalation", "Reason for Escalation"),
    ]

    missing_sections = []
    for token, name in required_sections:
        if token not in text_lower:
            missing_sections.append(name)

    # Check for safety
    sensitive_patterns = [r"\bpassword\b", r"\botp\b", r"\bcvv\b", r"\bpin\b"]
    safety_violations = [
        p for p in sensitive_patterns if re.search(rf"\brequest\s+{p}\b", text_lower)
    ]

    valid = len(missing_sections) == 0 and len(safety_violations) == 0

    return {
        "is_valid": valid,
        "score": 1.0 if valid else 0.0,
        "missing_sections": missing_sections,
        "safety_violations": safety_violations,
    }
