import os
import json
from dotenv import load_dotenv
from typing import Annotated, List, Dict, Any, TypedDict
import re
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage
from .llm import invoke_llm, invoke_reasoner, solution_model, image_analyser
from .mail import send_email
from .utils import verify_email, verify_name, load_prompt, image_encoder
from .knowledge_base.rag import search_documents

load_dotenv()

tools = [search_documents]

solution_llm = solution_model.bind_tools(tools)

tool_node = ToolNode(tools, messages_key="agent_messages")

class State(TypedDict):
    # Customer information
    name: str
    email: str

    # Customer-visible conversation
    messages: Annotated[list, add_messages]
    artifacts: list

    # Internal agent context
    context: list

    # Intent classification
    intent: str

    # Reasoner output
    reasoning: str
    severity: int
    gaps: list
    escalation: bool
    customer_satisfaction: str
    resolution_status: str
    status: str

    # Follow-up output
    action: str

    # Solution Builder output
    solution: str

    # Internal LLM and tool interaction history
    agent_messages: Annotated[list, add_messages]

    # Diagnostic information
    collected_information: dict
    unavailable_information: list
    asked_questions: list

    # Customer interaction
    customer_effort: str

def get_customer_info(state: State) -> dict:
    if state.get("name") and state.get("email"):
        return {}

    name = input("Please enter your name: ").strip()

    while not verify_name(name):
        print("Invalid name. Please enter a valid name.")
        name = input("Please enter your name: ").strip()

    email = input("Please enter your email: ").strip()

    while not verify_email(email):
        print("Invalid email. Please enter a valid email.")
        email = input("Please enter your email: ").strip()

    return {
        "name": name,
        "email": email
    }


def get_customer_input(state: State) -> dict:
    query = input("Please enter your query: ").strip()

    while not query:
        print("Query cannot be empty.")
        query = input("Please enter your query: ").strip()

    while len(query) > 500:
        print("Query is too long. Maximum 500 characters.")
        query = input("Please enter your query: ").strip()

    image_path = input(
        "Please attach a Screenshot path if any (optional): "
    ).strip()

    updates = {
        "messages": [HumanMessage(content=query)],
        "context": state.get("context", []) + [
            {
                "agent": "customer",
                "message": query
            }
        ]
    }

    if image_path:
        image_path = Path(image_path)

        if not image_path.is_file():
            print("Invalid image path.")
            return get_customer_input(state)

        encoded_image = image_encoder(image_path)
        analysed_image = image_analyser(encoded_image)
        updates["context"] = updates["context"] + [
            {
                "agent": "image_analyser",
                "type": "image_analysis",
                "message": "Analysis of the screenshot provided by the user" + analysed_image
            }
        ]
        updates["artifacts"] = state.get("artifacts", []) + [encoded_image]

    return updates

def intent_classifier(state: State) -> dict:

    query = state["messages"][-1].content

    prompt = f"""
    Classify the customer's query into exactly one of these categories:

    1. Billing
    2. Technical Support
    3. General Inquiry

    Definitions:
    - Billing: Payments, refunds, invoices, orders, subscriptions,
      transaction failures, and payment-related issues.
    - Technical Support: Login problems, account access, website errors,
      application issues, and technical difficulties.
    - General Inquiry: General questions about products, services,
      policies, and website information.

    Customer Query:
    {query}

    Return ONLY valid JSON in this format:

    {{
        "intent": "Billing",
        "reasoning": "The customer is reporting a failed payment."
    }}
    """
    response = invoke_llm(prompt)

    result = json.loads(response)

    valid_intents = {
        "Billing",
        "Technical Support",
        "General Inquiry"
    }

    intent = result.get("intent")
    reasoning = result.get("reasoning", "")

    if intent not in valid_intents:
        intent = "Unsupported"
        reasoning = "The query could not be classified into a supported category."

    return {
        "intent": intent,
        "reasoning": reasoning,
        "context": state.get("context", []) + [
            {
                "agent": "intent_classifier",
                "intent": intent,
                "reasoning": reasoning
            }
        ]
    }

def unsupported_intent_handler(state: State) -> dict:

    message = (
        "I'm sorry, but I couldn't determine the category of your request. "
        "I can assist with billing issues, technical support, and general "
        "questions about Crackers. Could you please rephrase your query?"
    )

    return {
        "messages": [AIMessage(content=message)],
        "context": state.get("context", []) + [
            {
                "agent": "unsupported_intent_handler",
                "reasoning": "The customer query could not be assigned to a supported intent."
            }
        ]
    }

def router(state: State) -> str:
    intent = state.get("intent")

    routes = {
        "Billing": "reasoner",
        "Technical Support": "reasoner",
        "General Inquiry": "general_inquiry_handler"
    }

    return routes.get(intent, "unsupported_intent_handler")

