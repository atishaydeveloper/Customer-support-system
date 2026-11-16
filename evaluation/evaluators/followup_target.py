from customer_support.workflow import followup


def followup_target(inputs):

    state = {
        "context": inputs.get("context", []),
        "severity": inputs["severity"],
        "gaps": inputs.get("gaps", []),
        "collected_information": inputs.get(
            "collected_information", {}
        ),
        "unavailable_information": inputs.get(
            "unavailable_information", []
        ),
        "asked_questions": inputs.get("asked_questions", []),
        "customer_effort": inputs.get(
            "customer_effort", "moderate"
        ),
        "customer_satisfaction": inputs["customer_satisfaction"],
        "resolution_status": inputs["resolution_status"],
        "escalation": inputs["escalation"]
    }

    result = followup(state)

    return {
        "action": result["action"],
        "message": (
            result["context"][-1]["message"]
        )
    }