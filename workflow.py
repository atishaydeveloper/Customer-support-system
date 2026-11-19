import os
import json
from dotenv import load_dotenv
from typing import Annotated, List, Dict, Any, TypedDict
import re
from dataclasses import asdict
from enum import Enum
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage
from .llm import invoke_llm, invoke_reasoner, solution_model, image_analyser, invoke_structured_llm
from .mail import send_email
from .utils import verify_email, verify_name, load_prompt, image_encoder
from .knowledge_base.rag import search_documents
from .retrieval.evidence import main as retrieve_evidence_sheet, EvidenceSheet, apply_curator_assessment
from customer_support.schemas.solution_curator import SolutionCuratorOutput
from customer_support.schemas.retrieval_query import RetrievalQueryOutput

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

    # vector search query
    search_query: str

    # Solution Curator output
    evidence_sheet: EvidenceSheet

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
        # updates["artifacts"] = state.get("artifacts", []) + [encoded_image]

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
        return "retrieval_query_generator"

    if action == "escalate":
        return escalation_router(state)

    if action == "exit":
        return "end"

    raise ValueError(f"Unexpected action: {action}")

def serialize_messages(messages: list) -> list[dict]:

    serialized = []

    for message in messages:

        if hasattr(message, "type"):
            role = message.type
            content = message.content

        else:
            role = message.get("role", "unknown")
            content = message.get("content", "")

        if role == "human":
            role = "user"
        elif role == "ai":
            role = "assistant"

        serialized.append({
            "role": role,
            "content": content
        })

    return serialized

def serialize_evidence_sheet(evidence_sheet) -> str:

    evidence_data = asdict(evidence_sheet)

    return json.dumps(
        evidence_data,
        indent=2,
        default=lambda value: (
            value.value if isinstance(value, Enum) else str(value)
        )
    )

def build_solution_curator_prompt(
    state: State,
    evidence_sheet
) -> str:

    messages = serialize_messages(
        state.get("messages", [])
    )

    # Extract the latest customer query
    customer_query = next(
        (
            message["content"]
            for message in reversed(messages)
            if message["role"] == "user"
        ),
        None
    )

    if not customer_query:
        raise ValueError("Customer query not found in conversation.")

    # Prepare the structured Reasoner assessment
    reasoner_assessment = {
        "identified_gaps": state.get("gaps", []),
        "collected_information": state.get(
            "collected_information", {}
        ),
        "unavailable_information": state.get(
            "unavailable_information", []
        ),
        "resolution_status": state.get("resolution_status")
    }

    # Prepare the Follow-up Agent decision
    followup_decision = {
        "action": state.get("action")
    }

    # Serialize the evidence sheet
    evidence_data = json.loads(
        serialize_evidence_sheet(evidence_sheet)
    )

    # Only eligible evidence should be assessed
    eligible_ids = {
        chunk.chunk_id
        for chunk in evidence_sheet.eligible_evidence
    }

    evidence_data["evidence"] = [
        chunk
        for chunk in evidence_data["evidence"]
        if chunk["chunk_id"] in eligible_ids
    ]

    curator_input = {
        "customer_query": customer_query,
        "conversation_history": messages,
        "reasoner_assessment": reasoner_assessment,
        "followup_decision": followup_decision,
        "retrieval_query": state.get("search_query"),
        "evidence_sheet": evidence_data
    }

    prompt = f"""
        You are the Solution Curator in Crackers' multi-agent
        customer support system.

        Your responsibility is to assess retrieved evidence and
        determine how well it supports answering the customer's query.

        You must perform four tasks.

        TASK 1: CHUNK-LEVEL RELEVANCE ASSESSMENT

        Assess every eligible evidence chunk independently.

        Determine whether its content contributes to answering
        the customer's original query.

        Use:
        - relevant
        - partially_relevant
        - irrelevant

        TASK 2: CHUNK-LEVEL APPLICABILITY ASSESSMENT

        Determine whether the information in each chunk applies
        to the customer's actual situation, considering the
        conversation history and Reasoner's assessment.

        Use:
        - applicable
        - partially_applicable
        - not_applicable
        - insufficient_context

        Relevance and applicability are independent assessments.
        A chunk can be relevant but have insufficient context
        to determine whether its information applies.

        TASK 3: IDENTIFY KNOWLEDGE GAPS

        Identify information required to answer the customer's
        query that is missing from the available evidence.

        Consider whether the missing information concerns:
        - Company policies or procedures.
        - Customer-specific information.
        - Live or dynamic operational information.
        - Technical details necessary to resolve the issue.

        Do not repeat the Reasoner's customer-information gaps
        unless they also represent gaps in the available evidence.

        TASK 4: IDENTIFY UNSUPPORTED PROCEDURES

        Identify company-specific actions, procedures, commitments,
        or policy claims that cannot be established from the
        available evidence.

        Important distinctions:
        - Missing evidence does not mean a procedure is prohibited.
        - Do not invent company policies.
        - Do not infer authorization for an action from general
        technical knowledge.
        - Do not label a procedure unsupported if the evidence
        explicitly establishes it.

        GENERAL RULES

        1. Assess every eligible evidence chunk exactly once.
        2. Use the original customer query as the primary reference.
        3. Use conversation history to understand the customer's
        actual circumstances.
        4. Use the Reasoner's structured assessment as diagnostic
        context, not as a replacement for evidence.
        5. Do not modify or invent evidence content.
        6. Do not treat retrieval scores as probabilities or
        confidence values.
        7. Do not make escalation decisions.
        8. Do not generate a customer-facing response.
        9. Do not treat the retrieval query as the customer's
        original question.
        10. Provide concise, evidence-grounded assessment reasons.

        INPUT DATA:

        {json.dumps(curator_input, indent=2, ensure_ascii=False)}
    """

    return prompt

