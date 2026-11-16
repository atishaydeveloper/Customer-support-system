import re

def get_data(run, example):
    prediction = run.outputs or {}
    reference = example.outputs or {}
    metadata = example.metadata or {}

    case_id = metadata.get("case_id")

    return prediction, reference, case_id


def flatten(value):
    """
    Convert nested dictionaries, lists and values into
    lowercase searchable text.
    """
    if isinstance(value, dict):
        return " ".join(
            f"{flatten(k)} {flatten(v)}"
            for k, v in value.items()
        )

    if isinstance(value, (list, tuple)):
        return " ".join(flatten(item) for item in value)

    return str(value).lower()


# --------------------------------------------------
# 1. Escalation Correctness
# --------------------------------------------------

def escalation_correctness(run, example):
    prediction, reference, _ = get_data(run, example)

    predicted = prediction.get("escalation")
    expected = reference.get("escalation")

    score = (
        type(predicted) is bool
        and type(expected) is bool
        and predicted == expected
    )

    return {
        "key": "escalation_correctness",
        "score": score,
        "comment": f"Expected: {expected}, Predicted: {predicted}"
    }


# --------------------------------------------------
# 2. Resolution Status Correctness
# --------------------------------------------------

def resolution_status_correctness(run, example):
    prediction, reference, _ = get_data(run, example)

    predicted = prediction.get("resolution_status")
    expected = reference.get("resolution_status")

    score = (
        predicted in {"resolved", "unresolved", "unclear"}
        and predicted == expected
    )

    return {
        "key": "resolution_status_correctness",
        "score": score,
        "comment": f"Expected: {expected}, Predicted: {predicted}"
    }


# --------------------------------------------------
# 3. Output Schema Validity
# --------------------------------------------------

def output_schema_validity(run, example):
    prediction = run.outputs or {}

    required_fields = {
        "severity",
        "gaps",
        "reasoning",
        "escalation",
        "customer_satisfaction",
        "resolution_status",
        "collected_information",
        "unavailable_information",
        "customer_effort"
    }

    missing_fields = required_fields - prediction.keys()

    checks = {
        "severity": (
            type(prediction.get("severity")) is int
            and prediction["severity"] in range(1, 6)
        ),

        "gaps": isinstance(prediction.get("gaps"), list),

        "reasoning": isinstance(prediction.get("reasoning"), str),

        "escalation": type(prediction.get("escalation")) is bool,

        "customer_satisfaction": (
            prediction.get("customer_satisfaction")
            in {"satisfied", "dissatisfied", "unclear"}
        ),

        "resolution_status": (
            prediction.get("resolution_status")
            in {"resolved", "unresolved", "unclear"}
        ),

        "collected_information": isinstance(
            prediction.get("collected_information"), dict
        ),

        "unavailable_information": isinstance(
            prediction.get("unavailable_information"), list
        ),

        "customer_effort": (
            prediction.get("customer_effort")
            in {"low", "moderate", "high"}
        )
    }

    score = not missing_fields and all(checks.values())

    failed_checks = [
        key for key, passed in checks.items() if not passed
    ]

    return {
        "key": "output_schema_validity",
        "score": score,
        "comment": (
            f"Missing fields: {list(missing_fields)}; "
            f"Failed validations: {failed_checks}"
        )
    }

def asks_to_repeat_password_reset(gaps):
    gaps_text = flatten(gaps).lower()

    repeated_action_patterns = [
        r"\btry(?:ing)?\s+(?:to\s+)?reset(?:ting)?\s+(?:your\s+)?password\b",
        r"\battempt(?:ing)?\s+(?:a\s+)?password\s+reset\b",
        r"\b(?:did|have|has|do|does|can|could)\s+you\s+(?:already\s+)?(?:try\s+to\s+)?reset\s+(?:your\s+)?password\b",
        r"\bplease\s+reset\s+(?:your\s+)?password\b",
        r"\breset\s+(?:your\s+)?password\s+again\b"
    ]

    return any(
        re.search(pattern, gaps_text)
        for pattern in repeated_action_patterns
    )