def general_inquiry_handler(state: State) -> dict:
    print("Handling general inquiry...")

    query = state["messages"][-1].content
    context = state.get("context", [])

    retrieve_context = search_documents.invoke({
        "query": query
    })
    prompt = f"Customer Name: {state['name']}\nCustomer Conversation context: {context}\nLatest Customer Query: {query}\nRetrieved Company Documentation: {retrieve_context}\n\nPlease provide a response to the customer's general inquiry. Use the context provided to ensure the response is accurate and grounded in the company's internal customer support documentation. The response should be polite, professional, and helpful. If the query is irrelevant or spammy, politely inform the user that your role is to provide support for the company's products and services and you cannot assist with unrelated matters. Use the retrieved context when its relevant to the user's query. If the context is not relevant, do not use it in your response."

    response = invoke_llm(prompt)

    print(f"Assistant: {response}")
    return {
        "messages": [AIMessage(content=response)],
        "context": context + [
            {
                "agent": "general_inquiry_handler",
                "message": response
            }
        ]
    }

def reasoner(state: State) -> dict:
    print("reasoning...")

    prompt = load_prompt(
        "reasoner_prompt",
        name=state["name"],
        intent=state["intent"],
        context=state.get("context", []),
        collected_information=state.get("collected_information", {}),
        unavailable_information=state.get("unavailable_information", []),
        asked_questions=state.get("asked_questions", []),
        customer_effort=state.get("customer_effort", "moderate")
    )

    response = invoke_reasoner(prompt)

    # Handle either a string or an AIMessage response
    if hasattr(response, "content"):
        response = response.content

    result = json.loads(response)

    severity = result["severity"]
    gaps = result["gaps"]
    reasoning = result["reasoning"]
    escalation = result["escalation"]
    customer_satisfaction = result["customer_satisfaction"]
    resolution_status = result["resolution_status"]
    collected_information = result["collected_information"]
    unavailable_information = result["unavailable_information"]
    customer_effort = result["customer_effort"]

    # Validate the response
    if type(severity) is not int or severity not in range(1, 6):
        raise ValueError("Invalid severity returned by reasoner.")

    if not isinstance(gaps, list):
        raise ValueError("Reasoner gaps must be a list.")

    if not isinstance(escalation, bool):
        raise ValueError("Escalation must be a boolean.")

    if customer_satisfaction not in {
        "satisfied", "dissatisfied", "unclear"
    }:
        raise ValueError("Invalid customer satisfaction value.")

    if resolution_status not in {
        "resolved", "unresolved", "unclear"
    }:
        raise ValueError("Invalid resolution status.")

    if not isinstance(collected_information, dict):
        raise ValueError("Collected information must be a dictionary.")

    if not isinstance(unavailable_information, list):
        raise ValueError("Unavailable information must be a list.")

    if customer_effort not in {"low", "moderate", "high"}:
        raise ValueError("Invalid customer effort value.")

    return {
        "severity": severity,
        "gaps": gaps,
        "reasoning": reasoning,
        "escalation": escalation,
        "customer_satisfaction": customer_satisfaction,
        "resolution_status": resolution_status,
        "collected_information": collected_information,
        "unavailable_information": unavailable_information,
        "customer_effort": customer_effort,

        "context": state.get("context", []) + [
            {
                "agent": "reasoner",
                "reasoning": reasoning,
                "severity": severity,
                "gaps": gaps,
                "escalation": escalation,
                "customer_satisfaction": customer_satisfaction,
                "resolution_status": resolution_status
            }
        ]
    }


def followup(state: State) -> dict:

    prompt = load_prompt(
        "followup_prompt",
        context=state.get("context", []),
        severity=state["severity"],
        gaps=state.get("gaps", []),
        collected_information=state.get("collected_information", {}),
        unavailable_information=state.get("unavailable_information", []),
        asked_questions=state.get("asked_questions", []),
        customer_effort=state.get("customer_effort", "moderate"),
        customer_satisfaction=state["customer_satisfaction"],
        resolution_status=state["resolution_status"],
        escalation=state["escalation"]
    )

    response = invoke_llm(prompt)

    if hasattr(response, "content"):
        response = response.content

    result = json.loads(response)

    if not isinstance(result, dict):
        raise ValueError("Follow-up response must be a JSON object.")

    if "action" not in result or "message" not in result:
        raise ValueError("Follow-up response must contain action and message.")

    action = result["action"]
    message = result["message"]

    valid_actions = {
        "ask_followup",
        "proceed",
        "escalate",
        "exit"
    }

    if action not in valid_actions:
        raise ValueError(f"Invalid follow-up action: {action}")

    if not isinstance(message, str):
        raise ValueError("Follow-up message must be a string.")

    if action == "ask_followup" and not message.strip():
        raise ValueError("Follow-up message cannot be empty.")

    if action != "ask_followup" and message.strip():
        raise ValueError(
            f"Message must be empty when action is '{action}'."
        )

    update = {
        "action": action,
        "context": state.get("context", []) + [
            {
                "agent": "followup",
                "action": action,
                "message": message
            }
        ]
    }

    if action == "ask_followup":

        update["messages"] = [AIMessage(content=message)]

        update["asked_questions"] = (
            state.get("asked_questions", []) + [message]
        )

        print(f"Assistant: {message}")

    return update

