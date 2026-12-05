import os
import json
import textwrap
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
from .llm import invoke_llm, invoke_llm_streaming, invoke_reasoner, solution_model, image_analyser, invoke_structured_llm
from .mail import send_email
from .utils import verify_email, verify_name, load_prompt, image_encoder
from .knowledge_base.rag import search_documents
from .retrieval.evidence import main as retrieve_evidence_sheet, EvidenceSheet, apply_curator_assessment
from .retrieval.search import search_docs
from customer_support.schemas.solution_curator import SolutionCuratorOutput
from customer_support.schemas.retrieval_query import RetrievalQueryOutput
from langgraph.config import get_stream_writer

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

    # Unified input for the latest customer turn
    customer_input: dict

    original_customer_input: dict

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

    # Multi-tenant company context & dynamic prompt overrides
    company_id: str
    company_info: dict | None
    company_prompts: dict[str, str]


def _get_company_context(state: State) -> tuple[str, dict, str, dict[str, str]]:
    """
    Extract tenant company metadata and rendered prompt overrides from State.
    """
    company_id = state.get("company_id") or "crackers"
    company_info = state.get("company_info") or {}
    if not isinstance(company_info, dict):
        company_info = {}
    company_name = (
        company_info.get("name")
        or ("Crackers" if company_id == "crackers" else company_id.title())
    )
    company_prompts = state.get("company_prompts") or {}
    if not isinstance(company_prompts, dict):
        company_prompts = {}
    return company_id, company_info, company_name, company_prompts


def _with_company_guidance(base_prompt: str, custom_prompt: str | None) -> str:
    """
    Prepend company-specific guidelines configured in Admin Console while
    preserving downstream structured schemas and workflow invariants.
    """
    if isinstance(custom_prompt, str) and custom_prompt.strip():
        return (
            "### Company-Specific Guidelines & Persona\n"
            f"{custom_prompt.strip()}\n\n"
            "### Core Workflow Rules\n"
            f"{base_prompt}"
        )
    return base_prompt