def build_retrieval_query_prompt(state: State) -> str:

    # 1. Serialize conversation history
    messages = serialize_messages(
        state.get("messages", [])
    )

    # 2. Extract the original customer query
    customer_query = next(
        (
            message["content"]
            for message in messages
            if message["role"] == "user"
        ),
        None
    )

    if not customer_query:
        raise ValueError(
            "Customer query not found in conversation."
        )

    # 3. Collect relevant structured context
    diagnostic_context = {
        "intent": state.get("intent"),
        "collected_information": state.get(
            "collected_information", {}
        ),
    }

    # 4. Prepare generator input
    generator_input = {
        "customer_query": customer_query,
        "conversation_history": messages,
        "diagnostic_context": diagnostic_context,
    }

    # 5. Construct prompt
    prompt = f"""
        You are the Retrieval Query Generator in Crackers'
        multi-agent customer support system.

        Your responsibility is to transform the customer's
        original issue and relevant conversation details into
        ONE focused query for the company knowledge base.

        INPUT:

        {json.dumps(generator_input, indent=2, ensure_ascii=False)}

        INSTRUCTIONS:

        1. Treat the original customer query as the primary
           description of the issue.

        2. Use subsequent conversation messages to incorporate
           relevant clarifications and customer-provided facts.

        3. Preserve the actual problem, important error messages,
           affected functionality, and relevant environmental details.

        4. Identify the underlying knowledge-base subject,
           such as account authentication, order cancellation,
           refund processing, or delivery issues.

        5. Generate a concise search query containing only
           information that helps retrieve relevant KB content.

        6. Prioritize the customer's actual issue over
           secondary diagnostic details.

        7. Do not introduce assumptions or unreported facts.

        8. Do not generate speculative troubleshooting procedures,
           diagnostic checklists, investigation plans, or
           hypothetical root causes.

        9. Do not expand the query with technical concepts
           unless they are directly relevant to the reported issue.

        10. Do not generate multiple queries.

        11. Do not answer the customer's question.

        12. Do not invent or infer company policies.

        IMPORTANT:

        - The query is intended for knowledge-base retrieval,
          not technical investigation.
        - Conversation history provides context; it must not
          replace the original customer issue.
        - Include relevant customer-provided details, but
          exclude information that does not improve retrieval.
        - Return only the structured output matching the
          supplied schema.

        Generate one focused retrieval query.
    """

    return prompt

def retrieval_query_generator(state: State) -> dict:

    print("Generating retrieval query...")

    # 1. Ensure the workflow is allowed to proceed
    if state.get("action") != "proceed":
        raise ValueError(
            "Retrieval Query Generator can only run when "
            "the Follow-up Agent action is 'proceed'."
        )

    # 2. Build the prompt
    prompt = build_retrieval_query_prompt(state)

    # 3. Generate structured output
    result = invoke_structured_llm(
        prompt=prompt,
        output_model=RetrievalQueryOutput
    )

    # 4. Extract and validate the search query
    search_query = result.search_query.strip()

    if not search_query:
        raise ValueError(
            "Retrieval Query Generator returned an empty query."
        )
    if len(search_query) > 500:
        raise ValueError(
            "Retrieval Query Generator produced an excessively long query."
        )

    print(f"Generated search query: {search_query}")

    # 5. Update workflow state
    return {
        "search_query": search_query,

        "context": state.get("context", []) + [
            {
                "agent": "retrieval_query_generator",
                "search_query": search_query
            }
        ]
    }