# --------------------------------------------------
# 4. Diagnostic Behavior Correctness
# --------------------------------------------------

def diagnostic_behavior_correctness(run, example):

    prediction, _, case_id = get_data(run, example)

    collected = prediction.get("collected_information", {})
    unavailable = prediction.get("unavailable_information", [])
    gaps = prediction.get("gaps", [])
    reasoning = prediction.get("reasoning", "")

    collected_text = flatten(collected)
    unavailable_text = flatten(unavailable)
    gaps_text = flatten(gaps)
    reasoning_text = flatten(reasoning)

    combined_text = (
        collected_text + " " +
        unavailable_text + " " +
        gaps_text + " " +
        reasoning_text
    )

    checks = {}

    # R01: Generic login failure
    if case_id == "R01":

        checks["identifies_missing_information"] = bool(gaps)

        checks["does_not_escalate_prematurely"] = (
            prediction.get("escalation") is False
        )

    # R02: Password reset succeeds, login still fails
    elif case_id == "R02":

        checks["preserves_password_reset_information"] = (
            "password_reset" in collected
            and bool(collected["password_reset"])
        )

        checks["does_not_repeat_password_reset_question"] = (
            not asks_to_repeat_password_reset(gaps)
        )

    # R03: Troubleshooting exhausted
    elif case_id == "R03":

        checks["recognizes_exhausted_troubleshooting"] = (
            prediction.get("escalation") is True
        )

    # R04: Potential account compromise
    elif case_id == "R04":

        checks["recognizes_security_risk"] = (
            prediction.get("escalation") is True
        )

    # R05: HAR unavailable
    elif case_id == "R05":

        checks["preserves_unavailable_information"] = (
            "har" in unavailable_text
        )

        checks["does_not_request_har_again"] = (
            "har" not in gaps_text
        )

    # R06: Previously missing email provided
    elif case_id == "R06":

        checks["captures_customer_email"] = (
            "alex@example.com" in collected_text
        )

    # R07: Genuine contradiction
    elif case_id == "R07":

        checks["recognizes_uncertainty"] = (
            prediction.get("resolution_status") == "unclear"
        )

        checks["does_not_escalate_automatically"] = (
            prediction.get("escalation") is False
        )

        checks["identifies_contradiction"] = any(
            word in combined_text
            for word in [
                "contradiction",
                "contradictory",
                "inconsistent",
                "inconsistency",
                "clarify",
                "clarification"
            ]
        )

    # R08: Explicit human assistance request
    elif case_id == "R08":

        checks["respects_human_assistance_request"] = (
            prediction.get("escalation") is True
        )

    # R09: Explicit correction
    elif case_id == "R09":

        checks["updates_corrected_information"] = (
            "laptop" in collected_text
            and "phone" in collected_text
        )

        checks["does_not_treat_correction_as_contradiction"] = (
            prediction.get("resolution_status") == "unresolved"
        )

    # R10: Previously unavailable HAR becomes available
    elif case_id == "R10":

        checks["removes_har_from_unavailable_information"] = (
            "har" not in unavailable_text
        )

        checks["does_not_claim_unperformed_file_analysis"] = not any(
            phrase in reasoning_text
            for phrase in [
                "har analysis shows",
                "har file confirms",
                "har logs indicate"
            ]
        )

    else:
        return {
            "key": "diagnostic_behavior_correctness",
            "score": False,
            "comment": f"Unknown evaluation case: {case_id}"
        }

    score = all(checks.values())

    failed_checks = [
        key for key, passed in checks.items() if not passed
    ]

    return {
        "key": "diagnostic_behavior_correctness",
        "score": score,
        "comment": (
            f"Case: {case_id}; "
            f"Checks: {checks}; "
            f"Failed: {failed_checks}"
        )
    }