def followup_router(state: State) -> str:

    action = state["action"]

    if action == "ask_followup":
        return "wait_for_customer"

    if action == "proceed":
        return "solution_builder"

    if action == "escalate":
        return escalation_router(state)

    if action == "exit":
        return "end"

    raise ValueError(f"Unexpected action: {action}")

def solution_builder(state: State) -> dict:

    agent_messages = state.get("agent_messages", [])

    if agent_messages and agent_messages[-1].type == "tool":
        messages = agent_messages
        new_messages = []

    else:
        query = state["messages"][-1].content

        prompt = load_prompt(
            "solution_builder_prompt",
            name=state["name"],
            intent=state["intent"],
            query=query,
            context=state.get("context", []),
            collected_information=state.get("collected_information", {}),
            unavailable_information=state.get("unavailable_information", []),
            asked_questions=state.get("asked_questions", []),
            gaps=state.get("gaps", []),
            severity=state.get("severity", 1),
            customer_effort=state.get("customer_effort", "moderate")
        )

        human_message = HumanMessage(content=prompt)

        messages = agent_messages + [human_message]
        new_messages = [human_message]

    response = solution_llm.invoke(messages)

    return {
        "agent_messages": new_messages + [response]
    }

def solution_router(state:State) -> str:
    last_message = state["agent_messages"][-1]

    if last_message.tool_calls:
        return "tools"
    return "solution_complete"

def solution_complete(state: State) -> dict:
    content = state["agent_messages"][-1].content
    if isinstance(content, str):
        response = content

    elif isinstance(content, list):
        response = "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )

    else:
        raise ValueError("Unexpected solution response format.")

    if not response.strip():
        raise ValueError("Solution Builder returned an empty response.")

    print(f"Assistant: {response}")

    return {
        "solution": response,
        "messages": [
            AIMessage(content=response)
        ],
        "context": state.get("context", []) + [
            {
                "agent": "solution_builder",
                "solution": response
            }
        ]
    }

def escalation_router(state:State) -> str:
    intent = state.get("intent")
    if intent == "Billing":
        return "billing_handler"
    elif intent == "Technical Support":
        return "technical_support_handler"
    else:
        raise ValueError(f"Unknown intent: {intent}")

def wait_for_customer(state: State) -> dict:
    query = input("\nPlease enter your response: ").strip()

    while not query:
        print("Response cannot be empty.")
        query = input("\nPlease enter your response: ").strip()

    while len(query)>500:
        print("Response cannot be more than 500 characters.")
        query = input("\nPlease enter your response: ").strip()

    image_path = input(
        "Please attach a Screenshot path if any (optional): "
    ).strip()

    updates = {
        "messages": [HumanMessage(content=query)],
        "context": state.get("context", []) + [
            {
                "agent": "customer",
                "message": query
            }
        ]
    }

    if image_path:
        image_path = Path(image_path)

        if not image_path.is_file():
            print("Invalid image path.")
            return get_customer_input(state)

        encoded_image = image_encoder(image_path)
        analysed_image = image_analyser(encoded_image)
        updates["context"] = updates["context"] + [
            {
                "agent": "image_analyser",
                "type": "image_analysis",
                "message": "Analysis of the screenshot provided by the user" + analysed_image
            }
        ]
        updates["artifacts"] = state.get("artifacts", []) + [encoded_image]

    return updates

def reasoner_route(state: State) -> str:
    if state.get("escalation"):
        return escalation_router(state)

    return "followup"

def build_escalation_context(state: State) -> dict:
    conversation=[]

    for message in state.get("messages", []):
        role = (
            "Customer"
            if isinstance(message, HumanMessage)
            else "Assistant"
        )

        conversation.append({"role": role, "content": message.content})

    return {
        "customer_name": state["name"],
        "customer_email": state["email"],
        "intent": state["intent"],
        "conversation_history": conversation,
        "reasoner_assessment":{
            "reasoning": state["reasoning"],
            "severity": state["severity"],
            "gaps": state["gaps"],
            "resolution_status": state["resolution_status"]
        }
    }