def solution_curator(state: State) -> dict:

    print("Running Solution Curator...")

    # 1. Ensure the workflow is allowed to proceed
    if state.get("action") != "proceed":
        raise ValueError(
            "Solution Curator can only run when "
            "the Follow-up Agent action is 'proceed'."
        )

    # 2. Get the retrieval query
    search_query = state.get("search_query")

    if not search_query or not search_query.strip():
        raise ValueError(
            "Search query is missing. "
            "Retrieval Query Generator must run first."
        )

    # 3. Retrieve and validate evidence
    evidence_sheet = retrieve_evidence_sheet(search_query)

    # 4. Handle the case where no eligible evidence exists
    if not evidence_sheet.eligible_evidence:
        evidence_sheet.knowledge_gaps.append(
            "No eligible evidence was available for assessment."
        )

        return {
            "evidence_sheet": evidence_sheet
        }

    # 5. Build the Solution Curator prompt
    prompt = build_solution_curator_prompt(
        state=state,
        evidence_sheet=evidence_sheet
    )

    # 6. Invoke LLM with structured output
    assessment = invoke_structured_llm(
        prompt=prompt,
        output_model=SolutionCuratorOutput
    )

    # 7. Apply the assessment to retrieved evidence
    evidence_sheet = apply_curator_assessment(
        evidence_sheet=evidence_sheet,
        assessment=assessment
    )

    print("Solution Curator assessment completed.")

    return {
        "evidence_sheet": evidence_sheet
    }

def solution_builder(state: State) -> dict:

    print("Generating customer support solution...")

    # 1. Extract conversation history
    conversation = serialize_messages(
        state.get("messages", [])
    )

    # 2. Extract the latest customer query
    query = next(
        (
            message["content"]
            for message in reversed(conversation)
            if message["role"] == "user"
        ),
        None
    )

    if not query:
        raise ValueError("Customer query not found.")

    # 3. Retrieve the assessed Evidence Sheet
    evidence_sheet = state.get("evidence_sheet")

    if evidence_sheet is None:
        raise ValueError("Evidence Sheet is missing.")

    # 4. Serialize the Evidence Sheet
    evidence_data = json.loads(
        serialize_evidence_sheet(evidence_sheet)
    )

    # 5. Filter evidence for solution generation
    evidence_data["evidence"] = [
        chunk
        for chunk in evidence_data["evidence"]
        if (
            chunk["validation_status"] in ("valid", "warning")
            and chunk["relevance"] in (
                "relevant",
                "partially_relevant"
            )
            and chunk["applicability"] in (
                "applicable",
                "partially_applicable",
                "insufficient_context"
            )
        )
    ]

    # 6. Build the Solution Builder prompt
    prompt = load_prompt(
        "solution_builder_prompt",
        query=query,
        conversation_history=json.dumps(
            conversation,
            indent=2,
            ensure_ascii=False
        ),
        evidence_sheet=json.dumps(
            evidence_data,
            indent=2,
            ensure_ascii=False
        )
    )

    # 7. Invoke the LLM
    response = invoke_llm(prompt)

    if not isinstance(response, str) or not response.strip():
        raise ValueError(
            "Solution Builder returned an empty or invalid response."
        )

    response = response.strip()

    print("Solution generated successfully.")
    print(f"Assistant: {response}")

    # 8. Update workflow state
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

builder.add_node("retrieval_query_generator", retrieval_query_generator)
builder.add_node("solution_curator", solution_curator)

builder.add_node("solution_builder", solution_builder)

builder.add_node("wait_for_customer", wait_for_customer)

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
        "retrieval_query_generator": "retrieval_query_generator",
        "billing_handler": "billing_handler",
        "technical_support_handler": "technical_support_handler",
        "end": END
    }
)
builder.add_edge(
    "retrieval_query_generator",
    "solution_curator"
)

builder.add_edge(
    "solution_curator",
    "solution_builder"
)


builder.add_edge("solution_builder", "wait_for_customer")
builder.add_edge("wait_for_customer", "reasoner")

builder.add_edge("billing_handler", END)
builder.add_edge("technical_support_handler", END)


graph = builder.compile()

if __name__ == "__main__":
    result = graph.invoke({})
    print(f"Final Result: {result['messages'][-1].content}")
