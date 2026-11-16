from typing import Any

# Replace this import with the actual location of your reasoner function.
from customer_support.workflow import reasoner


def reasoner_target(inputs: dict[str, Any]) -> dict[str, Any]:

    state = {
        "name": inputs["name"],
        "intent": inputs["intent"],
        "context": inputs.get("context", []),
        "collected_information": inputs.get(
            "collected_information", {}
        ),
        "unavailable_information": inputs.get(
            "unavailable_information", []
        ),
        "asked_questions": inputs.get("asked_questions", []),
        "customer_effort": inputs.get("customer_effort", "moderate")
    }

    result = reasoner(state)

    return {
        "severity": result["severity"],
        "gaps": result["gaps"],
        "reasoning": result["reasoning"],
        "escalation": result["escalation"],
        "customer_satisfaction": result["customer_satisfaction"],
        "resolution_status": result["resolution_status"],
        "collected_information": result["collected_information"],
        "unavailable_information": result["unavailable_information"],
        "customer_effort": result["customer_effort"]
    }