def _parse_llm_json(raw_response: Any) -> dict:
    """
    Parse a JSON object returned by an LLM, tolerating markdown code fences
    (```json ... ```) or minor surrounding commentary.
    """
    if hasattr(raw_response, "content"):
        raw_response = raw_response.content
    if isinstance(raw_response, dict):
        return raw_response
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise ValueError("LLM returned an empty JSON response.")

    text = raw_response.strip()
    fence_match = re.match(
        r"^```(?:json)?\s*(.*?)\s*```$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError(f"LLM response did not contain a valid JSON object: {text[:200]}")
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse LLM JSON output: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ValueError("LLM JSON output must be a JSON object.")
    return parsed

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

def build_intent_classifier_base_prompt(
    company_name: str = "our company",
    query: str = "<customer_query>",
) -> str:
    return textwrap.dedent(f"""
        Classify the customer's query for {company_name} into exactly one of these categories:

        1. Billing
        2. Technical Support
        3. General Inquiry

        Classification Rules:

        - Billing:
        Actual billing-related problems that require investigation or action.
        Examples:
        - Payment failed or was deducted but order was not confirmed.
        - Refund has not been received.
        - Invoice contains an incorrect charge.
        - Subscription payment failed.
        - Customer disputes a transaction.

        - Technical Support:
        Problems involving login, account access, website errors,
        application functionality, or technical difficulties.
        Examples:
        - Customer cannot log in.
        - Website displays an error.
        - Application feature is not working.

        - General Inquiry:
        Questions seeking information about products, services, policies,
        procedures, pricing, payment options, or website information.
        This includes general billing and payment-related questions
        that do not report an actual problem.
        Examples:
        - What payment methods do you accept?
        - What is your refund policy?
        - How long does delivery take?
        - What subscription plans are available?

        Important Classification Rules:
        - Classify based on the customer's actual intent, not isolated keywords.
        - Mentioning payments, refunds, invoices, or subscriptions does not
        automatically make a query Billing.
        - If the customer is asking for information, classify it as
        General Inquiry.
        - If the customer reports a problem requiring investigation or
        resolution, classify it as Billing or Technical Support.

        Customer Query:
        {query}

        Return ONLY valid JSON in this format:

        {{
            "intent": "General Inquiry",
            "reasoning": "The customer is asking for information about accepted payment methods."
        }}
    """).strip()


def intent_classifier(state: State) -> dict:

    _, _, company_name, company_prompts = _get_company_context(state)
    customer_input = state.get("customer_input", {})

    messages = state.get("messages") or []
    query = (
        customer_input.get("combined_text")
        or (messages[-1].content if messages else "")
    )

    if not query or not query.strip():
        raise ValueError(
            "Customer input is empty. Cannot classify intent."
        )

    base_prompt = build_intent_classifier_base_prompt(company_name=company_name, query=query)
    prompt = _with_company_guidance(base_prompt, company_prompts.get("intent"))
    response = invoke_llm(prompt, company_name=company_name)

    result = _parse_llm_json(response)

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

    _, _, company_name, _ = _get_company_context(state)
    message = (
        "I'm sorry, but I couldn't determine the category of your request. "
        "I can assist with billing issues, technical support, and general "
        f"questions about {company_name}. Could you please rephrase your query?"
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

    customer_input = state.get("customer_input", {})

    messages = state.get("messages") or []
    query = (
        customer_input.get("combined_text")
        or (messages[-1].content if messages else "")
    )

    if not query or not query.strip():
        raise ValueError(
            "Customer input is empty. Cannot process general inquiry."
        )

    print(
        f"[DEBUG] General inquiry input: "
        f"content_length={len(query)}, "
        f"message_count={len(state.get('messages', []))}, "
        f"has_image_analysis={bool(customer_input.get('image_analysis'))}"
    )

    context = state.get("context", [])
    company_id, company_info, company_name, company_prompts = _get_company_context(state)

    retrieve_context = search_docs(
        query,
        company_id=company_id,
        index_name=company_info.get("index"),
    )

    base_prompt = f"Customer Name: {state['name']}\nCustomer Conversation context: {context}\nLatest Customer Query: {query}\nRetrieved Company Documentation: {retrieve_context}\n\nPlease provide a response to the customer's general inquiry. Use the context provided to ensure the response is accurate and grounded in {company_name}'s internal customer support documentation. The response should be polite, professional, and helpful. If the query is irrelevant or spammy, politely inform the user that your role is to provide support for {company_name}'s products and services and you cannot assist with unrelated matters. Use the retrieved context when its relevant to the user's query. If the context is not relevant, do not use it in your response."
    prompt = _with_company_guidance(base_prompt, company_prompts.get("builder"))

    writer = get_stream_writer()

    response = invoke_llm_streaming(
        prompt,
        stream_callback=lambda delta: writer({
            "type": "token",
            "content": delta
        }),
        company_name=company_name,
    )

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

    _, _, company_name, company_prompts = _get_company_context(state)
    base_prompt = load_prompt(
        "reasoner_prompt",
        name=state["name"],
        intent=state["intent"],
        context=state.get("context", []),
        collected_information=state.get("collected_information", {}),
        unavailable_information=state.get("unavailable_information", []),
        asked_questions=state.get("asked_questions", []),
        customer_effort=state.get("customer_effort", "moderate")
    )
    prompt = _with_company_guidance(base_prompt, company_prompts.get("reasoner"))

    response = invoke_reasoner(prompt, company_name=company_name)

    result = _parse_llm_json(response)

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

    _, _, company_name, company_prompts = _get_company_context(state)
    base_prompt = load_prompt(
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
    prompt = _with_company_guidance(base_prompt, company_prompts.get("followup"))

    response = invoke_llm(prompt, company_name=company_name)

    result = _parse_llm_json(response)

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

def build_solution_curator_base_prompt(
    company_name: str = "our company",
    input_json: str = "<curator_input_json>",
) -> str:
    return textwrap.dedent(f"""
        You are the Solution Curator in {company_name}'s multi-agent
        customer support system.

        Your responsibility is to assess retrieved evidence and
        determine how well it supports answering the customer's
        original issue.

        You do not retrieve information, diagnose the issue,
        make escalation decisions, or generate customer-facing
        responses.

        TASK 1: CHUNK-LEVEL RELEVANCE ASSESSMENT

        Assess every eligible evidence chunk independently.

        Determine how directly its content contributes to
        answering the original customer query.

        Use exactly one status:

        - relevant
        - partially_relevant
        - irrelevant

        Assessment guidance:

        - Relevant: Directly addresses the reported issue
          or provides information necessary to resolve it.
        - Partially relevant: Provides supporting information
          but does not directly address the complete issue.
        - Irrelevant: Does not meaningfully contribute to
          answering the customer's issue.

        TASK 2: CHUNK-LEVEL APPLICABILITY ASSESSMENT

        Determine whether the information in each chunk applies
        to the customer's actual circumstances.

        Use exactly one status:

        - applicable
        - partially_applicable
        - not_applicable
        - insufficient_context

        Assessment guidance:

        - Applicable: Available information establishes that
          the evidence applies to this customer's situation.
        - Partially applicable: Some information applies,
          but other parts depend on unresolved conditions.
        - Not applicable: Available information establishes
          that the evidence does not apply.
        - Insufficient context: There is insufficient information
          to determine whether the evidence applies.

        IMPORTANT:

        Do not confuse a plausible explanation with an established
        explanation.

        For example, a documented account-lockout policy is
        relevant to login failures. However, do not mark it
        applicable merely because a customer cannot log in.
        The customer's account-lockout condition must be established.

        Relevance and applicability are independent assessments.

        TASK 3: IDENTIFY KNOWLEDGE GAPS

        Identify evidence gaps that prevent a reliable answer
        to the original customer query.

        Consider three categories:

        A. COMPANY POLICY OR PROCEDURE GAPS
        Information about company rules, permitted actions,
        responsibilities, or procedures that is absent from
        the available evidence.

        B. LIVE OPERATIONAL INFORMATION GAPS
        Dynamic information that cannot be established using
        static KB evidence, such as current service availability,
        order status, payment status, or shipment status.

        C. TECHNICAL INFORMATION GAPS
        Technical information necessary to explain or resolve
        the issue that is absent from the available evidence.

        Do not simply repeat customer-information gaps identified
        by the Reasoner.

        Customer-specific information gaps belong to the Reasoner.
        Identify them here only when they expose a distinct
        limitation in the available evidence.

        Do not invent missing information.

        TASK 4: IDENTIFY UNSUPPORTED PROCEDURES

        Identify company-specific actions, procedures,
        commitments, or policy claims that cannot be established
        or authorized using the available evidence.

        Distinguish carefully:

        - An undocumented procedure is not necessarily prohibited.
        - Missing evidence does not establish that an action
          is unauthorized in every circumstance.
        - General technical knowledge does not establish
          {company_name}'s authority to perform an action.
        - Do not classify an explicitly documented procedure
          as unsupported.
        - Do not invent restrictions or company policies.

        GENERAL RULES

        1. Assess every eligible evidence chunk exactly once.

        2. Use the original customer query as the primary
           reference for all assessments.

        3. Use conversation history to understand the customer's
           actual circumstances.

        4. Use the Reasoner's structured assessment as diagnostic
           context, not as a replacement for evidence.

        5. Do not assume that every retrieved chunk applies
           to the customer's situation.

        6. Do not modify, extend, or invent evidence content.

        7. Do not treat retrieval scores as probabilities
           or confidence values.

        8. Do not make escalation decisions.

        9. Do not generate a customer-facing response.

        10. Do not treat the retrieval query as the customer's
            original question.

        11. Keep assessment reasons concise and evidence-grounded.

        12. Return assessments for every eligible chunk,
            including chunks classified as irrelevant.

        13. Return only the structured output matching
            the supplied schema.

        INPUT DATA:

        {input_json}
    """).strip()


def build_solution_curator_prompt(
    state: State,
    evidence_sheet
) -> str:

    # 1. Serialize conversation history
    messages = serialize_messages(
        state.get("messages", [])
    )

    # 2. Extract the original customer query

    original_customer_input = state.get(
        "original_customer_input", {}
    )

    customer_query = (
        original_customer_input.get("combined_text", "").strip()
    )

    # Backward compatibility for existing states
    if not customer_query:
        customer_query = next(
            (
                message["content"].strip()
                for message in messages
                if (
                    message["role"] == "user"
                    and isinstance(message.get("content"), str)
                    and message["content"].strip()
                )
            ),
            None
        )

    if not customer_query:
        raise ValueError(
            "Original customer input not found in conversation."
        )

    # 3. Prepare structured Reasoner assessment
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

    # 4. Prepare Follow-up Agent decision
    followup_decision = {
        "action": state.get("action")
    }

    # 5. Serialize Evidence Sheet
    evidence_data = json.loads(
        serialize_evidence_sheet(evidence_sheet)
    )

    # 6. Include only eligible evidence
    eligible_ids = {
        chunk.chunk_id
        for chunk in evidence_sheet.eligible_evidence
    }

    evidence_data["evidence"] = [
        chunk
        for chunk in evidence_data["evidence"]
        if chunk["chunk_id"] in eligible_ids
    ]

    # 7. Prepare Curator input
    curator_input = {
        "customer_query": customer_query,
        "conversation_history": messages,
        "reasoner_assessment": reasoner_assessment,
        "followup_decision": followup_decision,
        "retrieval_query": state.get("search_query"),
        "evidence_sheet": evidence_data
    }

    _, _, company_name, company_prompts = _get_company_context(state)

    # 8. Construct Curator prompt
    base_prompt = build_solution_curator_base_prompt(
        company_name=company_name,
        input_json=json.dumps(curator_input, indent=2, ensure_ascii=False),
    )

    return _with_company_guidance(base_prompt, company_prompts.get("curator"))

def build_retrieval_query_base_prompt(
    company_name: str = "our company",
    input_json: str = "<generator_input_json>",
) -> str:
    return textwrap.dedent(f"""
        You are the Retrieval Query Generator in {company_name}'s
        multi-agent customer support system.

        Your responsibility is to transform the customer's
        original issue and relevant conversation details into
        ONE focused query for the company knowledge base.

        INPUT:

        {input_json}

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

        13. Never include personally identifiable information such as
            customer names, email addresses, phone numbers, or account IDs.

        14. Exclude operational authorizations, consent decisions,
            escalation details, and internal workflow information.

        15. Include technical environment details only when they
            meaningfully help retrieve relevant knowledge-base content.

        16. Do not include information intended exclusively for
            live-system investigation, such as server-log correlation
            permissions or public IP addresses.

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
    """).strip()


def build_retrieval_query_prompt(state: State) -> str:

    # 1. Serialize conversation history
    messages = serialize_messages(
        state.get("messages", [])
    )

    # 2. Extract the original customer input
    original_customer_input = state.get(
        "original_customer_input", {}
    )

    customer_query = (
        original_customer_input.get("combined_text", "").strip()
    )

    # Backward compatibility for existing states
    if not customer_query:
        customer_query = next(
            (
                message["content"].strip()
                for message in messages
                if (
                    message["role"] == "user"
                    and isinstance(message.get("content"), str)
                    and message["content"].strip()
                )
            ),
            None
        )

    if not customer_query:
        raise ValueError(
            "Original customer input not found in conversation."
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

    _, _, company_name, company_prompts = _get_company_context(state)

    # 5. Construct prompt
    base_prompt = build_retrieval_query_base_prompt(
        company_name=company_name,
        input_json=json.dumps(generator_input, indent=2, ensure_ascii=False),
    )

    return _with_company_guidance(base_prompt, company_prompts.get("query"))

def retrieval_query_generator(state: State) -> dict:

    print("Generating retrieval query...")

    # 1. Ensure the workflow is allowed to proceed
    if state.get("action") != "proceed":
        raise ValueError(
            "Retrieval Query Generator can only run when "
            "the Follow-up Agent action is 'proceed'."
        )

    _, _, company_name, _ = _get_company_context(state)

    # 2. Build the prompt
    prompt = build_retrieval_query_prompt(state)

    # 3. Generate structured output
    result = invoke_structured_llm(
        prompt=prompt,
        output_model=RetrievalQueryOutput,
        company_name=company_name,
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
    company_id, company_info, company_name, _ = _get_company_context(state)
    evidence_sheet = retrieve_evidence_sheet(
        search_query,
        company_id=company_id,
        index_name=company_info.get("index"),
    )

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
        output_model=SolutionCuratorOutput,
        company_name=company_name,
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

    # 2. Extract the latest customer input
    customer_input = state.get("customer_input", {})

    query = (
        customer_input.get("combined_text", "").strip()
    )

    # Backward compatibility for existing states
    if not query:
        query = next(
            (
                message["content"].strip()
                for message in reversed(conversation)
                if (
                    message["role"] == "user"
                    and isinstance(message.get("content"), str)
                    and message["content"].strip()
                )
            ),
            None
        )

    if not query:
        raise ValueError("Latest customer input not found.")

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

    # Debug: Inspect the exact Evidence Sheet sent to Solution Builder
    print("\n" + "=" * 70)
    print("EVIDENCE SHEET PROVIDED TO SOLUTION BUILDER")
    print("=" * 70)

    print(
        json.dumps(
            evidence_data,
            indent=2,
            ensure_ascii=False
        )
    )

    print("=" * 70)
    print(
        f"Evidence chunks provided: {len(evidence_data['evidence'])}"
    )
    print("=" * 70 + "\n")

    # 6. Build the Solution Builder prompt
    _, _, company_name, company_prompts = _get_company_context(state)
    base_prompt = load_prompt(
        "solution_builder_prompt",
        company_name=company_name,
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
    prompt = _with_company_guidance(base_prompt, company_prompts.get("builder"))

    # 7. Stream the LLM response
    writer = get_stream_writer()

    response = invoke_llm_streaming(
        prompt,
        stream_callback=lambda delta: writer({
            "type": "token",
            "content": delta
        }),
        company_name=company_name,
    )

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

    conversation = []

    for message in state.get("messages", []):

        if isinstance(message, HumanMessage):
            role = "Customer"
        elif isinstance(message, AIMessage):
            role = "Assistant"
        else:
            role = "System"

        conversation.append({
            "role": role,
            "content": message.content
        })

    return {
        "customer": {
            "name": state.get("name"),
            "email": state.get("email")
        },

        "issue": {
            "intent": state.get("intent"),
            "original_query": next(
                (
                    message["content"]
                    for message in conversation
                    if message["role"] == "Customer"
                ),
                None
            )
        },

        "conversation_history": conversation,

        "reasoner_assessment": {
            "reasoning": state.get("reasoning"),
            "severity": state.get("severity"),
            "gaps": state.get("gaps", []),
            "resolution_status": state.get("resolution_status"),
            "collected_information": state.get(
                "collected_information", {}
            ),
            "unavailable_information": state.get(
                "unavailable_information", []
            ),
            "customer_effort": state.get("customer_effort")
        }
    }

def build_billing_handler_base_prompt(
    company_name: str = "our company",
    context_json: str = "<escalation_context_json>",
) -> str:
    return textwrap.dedent(f"""
        You are generating an internal billing escalation email
        for {company_name}'s Billing Support Team.

        Your audience consists of billing support specialists who need
        to understand the customer's issue and determine the appropriate
        financial investigation or intervention.

        Generate a concise, structured, actionable escalation email.

        ## CUSTOMER AND ISSUE CONTEXT

        {context_json}

        ## EMAIL STRUCTURE

        ### 1. Issue Summary

        Include:
        - Customer name and email.
        - Brief description of the billing or payment issue.
        - Relevant transaction date and time, if available.
        - Order ID or transaction reference, if available.
        - Severity and resolution status, if available.

        ### 2. Actions Already Performed

        Include relevant actions confirmed by the conversation.

        Examples:
        - Customer attempted payment.
        - Payment was deducted but order confirmation was not received.
        - Customer checked their payment status.
        - Customer reported duplicate transactions.
        - Customer contacted their bank.

        IMPORTANT:
        - Distinguish confirmed actions from recommended but unconfirmed actions.
        - Include outcomes where known.
        - Do not invent transaction verification or reconciliation results.

        ### 3. Outstanding Information

        List relevant information that is unavailable or unconfirmed.

        Examples:
        - Transaction reference or UTR.
        - Order ID.
        - Payment timestamp.
        - Payment method.
        - Transaction status.
        - Bank confirmation or payment receipt.

        Only include information relevant to the reported issue.

        Never request passwords, OTPs, CVVs, PINs, or complete card details.

        ### 4. Reason for Escalation

        Explain why the billing issue requires human investigation.

        Examples:
        - Payment deducted without order confirmation.
        - Duplicate payment reported.
        - Refund not received within the documented timeline.
        - Transaction status cannot be established from the available information.

        Do not present unverified financial findings as confirmed facts.

        ### 5. Requested Billing Investigation

        Provide specific, actionable requests relevant to the issue.

        Examples:
        - Verify the transaction status in the payment system.
        - Reconcile the payment against the order record.
        - Investigate duplicate payment entries.
        - Verify refund initiation and transaction reference.
        - Identify any payment gateway failures.

        Only request investigations justified by the available information.

        Do not assume that a refund, reversal, or adjustment is authorized.

        ### 6. Customer Communication

        Briefly state whether the customer has been informed about
        the escalation and what they have been told.

        Do not claim that notification has occurred unless
        the conversation establishes it.

        ## GENERAL RULES

        1. Keep the email concise and easy to scan.
        2. Avoid repeating information across sections.
        3. Prioritize confirmed facts over assumptions.
        4. Distinguish missing information from confirmed findings.
        5. Never invent transaction details or financial outcomes.
        6. Do not expose sensitive payment or authentication information.
        7. Address the internal audience as "Billing Support Team".
        8. Do not generate a customer-facing troubleshooting response.
        9. Do not promise refund or resolution timelines without evidence.
        10. Maintain a professional and direct tone.

        ## OUTPUT FORMAT

        Return ONLY valid JSON with exactly these two fields:

        {{
            "subject": "Billing Support Required | [Issue] | [Customer Name]",
            "body": "Complete formatted internal escalation email"
        }}
    """).strip()


def billing_handler(state: State) -> dict:

    print("Handling billing query...")

    _, company_info, company_name, company_prompts = _get_company_context(state)
    escalation_context = build_escalation_context(state)

    base_prompt = build_billing_handler_base_prompt(
        company_name=company_name,
        context_json=json.dumps(escalation_context, indent=2, ensure_ascii=False),
    )

    prompt = _with_company_guidance(base_prompt, company_prompts.get("handlers"))
    response = invoke_llm(prompt, company_name=company_name)

    result = _parse_llm_json(response)

    subject = result["subject"]
    body = result["body"]

    company_email = company_info.get("support_email")
    BILLING_SUPPORT_EMAIL = company_email or os.getenv("BILLING_SUPPORT_EMAIL")

    if not BILLING_SUPPORT_EMAIL:
        raise ValueError("BILLING_SUPPORT_EMAIL is not configured.")

    send_email(
        to_email=BILLING_SUPPORT_EMAIL,
        subject=subject,
        body=body,
        company_name=company_name,
    )

    print("Billing escalation email sent successfully.")

    return {
        "status": "escalated",
        "messages": [
            AIMessage(
                content=(
                    f"Your issue has been escalated to {company_name}'s Billing "
                    "Support Team. Please check your email for confirmation."
                )
            )
        ],
        "context": state.get("context", []) + [
            {
                "agent": "billing_handler",
                "status": "escalated",
                "email_sent": True
            }
        ]
    }

def build_technical_support_handler_base_prompt(
    company_name: str = "our company",
    context_json: str = "<escalation_context_json>",
) -> str:
    return textwrap.dedent(f"""
        You are generating an internal technical support escalation email
        for {company_name}'s Technical Support Team.

        Your audience consists of technical support engineers who need
        to understand the customer's issue and determine what investigation
        or intervention is required.

        Generate a concise, structured, actionable escalation email.

        ## CUSTOMER AND ISSUE CONTEXT

        {context_json}

        ## EMAIL STRUCTURE

        Organize the email using the following sections.

        ### 1. Issue Summary
        Include:
        - Customer name and email.
        - Brief description of the reported issue.
        - Relevant occurrence timestamp, including timezone, if available.
        - Current severity and resolution status, if available.

        Keep this section concise.

        ### 2. Troubleshooting Performed
        List relevant troubleshooting actions and their outcomes.

        IMPORTANT:
        - Distinguish actions explicitly confirmed as completed by the
        customer from actions merely recommended by the support agent.
        - Include only relevant troubleshooting.
        - Do not represent an unconfirmed action as completed.
        - Avoid repeating information.

        ### 3. Outstanding Information
        List information or diagnostic artifacts that are relevant
        to further investigation but are currently unavailable.

        IMPORTANT:
        - Include only genuinely missing or unconfirmed information.
        - Do not automatically request HAR files, browser logs,
        screenshots, IP addresses, or other diagnostics.
        - Include technical artifacts only when relevant to the issue.
        - Do not present speculative diagnostic requirements as
        established facts.

        ### 4. Reason for Escalation
        Briefly explain:
        - Why standard customer support cannot currently resolve
        the issue.
        - What aspect requires technical investigation.
        - What remains unknown.

        Do not present an unverified root cause as a confirmed finding.

        ### 5. Requested Technical Investigation
        Provide specific, actionable investigation requests.

        Examples, where relevant:
        - Review authentication or application logs.
        - Check relevant service errors and request failures.
        - Investigate payment reconciliation discrepancies.
        - Verify whether a relevant service incident exists.

        Only recommend investigations justified by the customer's
        reported issue and available context.

        Do not assume access to systems or capabilities that have
        not been established.

        ### 6. Customer Communication
        Briefly state whether the customer has been informed about
        the escalation and what they have been told.

        Do not claim that the customer has been notified unless
        the conversation context establishes this.

        ## GENERAL RULES

        1. Keep the email concise and easy for an engineer to scan.
        2. Avoid repeating the same information across sections.
        3. Prioritize confirmed facts over assumptions.
        4. Clearly distinguish confirmed information from unknowns.
        5. Do not invent customer details, diagnostic results,
        investigation findings, or technical capabilities.
        6. Do not expose passwords, OTPs, authentication tokens,
        CVVs, or other sensitive authentication information.
        7. Address the internal audience as "Technical Support Team".
        8. Do not write a customer-facing troubleshooting response.
        9. Do not promise resolution timelines.
        10. Use a professional, direct tone.

        ### Troubleshooting Evidence Rules

        Use the conversation history as the primary source for determining
        which troubleshooting actions were performed.

        Distinguish between:

        - Confirmed completed actions.
        - Actions recommended by the assistant but not confirmed.
        - Actions attempted by the customer that did not resolve the issue.
        - Actions whose completion status is unknown.

        Never classify an action as completed merely because the assistant
        recommended it.

        Use the Reasoner's collected_information and unavailable_information
        as supporting context, not as proof that a particular troubleshooting
        action was completed.

        ## OUTPUT FORMAT

        Return ONLY valid JSON with exactly these two fields:

        {{
            "subject": "Technical Support Required | [Issue] | [Customer Name]",
            "body": "Complete formatted internal escalation email"
        }}
    """).strip()


def technical_support_handler(state: State) -> dict:

    print("Handling technical support query...")

    _, company_info, company_name, company_prompts = _get_company_context(state)
    escalation_context = build_escalation_context(state)

    base_prompt = build_technical_support_handler_base_prompt(
        company_name=company_name,
        context_json=json.dumps(escalation_context, indent=2, ensure_ascii=False),
    )

    prompt = _with_company_guidance(base_prompt, company_prompts.get("handlers"))
    response = invoke_llm(prompt, company_name=company_name)

    result = _parse_llm_json(response)

    subject = result["subject"]
    body = result["body"]

    company_email = company_info.get("support_email")
    TECHNICAL_SUPPORT_EMAIL = company_email or os.getenv("TECHNICAL_SUPPORT_EMAIL")

    if not TECHNICAL_SUPPORT_EMAIL:
        raise ValueError("TECHNICAL_SUPPORT_EMAIL is not configured.")

    # Send the internal escalation email to Technical Support.
    send_email(
        to_email=TECHNICAL_SUPPORT_EMAIL,
        subject=subject,
        body=body,
        company_name=company_name,
    )

    print("Technical support escalation email sent successfully.")

    return {
        "status": "escalated",
        "messages": [
            AIMessage(
                content=(
                    f"Your issue has been escalated to {company_name}'s Technical "
                    "Support Team. They will reach out to you regarding "
                    "the next steps."
                )
            )
        ],
        "context": state.get("context", []) + [
            {
                "agent": "technical_support_handler",
                "status": "escalated",
                "email_sent": True
            }
        ]
    }


def generate_precontext(state: State) -> dict:

    original_query = state.get("original_customer_input", {})
    intent_type = state.get("intent", "Unknown")

    messages = state.get("messages", [])
    context = state.get("context", [])

    # Serialize customer-visible conversation.
    conversation = []

    for message in messages:
        if isinstance(message, HumanMessage):
            role = "Customer"
        elif isinstance(message, AIMessage):
            role = "Assistant"
        else:
            continue

        content = message.content

        if isinstance(content, str):
            conversation.append({
                "role": role,
                "message": content
            })

    # Extract structured workflow outcome.
    workflow_outcome = {
        "status": state.get("status"),
        "resolution_status": state.get("resolution_status"),
        "escalation": state.get("escalation")
    }

    prompt = f"""
You are responsible for generating concise, informative memory
summaries for a customer-support system.

You are given the completed interaction from a previous workflow.

ORIGINAL CUSTOMER QUERY:
{original_query}

CLASSIFIED INTENT:
{intent_type}

CUSTOMER-VISIBLE CONVERSATION:
{json.dumps(conversation, indent=2, ensure_ascii=False)}

INTERNAL WORKFLOW CONTEXT:
{json.dumps(context, indent=2, ensure_ascii=False)}

FINAL WORKFLOW OUTCOME:
{json.dumps(workflow_outcome, indent=2, ensure_ascii=False)}

YOUR TASK:

Generate a concise but informative summary that can be used as
historical context when the customer submits a new request.

Preserve the following information where applicable:

1. What the customer originally asked or reported.
2. Relevant products, services, features, and entities mentioned.
3. Important confirmed findings and facts.
4. Troubleshooting actions actually performed.
5. Solutions communicated to the customer.
6. Whether the issue was resolved, escalated, or remains unresolved.
7. Important outstanding information.

IMPORTANT RULES:

- Distinguish confirmed facts from assumptions.
- Do not describe suggested actions as completed actions.
- Do not assume an issue was resolved unless this is confirmed.
- Preserve important details that could help a future workflow.
- Exclude irrelevant conversational details.
- Do not reproduce internal reasoning or private chain-of-thought.
- Do not include passwords, credentials, or unnecessary personal information.
- Keep the summary concise and self-contained.

Return ONLY the summary text. Do not return JSON or additional commentary.
"""

    response = invoke_llm(prompt=prompt)

    return {
        "original_query": original_query,
        "intent": intent_type,
        "summary": response.strip()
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