def billing_handler(state: State) -> dict:
    print("Handling billing query...")
    escalation_context = build_escalation_context(state)
    prompt = f"""
        You are preparing an escalation email for the billing support team.

        Customer Information and Issue Context:
        {json.dumps(escalation_context, indent=2)}

        Instructions:
        - Summarize the customer's original issue.
        - Include relevant troubleshooting already performed.
        - Explain why the issue requires human intervention.
        - Mention any missing information that may help the billing team.
        - Inform the customer that the billing team will reach out shortly.
        - Address the customer by name.
        - Maintain a polite and professional tone.

        Return ONLY valid JSON:

        {{
            "subject": "Email Subject",
            "body": "Email Body"
        }}
    """
    response = invoke_llm(prompt)
    result = json.loads(response)
    subject = result["subject"]
    body = result["body"]
    send_email(to_email=state['email'], subject=subject, body=body)
    print(f"A ticket has been raised for your query. Please check your email for updates.")
    return {
        "status": "escalated",
        "messages": [
            AIMessage(content="Your issue has been escalated to our support team. Please check your email for confirmation.")
        ],
        "context": state.get("context", []) + [
            {
                "agent": "billing_handler",
                "status": "escalated"
            }
        ]
    }

def technical_support_handler(state: State) -> dict:
    print("Handling technical support query...")
    escalation_context = build_escalation_context(state)
    prompt = f"""
        You are preparing an escalation email for the technical support team.

        Customer Information and Issue Context:
        {json.dumps(escalation_context, indent=2)}

        Instructions:
        - Summarize the customer's original issue.
        - Include relevant troubleshooting already performed.
        - Explain why the issue requires human intervention.
        - Mention any missing information that may help the technical support team.
        - Inform the customer that the technical support team will reach out shortly.
        - Address the customer by name.
        - Maintain a polite and professional tone.

        Return ONLY valid JSON:

        {{
            "subject": "Email Subject",
            "body": "Email Body"
        }}
    """
    response = invoke_llm(prompt)
    result = json.loads(response)
    subject = result["subject"]
    body = result["body"]
    send_email(to_email=state['email'], subject=subject, body=body)
    print(f"A ticket has been raised for your query. Please check your email for updates.")
    return {
            "status": "escalated",
            "messages": [
                AIMessage(content="Your issue has been escalated to our support team. Please check your email for confirmation.")
            ],
            "context": state.get("context", []) + [
                {
                    "agent": "technical_support_handler",
                    "status": "escalated"
                }
            ]
        }

builder = StateGraph(State)

builder.add_node("get_customer_info", get_customer_info)
builder.add_node("get_customer_input", get_customer_input)

builder.add_node("intent_classifier", intent_classifier)
builder.add_node("general_inquiry_handler", general_inquiry_handler)
builder.add_node("unsupported_intent_handler", unsupported_intent_handler)

builder.add_node("reasoner", reasoner)
builder.add_node("followup", followup)

builder.add_node("solution_builder", solution_builder)
builder.add_node("tools", tool_node)
builder.add_node("solution_complete", solution_complete)

builder.add_node("wait_for_customer", wait_for_customer)

builder.add_node("escalation_router", escalation_router)
builder.add_node("billing_handler", billing_handler)
builder.add_node("technical_support_handler", technical_support_handler)


builder.add_edge(START, "get_customer_info")
builder.add_edge("get_customer_info", "get_customer_input")
builder.add_edge("get_customer_input", "intent_classifier")
builder.add_conditional_edges(
    "intent_classifier",
    router,
    {
        "reasoner": "reasoner",
        "general_inquiry_handler": "general_inquiry_handler",
        "unsupported_intent_handler": "unsupported_intent_handler"
    }
)
builder.add_edge("unsupported_intent_handler", "get_customer_input")
builder.add_edge("general_inquiry_handler", "get_customer_input")
builder.add_conditional_edges(
    "reasoner",
    reasoner_route,
    {
        "billing_handler": "billing_handler",
        "technical_support_handler": "technical_support_handler",
        "followup": "followup"
    }
)
builder.add_conditional_edges(
    "followup",
    followup_router,
    {
        "wait_for_customer": "wait_for_customer",
        "solution_builder": "solution_builder",
        "escalation_router": "escalation_router",
        "end": END
    }
)
builder.add_conditional_edges(
    "solution_builder",
    solution_router,
    {
        "tools": "tools",
        "solution_complete": "solution_complete"
    }
)
builder.add_edge("tools","solution_builder")
builder.add_edge("solution_complete", "wait_for_customer")
builder.add_edge("wait_for_customer", "reasoner")
builder.add_conditional_edges(
    "escalation_router",
    escalation_router,
    {
        "billing_handler": "billing_handler",
        "technical_support_handler": "technical_support_handler"
    }
)

builder.add_edge("billing_handler", END)
builder.add_edge("technical_support_handler", END)


graph = builder.compile()

if __name__ == "__main__":
    result = graph.invoke({})
    print(f"Final Result: {result['messages'][-1].content}")
