import json
import logging
from enum import Enum
from pydantic import BaseModel, Field

from customer_support.llm import invoke_structured_llm
from customer_support.api.services.request_service import get_pending_requests
from customer_support.api.services.precontext_service import get_conversation_precontext
from customer_support.api.services.message_service import (
    get_conversation_messages,
    get_last_assistant_message_for_request,
)

logger = logging.getLogger(__name__)


class RouterDecision(str, Enum):
    CONTINUE_REQUEST = "CONTINUE_REQUEST"
    NEW_REQUEST = "NEW_REQUEST"
    CLARIFY_ROUTING = "CLARIFY_ROUTING"


class RequestRouterOutput(BaseModel):
    decision: RouterDecision = Field(
        description="Routing choice: CONTINUE_REQUEST to resume an existing workflow, NEW_REQUEST to start an independent workflow, or CLARIFY_ROUTING to ask the user which request they mean."
    )
    target_request_id: str | None = Field(
        default=None,
        description="The request_id of the pending request to resume when decision is CONTINUE_REQUEST. Must be None otherwise."
    )
    clarification_message: str | None = Field(
        default=None,
        description="A customer-friendly clarification question when multiple requests are awaiting input and input is ambiguous. Must be None otherwise."
    )
    reasoning: str = Field(
        description="Brief justification for the routing decision."
    )


ROUTER_INSTRUCTIONS = (
    "You are a conversation-level request router for Crackers customer support. "
    "Your responsibility is to decide whether an incoming customer message should "
    "resume an existing pending request, start an independent new request, or trigger "
    "a routing clarification. "
    "Do NOT perform business-intent classification (e.g. Billing vs Technical Support). "
    "Return only valid structured output conforming to the schema."
)


def route_conversation_message(
    pool,
    conversation_id: str,
    message: str,
    image_analysis: str | None = None,
) -> RequestRouterOutput:
    """
    Determine whether an incoming message continues a pending request,
    starts a new independent request, or requires clarification.
    """

    # 1. Retrieve all requests in 'awaiting_input' status for this conversation.
    pending_requests = get_pending_requests(pool, conversation_id)

    # 2. Optimization: If no requests are awaiting input, it is impossible to
    # continue an existing request. Bypasses LLM call entirely.
    if not pending_requests:
        return RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="No pending requests awaiting input in this conversation.",
        )

    # 3. Assemble detailed context for each pending request.
    pending_details = []
    valid_request_ids = set()

    for req in pending_requests:
        req_id = str(req["request_id"])
        valid_request_ids.add(req_id)

        orig_query = req.get("original_query") or {}
        orig_text = (
            orig_query.get("text")
            or orig_query.get("combined_text")
            or "Unknown issue"
        )
        intent = req.get("intent") or "Under investigation"

        last_question = get_last_assistant_message_for_request(pool, req_id)

        pending_details.append({
            "request_id": req_id,
            "original_issue": orig_text,
            "classified_intent": intent,
            "last_question_asked_to_customer": last_question or "Awaiting your reply.",
        })

    # 4. Retrieve completed-request precontext summaries.
    completed_precontext = get_conversation_precontext(
        pool,
        conversation_id,
        limit=3,
    )

    completed_summaries = []
    for item in completed_precontext:
        completed_summaries.append({
            "request_id": str(item["request_id"]),
            "intent": item.get("intent"),
            "summary": item.get("summary"),
        })

    # 5. Retrieve recent conversation transcript for conversational continuity.
    all_messages = get_conversation_messages(pool, conversation_id)
    recent_messages = [
        {
            "role": m["role"],
            "content": m["content"],
            "has_image": bool(m.get("storage_path")),
        }
        for m in all_messages[-6:]
    ]

    # 6. Format customer input.
    customer_input_text = message.strip()
    if image_analysis:
        customer_input_text += f"\n[Attached Screenshot Analysis]:\n{image_analysis.strip()}"

    # 7. Construct routing prompt.
    prompt = f"""
Evaluate the customer's incoming message in this ongoing conversation and route it appropriately.

PENDING REQUESTS (currently waiting for customer input):
{json.dumps(pending_details, indent=2)}

RECENT COMPLETED REQUESTS (already resolved or escalated; CANNOT be resumed):
{json.dumps(completed_summaries, indent=2) if completed_summaries else "None"}

RECENT CONVERSATION MESSAGES:
{json.dumps(recent_messages, indent=2) if recent_messages else "None"}

INCOMING CUSTOMER MESSAGE:
{customer_input_text}

ROUTING RULES:
1. 'CONTINUE_REQUEST':
   - Choose this if the customer is answering, following up on, or providing requested details for ONE of the pending requests.
   - Set 'target_request_id' to the exact 'request_id' of that pending request.
   - If there is only 1 pending request and the customer's message reasonably relates to it, choose CONTINUE_REQUEST.

2. 'NEW_REQUEST':
   - Choose this if the customer introduces an entirely new, separate problem or asks an unrelated question.
   - Completed or escalated requests are terminal and CANNOT be resumed; questions reopening a resolved topic must be treated as NEW_REQUEST.
   - Set 'target_request_id' to null.

3. 'CLARIFY_ROUTING':
   - Choose this if there are MULTIPLE pending requests and the customer's message is ambiguous, brief, or could apply to more than one pending request (e.g. "Yes", "I tried that", "Here is the number").
   - Set 'target_request_id' to null.
   - Provide a friendly, polite 'clarification_message' asking the customer to clarify which pending issue they mean (mentioning the pending topics).

IMPORTANT:
- Do NOT perform business-intent classification (e.g. do not classify Billing vs Technical Support).
- 'target_request_id' MUST be one of: {list(valid_request_ids)} if decision is CONTINUE_REQUEST.
"""

    try:
        router_output = invoke_structured_llm(
            prompt=prompt,
            output_model=RequestRouterOutput,
            instructions=ROUTER_INSTRUCTIONS,
        )
    except Exception as exc:
        logger.exception("Router LLM failed, falling back to safe routing")
        # Graceful fallback: if only 1 pending request, continue it; if multiple, clarify.
        if len(pending_requests) == 1:
            return RequestRouterOutput(
                decision=RouterDecision.CONTINUE_REQUEST,
                target_request_id=str(pending_requests[0]["request_id"]),
                clarification_message=None,
                reasoning=f"Router LLM fallback to single pending request: {exc}",
            )
        return RequestRouterOutput(
            decision=RouterDecision.CLARIFY_ROUTING,
            target_request_id=None,
            clarification_message=(
                "I see you have multiple open requests. Could you please clarify "
                "which issue you are referring to?"
            ),
            reasoning=f"Router LLM fallback to clarification: {exc}",
        )

    # 8. Post-validation of router output:
    if router_output.decision == RouterDecision.CONTINUE_REQUEST:
        if (
            not router_output.target_request_id
            or router_output.target_request_id not in valid_request_ids
        ):
            if len(pending_requests) == 1:
                router_output.target_request_id = str(pending_requests[0]["request_id"])
            else:
                router_output.decision = RouterDecision.CLARIFY_ROUTING
                router_output.target_request_id = None
                if not router_output.clarification_message:
                    router_output.clarification_message = (
                        "I see multiple open requests. Could you please specify "
                        "which issue you are updating?"
                    )

    if router_output.decision == RouterDecision.CLARIFY_ROUTING:
        router_output.target_request_id = None
        if not router_output.clarification_message:
            router_output.clarification_message = (
                "Could you please clarify which of your open requests this message refers to?"
            )

    return router_output
