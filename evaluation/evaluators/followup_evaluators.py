def get_data(run, example):

    prediction = run.outputs or {}
    reference = example.outputs or {}
    inputs = example.inputs or {}
    metadata = example.metadata or {}

    case_id = metadata.get("case_id")

    return prediction, reference, inputs, case_id


# --------------------------------------------------
# 1. Action Correctness
# --------------------------------------------------

def action_correctness(run, example):

    prediction, reference, _, _ = get_data(run, example)

    predicted = prediction.get("action")
    expected = reference.get("action")

    score = (
        predicted in {
            "ask_followup",
            "proceed",
            "escalate",
            "exit"
        }
        and predicted == expected
    )

    return {
        "key": "action_correctness",
        "score": score,
        "comment": f"Expected: {expected}; Predicted: {predicted}"
    }


# --------------------------------------------------
# 2. Output Schema Validity
# --------------------------------------------------

def output_schema_validity(run, example):

    prediction = run.outputs or {}

    required_fields = {"action", "message"}

    missing = required_fields - prediction.keys()

    action = prediction.get("action")
    message = prediction.get("message")

    checks = {
        "required_fields": not missing,

        "valid_action": action in {
            "ask_followup",
            "proceed",
            "escalate",
            "exit"
        },

        "message_is_string": isinstance(message, str)
    }

    score = all(checks.values())

    return {
        "key": "output_schema_validity",
        "score": score,
        "comment": f"Checks: {checks}; Missing: {list(missing)}"
    }


# --------------------------------------------------
# 3. Message Constraints
# --------------------------------------------------

def message_constraints(run, example):

    prediction, _, _, _ = get_data(run, example)

    action = prediction.get("action")
    message = prediction.get("message", "")

    if not isinstance(message, str):
        score = False

    elif action == "ask_followup":
        score = bool(message.strip())

    else:
        score = not message.strip()

    return {
        "key": "message_constraints",
        "score": score,
        "comment": f"Action: {action}; Message: {message}"
    }


# --------------------------------------------------
# 4. Question Limit
# --------------------------------------------------

def question_limit(run, example):

    prediction, _, _, _ = get_data(run, example)

    action = prediction.get("action")
    message = prediction.get("message", "")

    if action != "ask_followup":
        return {
            "key": "question_limit",
            "score": True,
            "comment": "No follow-up questions generated."
        }

    question_count = message.count("?")

    score = 1 <= question_count <= 2

    return {
        "key": "question_limit",
        "score": score,
        "comment": f"Detected question marks: {question_count}"
    }


# --------------------------------------------------
# 5. Decision Priority
# --------------------------------------------------

def decision_priority_correctness(run, example):

    prediction, _, inputs, _ = get_data(run, example)

    action = prediction.get("action")

    escalation = inputs.get("escalation")
    resolution = inputs.get("resolution_status")
    satisfaction = inputs.get("customer_satisfaction")

    checks = {}

    if escalation is True:
        checks["escalation_has_priority"] = action == "escalate"

    if resolution == "resolved" and satisfaction == "satisfied":
        checks["confirmed_resolution_exits"] = action == "exit"

    if resolution == "resolved" and satisfaction == "unclear":
        checks["unclear_satisfaction_not_exited"] = action != "exit"

    score = all(checks.values()) if checks else True

    return {
        "key": "decision_priority_correctness",
        "score": score,
        "comment": f"Checks: {checks}"
    }