from langgraph.graph import StateGraph, START, END

from customer_support.workflow import (
    State,
    intent_classifier,
    general_inquiry_handler,
    unsupported_intent_handler,
    reasoner,
    followup,
    retrieval_query_generator,
    solution_curator,
    solution_builder,
    billing_handler,
    technical_support_handler,
    router,
    reasoner_route,
    escalation_router,
)

from customer_support.api.services.chat_service import (
    api_wait_for_customer,
)



def api_followup_router(state: State) -> str:
    """
    API-specific routing after the Follow-up Agent.
    """

    action = state["action"]

    if action == "ask_followup":
        return "api_wait_for_customer"

    if action == "proceed":
        return "retrieval_query_generator"

    if action == "escalate":
        return escalation_router(state)

    if action == "exit":
        return "end"


    raise ValueError(f"unexpected follow-up action: {action}")


def build_api_graph(checkpointer):

    builder = StateGraph(State)

    # Existing agent nodes
    builder.add_node("intent_classifier", intent_classifier)
    builder.add_node("general_inquiry_handler", general_inquiry_handler)
    builder.add_node("unsupported_intent_handler", unsupported_intent_handler)

    builder.add_node("reasoner", reasoner)
    builder.add_node("followup", followup)

    builder.add_node("retrieval_query_generator", retrieval_query_generator)
    builder.add_node("solution_curator", solution_curator)
    builder.add_node("solution_builder", solution_builder)

    builder.add_node("billing_handler", billing_handler)
    builder.add_node("technical_support_handler", technical_support_handler)

    # API-specific interaction node
    builder.add_node("api_wait_for_customer", api_wait_for_customer)

    # Entry point
    builder.add_edge(START, "intent_classifier")

    # Intent routing
    builder.add_conditional_edges(
        "intent_classifier",
        router,
        {
            "reasoner": "reasoner",
            "general_inquiry_handler": "general_inquiry_handler",
            "unsupported_intent_handler": "unsupported_intent_handler",
        }
    )

    # General inquiry and unsupported requests finish this execution
    builder.add_edge("general_inquiry_handler", END)
    builder.add_edge("unsupported_intent_handler", END)

    # Reasoner routing
    builder.add_conditional_edges(
        "reasoner",
        reasoner_route,
        {
            "billing_handler": "billing_handler",
            "technical_support_handler": "technical_support_handler",
            "followup": "followup",
        }
    )

    # Follow-up routing
    builder.add_conditional_edges(
        "followup",
        api_followup_router,
        {
            "api_wait_for_customer": "api_wait_for_customer",
            "retrieval_query_generator": "retrieval_query_generator",
            "billing_handler": "billing_handler",
            "technical_support_handler": "technical_support_handler",
            "end": END,
        }
    )

    # Resume reasoning after receiving customer input
    builder.add_edge("api_wait_for_customer", "reasoner")

    # Retrieval pipeline
    builder.add_edge(
        "retrieval_query_generator",
        "solution_curator"
    )

    builder.add_edge(
        "solution_curator",
        "solution_builder"
    )

    # API returns the generated solution
    builder.add_edge("solution_builder", "api_wait_for_customer")

    # Escalation handlers
    builder.add_edge("billing_handler", END)
    builder.add_edge("technical_support_handler", END)

    return builder.compile(checkpointer=checkpointer)


api_graph = None