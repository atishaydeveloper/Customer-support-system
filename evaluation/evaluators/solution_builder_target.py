from langchain_core.messages import HumanMessage
from customer_support.workflow import (
    solution_builder,
    search_documents
)


def solution_builder_target(inputs):

    state = {
        "name": inputs["name"],
        "intent": inputs["intent"],

        "messages": [
            HumanMessage(content=inputs["query"])
        ],

        "context": inputs.get("context", []),

        "collected_information": inputs.get(
            "collected_information", {}
        ),

        "unavailable_information": inputs.get(
            "unavailable_information", []
        ),

        "asked_questions": inputs.get(
            "asked_questions", []
        ),

        "gaps": inputs.get("gaps", []),

        "severity": inputs.get("severity", 1),

        "customer_effort": inputs.get(
            "customer_effort", "moderate"
        ),

        "agent_messages": []
    }

    max_iterations = 5

    for _ in range(max_iterations):

        result = solution_builder(state)

        state["agent_messages"].extend(
            result.get("agent_messages", [])
        )

        last_message = state["agent_messages"][-1]

        if not last_message.tool_calls:
            break

        tool_calls = last_message.tool_calls

        for tool_call in tool_calls:

            if tool_call["name"] != "search_documents":
                raise ValueError(
                    f"Unexpected tool: {tool_call['name']}"
                )

            tool_result = search_documents.invoke(tool_call)

            state["agent_messages"].append(tool_result)

    else:
        raise RuntimeError(
            "Solution Builder exceeded maximum tool iterations."
        )

    final_message = state["agent_messages"][-1]

    if final_message.tool_calls:
        raise RuntimeError(
            "Solution Builder terminated with pending tool calls."
        )

    # Extract final response
    if isinstance(final_message.content, str):

        solution = final_message.content

    elif isinstance(final_message.content, list):

        solution = "\n".join(
            block["text"]
            for block in final_message.content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )

    else:
        raise ValueError(
            "Unexpected Solution Builder response format."
        )

    # Capture retrieval information
    retrieved_documents = []
    retrieval_queries = []
    tool_call_count = 0

    for message in state["agent_messages"]:

        if getattr(message, "tool_calls", None):

            for tool_call in message.tool_calls:

                if tool_call["name"] == "search_documents":

                    tool_call_count += 1

                    retrieval_queries.append(
                        tool_call["args"].get("query", "")
                    )

        if getattr(message, "type", None) == "tool":

            artifact = getattr(message, "artifact", None)

            if isinstance(artifact, list):
                retrieved_documents.extend(artifact)

    return {
        "solution": solution,
        "retrieved_documents": retrieved_documents,
        "retrieval_queries": retrieval_queries,
        "tool_call_count": tool_call_count
    }