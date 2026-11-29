import unittest
from unittest.mock import MagicMock, patch
import json

from customer_support.api.services.request_router import (
    RouterDecision,
    RequestRouterOutput,
    route_conversation_message,
)
from customer_support.api.services.chat_service import (
    continue_conversation,
    stream_continue_conversation,
    get_conversation_detail,
    ConversationNotFoundError,
)
from customer_support.api.schemas.requests import ContinueConversationRequest
from langchain_core.messages import HumanMessage, AIMessage


class TestMultiRequestRouter(unittest.TestCase):

    def setUp(self):
        self.mock_pool = MagicMock()
        self.conversation_id = "test-conv-1234"

    @patch("customer_support.api.services.request_router.get_pending_requests")
    @patch("customer_support.api.services.request_router.invoke_structured_llm")
    def test_router_zero_pending_requests_bypasses_llm(
        self, mock_invoke_llm, mock_get_pending
    ):
        """
        When there are 0 pending requests awaiting input, router must deterministically
        return NEW_REQUEST without invoking any LLM.
        """
        mock_get_pending.return_value = []

        result = route_conversation_message(
            pool=self.mock_pool,
            conversation_id=self.conversation_id,
            message="Can I track my package?",
        )

        self.assertEqual(result.decision, RouterDecision.NEW_REQUEST)
        self.assertIsNone(result.target_request_id)
        mock_invoke_llm.assert_not_called()

    @patch("customer_support.api.services.request_router.get_conversation_messages")
    @patch("customer_support.api.services.request_router.get_conversation_precontext")
    @patch("customer_support.api.services.request_router.get_last_assistant_message_for_request")
    @patch("customer_support.api.services.request_router.get_pending_requests")
    @patch("customer_support.api.services.request_router.invoke_structured_llm")
    def test_router_single_pending_request_continue(
        self,
        mock_invoke_llm,
        mock_get_pending,
        mock_last_asst,
        mock_precontext,
        mock_messages,
    ):
        """
        When 1 pending request exists and the user answers the question,
        the router returns CONTINUE_REQUEST with target_request_id.
        """
        req_id = "req-billing-001"
        mock_get_pending.return_value = [
            {
                "request_id": req_id,
                "original_query": {"text": "I was charged twice"},
                "intent": "Billing",
            }
        ]
        mock_last_asst.return_value = "Could you provide your transaction reference number?"
        mock_precontext.return_value = []
        mock_messages.return_value = []

        mock_invoke_llm.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=req_id,
            clarification_message=None,
            reasoning="Customer provided transaction ID for the pending billing issue.",
        )

        result = route_conversation_message(
            pool=self.mock_pool,
            conversation_id=self.conversation_id,
            message="Here is the reference: TXN-9988",
        )

        self.assertEqual(result.decision, RouterDecision.CONTINUE_REQUEST)
        self.assertEqual(result.target_request_id, req_id)
        mock_invoke_llm.assert_called_once()

    @patch("customer_support.api.services.request_router.get_conversation_messages")
    @patch("customer_support.api.services.request_router.get_conversation_precontext")
    @patch("customer_support.api.services.request_router.get_last_assistant_message_for_request")
    @patch("customer_support.api.services.request_router.get_pending_requests")
    @patch("customer_support.api.services.request_router.invoke_structured_llm")
    def test_router_single_pending_request_unrelated_new(
        self,
        mock_invoke_llm,
        mock_get_pending,
        mock_last_asst,
        mock_precontext,
        mock_messages,
    ):
        """
        When 1 pending request exists but user asks an entirely new unrelated question,
        router returns NEW_REQUEST.
        """
        req_id = "req-tech-001"
        mock_get_pending.return_value = [
            {
                "request_id": req_id,
                "original_query": {"text": "I can't log in to my account"},
                "intent": "Technical Support",
            }
        ]
        mock_last_asst.return_value = "What error message are you seeing on screen?"
        mock_precontext.return_value = []
        mock_messages.return_value = []

        mock_invoke_llm.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="User is asking about refund policy, unrelated to account login.",
        )

        result = route_conversation_message(
            pool=self.mock_pool,
            conversation_id=self.conversation_id,
            message="What is your return policy for sparklers?",
        )

        self.assertEqual(result.decision, RouterDecision.NEW_REQUEST)
        self.assertIsNone(result.target_request_id)

    @patch("customer_support.api.services.request_router.get_conversation_messages")
    @patch("customer_support.api.services.request_router.get_conversation_precontext")
    @patch("customer_support.api.services.request_router.get_last_assistant_message_for_request")
    @patch("customer_support.api.services.request_router.get_pending_requests")
    @patch("customer_support.api.services.request_router.invoke_structured_llm")
    def test_router_multiple_pending_requests_ambiguous_clarify(
        self,
        mock_invoke_llm,
        mock_get_pending,
        mock_last_asst,
        mock_precontext,
        mock_messages,
    ):
        """
        When multiple pending requests exist and user message is ambiguous,
        router returns CLARIFY_ROUTING.
        """
        mock_get_pending.return_value = [
            {
                "request_id": "req-1",
                "original_query": {"text": "Login issue"},
                "intent": "Technical Support",
            },
            {
                "request_id": "req-2",
                "original_query": {"text": "Double charge"},
                "intent": "Billing",
            },
        ]
        mock_last_asst.return_value = "Please confirm."
        mock_precontext.return_value = []
        mock_messages.return_value = []

        clarify_text = "I see we are discussing both your login issue and double charge. Which one are you referring to?"
        mock_invoke_llm.return_value = RequestRouterOutput(
            decision=RouterDecision.CLARIFY_ROUTING,
            target_request_id=None,
            clarification_message=clarify_text,
            reasoning="Ambiguous confirmation 'Yes' with multiple open requests.",
        )

        result = route_conversation_message(
            pool=self.mock_pool,
            conversation_id=self.conversation_id,
            message="Yes, I did that.",
        )

        self.assertEqual(result.decision, RouterDecision.CLARIFY_ROUTING)
        self.assertIsNone(result.target_request_id)
        self.assertEqual(result.clarification_message, clarify_text)


class TestChatServiceContinuation(unittest.TestCase):

    def setUp(self):
        self.mock_pool = MagicMock()
        self.conversation_id = "test-conv-5678"
        self.user_id = "user-abc-123"
        self.current_user = {
            "id": self.user_id,
            "email": "customer@example.com",
            "user_metadata": {"full_name": "Test Customer"},
        }

    @patch("customer_support.api.services.chat_service._save_conversation_metadata")
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_continue_conversation_clarify_routing(
        self,
        mock_verify,
        mock_processing,
        mock_route,
        mock_save_msg,
        mock_save_meta,
    ):
        """
        When router returns CLARIFY_ROUTING:
        - Must persist customer message and clarification response with request_id = None.
        - Must return requires_input = True.
        - Must NOT invoke LangGraph.
        """
        mock_verify.return_value = True
        mock_processing.return_value = []

        clarify_msg = "Which issue do you mean?"
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CLARIFY_ROUTING,
            target_request_id=None,
            clarification_message=clarify_msg,
            reasoning="Ambiguous",
        )

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="Yes",
        )

        with patch("customer_support.api.services.graph.api_graph") as mock_graph:
            response = continue_conversation(
                request=req,
                pool=self.mock_pool,
                current_user=self.current_user,
            )

            mock_graph.invoke.assert_not_called()
            mock_graph.get_state.assert_not_called()

        self.assertEqual(response.status, "awaiting_input")
        self.assertTrue(response.requires_input)
        self.assertEqual(response.message, clarify_msg)

        # Verify messages saved with request_id = None
        mock_save_msg.assert_called_once()
        call_args = mock_save_msg.call_args
        self.assertIsNone(call_args.kwargs.get("request_id"))
        saved_messages = call_args.kwargs.get("messages")
        self.assertEqual(len(saved_messages), 2)
        self.assertEqual(saved_messages[0]["role"], "user")
        self.assertEqual(saved_messages[1]["role"], "assistant")

    @patch("customer_support.api.services.chat_service._save_conversation_metadata")
    @patch("customer_support.api.services.chat_service._save_request_precontext")
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.chat_service.update_request")
    @patch("customer_support.api.services.chat_service.create_request")
    @patch("customer_support.api.services.chat_service.get_conversation_precontext")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_continue_conversation_new_request(
        self,
        mock_verify,
        mock_processing,
        mock_route,
        mock_precontext,
        mock_create_req,
        mock_update_req,
        mock_save_msg,
        mock_save_precontext,
        mock_save_meta,
    ):
        """
        When router returns NEW_REQUEST during continuation:
        - Creates a new request_id.
        - Invokes LangGraph on the new request thread.
        - Persists messages and precontext.
        """
        mock_verify.return_value = True
        mock_processing.return_value = []
        mock_precontext.return_value = []
        new_req_id = "new-req-999"
        mock_create_req.return_value = new_req_id

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="New topic",
        )

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="How do I change my shipping address?",
        )

        mock_result = {
            "messages": [
                HumanMessage(content="How do I change my shipping address?"),
                AIMessage(content="You can update your address before dispatch."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        with patch("customer_support.api.services.graph.api_graph") as mock_graph:
            mock_graph.invoke.return_value = mock_result

            response = continue_conversation(
                request=req,
                pool=self.mock_pool,
                current_user=self.current_user,
            )

            mock_graph.invoke.assert_called_once()
            invoke_config = mock_graph.invoke.call_args[1]["config"]
            self.assertEqual(invoke_config["configurable"]["thread_id"], new_req_id)

        self.assertEqual(response.status, "completed")
        self.assertFalse(response.requires_input)
        mock_create_req.assert_called_once()
        mock_update_req.assert_called_once_with(
            pool=self.mock_pool,
            request_id=new_req_id,
            status="completed",
            intent="General Inquiry",
        )

    @patch("customer_support.api.services.chat_service._save_conversation_metadata")
    @patch("customer_support.api.services.chat_service._save_request_precontext")
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.chat_service.update_request")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_continue_conversation_resumes_target_and_saves_delta_only(
        self,
        mock_verify,
        mock_processing,
        mock_route,
        mock_update_req,
        mock_save_msg,
        mock_save_precontext,
        mock_save_meta,
    ):
        """
        When router returns CONTINUE_REQUEST:
        - Resumes target request checkpoint.
        - Saves ONLY delta messages, not previous turns.
        - Updates request status and saves precontext if terminal.
        """
        mock_verify.return_value = True
        mock_processing.return_value = []
        target_req_id = "target-req-777"

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=target_req_id,
            clarification_message=None,
            reasoning="Follow up on target issue",
        )

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="Here is my order number: 12345",
        )

        # Prior state has 2 messages from Turn 1
        prior_state = MagicMock()
        prior_state.values = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Could you share your order number?"),
            ]
        }
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]

        # Resumed state has 4 messages (2 old + 2 new)
        resumed_result = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Could you share your order number?"),
                HumanMessage(content="Here is my order number: 12345"),
                AIMessage(content="Your order 12345 has been delivered!"),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        with patch("customer_support.api.services.graph.api_graph") as mock_graph:
            mock_graph.get_state.return_value = prior_state
            mock_graph.invoke.return_value = resumed_result

            response = continue_conversation(
                request=req,
                pool=self.mock_pool,
                current_user=self.current_user,
            )

            mock_graph.invoke.assert_called_once()
            invoke_config = mock_graph.invoke.call_args[1]["config"]
            self.assertEqual(invoke_config["configurable"]["thread_id"], target_req_id)

        self.assertEqual(response.status, "completed")
        self.assertEqual(response.message, "Your order 12345 has been delivered!")

        # Verify only 2 new messages were saved (delta), NOT all 4!
        mock_save_msg.assert_called_once()
        call_args = mock_save_msg.call_args
        saved_messages = call_args.kwargs.get("messages") or call_args[0][3]
        self.assertEqual(len(saved_messages), 2)
        self.assertEqual(saved_messages[0]["content"], "Here is my order number: 12345")
        self.assertEqual(saved_messages[1]["content"], "Your order 12345 has been delivered!")

    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_continue_conversation_concurrency_guard(
        self,
        mock_verify,
        mock_processing,
    ):
        """
        When another request is in 'processing' status, continue_conversation
        must reject the incoming message to prevent race conditions.
        """
        mock_verify.return_value = True
        mock_processing.return_value = [{"request_id": "proc-1"}]

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="Wait, also this",
        )

        with self.assertRaises(ValueError) as cm:
            continue_conversation(
                request=req,
                pool=self.mock_pool,
                current_user=self.current_user,
            )

        self.assertIn("currently being processed", str(cm.exception))

    @patch("customer_support.api.services.chat_service._save_conversation_metadata")
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_stream_continue_conversation_clarify(
        self,
        mock_verify,
        mock_processing,
        mock_route,
        mock_save_msg,
        mock_save_meta,
    ):
        """
        Streaming continuation with CLARIFY_ROUTING:
        - Must emit token with clarification message.
        - Must emit input_required with requires_input = True.
        - Must emit complete event.
        - Must save messages with request_id = None.
        """
        mock_verify.return_value = True
        mock_processing.return_value = []

        clarify_msg = "Which issue do you mean: billing or login?"
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CLARIFY_ROUTING,
            target_request_id=None,
            clarification_message=clarify_msg,
            reasoning="Ambiguous input",
        )

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="Please check",
        )

        generator = stream_continue_conversation(
            request=req,
            pool=self.mock_pool,
            current_user=self.current_user,
        )

        events = list(generator)
        joined_events = "".join(events)

        self.assertIn("event: conversation_resumed", joined_events)
        self.assertIn("event: token", joined_events)
        self.assertIn("event: input_required", joined_events)
        self.assertIn("event: complete", joined_events)
        self.assertIn(clarify_msg, joined_events)

        mock_save_msg.assert_called_once()
        self.assertIsNone(mock_save_msg.call_args.kwargs.get("request_id"))

    @patch("customer_support.api.services.chat_service._save_conversation_metadata")
    @patch("customer_support.api.services.chat_service._save_request_precontext")
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.chat_service.update_request")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.chat_service.get_processing_requests")
    @patch("customer_support.api.services.chat_service.verify_conversation_owner")
    def test_stream_continue_conversation_resumes_delta_only(
        self,
        mock_verify,
        mock_processing,
        mock_route,
        mock_update_req,
        mock_save_msg,
        mock_save_precontext,
        mock_save_meta,
    ):
        """
        Streaming continuation with CONTINUE_REQUEST:
        - Streams resumed graph execution.
        - Emits token events.
        - Saves ONLY newly appended delta messages.
        """
        mock_verify.return_value = True
        mock_processing.return_value = []
        target_req_id = "target-req-streaming-1"

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=target_req_id,
            clarification_message=None,
            reasoning="Follow up",
        )

        req = ContinueConversationRequest(
            conversation_id=self.conversation_id,
            message="My tracking says pending",
        )

        # Prior state has 2 messages
        prior_state = MagicMock()
        prior_state.values = {
            "messages": [
                HumanMessage(content="Where is my parcel?"),
                AIMessage(content="What does tracking show?"),
            ]
        }
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]

        # Resumed snapshot state has 4 messages
        final_state = MagicMock()
        final_state.values = {
            "messages": [
                HumanMessage(content="Where is my parcel?"),
                AIMessage(content="What does tracking show?"),
                HumanMessage(content="My tracking says pending"),
                AIMessage(content="It is scheduled to dispatch today."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }
        final_state.tasks = []

        with patch("customer_support.api.services.graph.api_graph") as mock_graph:
            mock_graph.get_state.side_effect = [prior_state, final_state]
            mock_graph.stream.return_value = [
                {
                    "type": "custom",
                    "data": {
                        "type": "token",
                        "content": "It is scheduled to dispatch today.",
                    },
                }
            ]

            generator = stream_continue_conversation(
                request=req,
                pool=self.mock_pool,
                current_user=self.current_user,
            )

            events = list(generator)
            joined_events = "".join(events)

            self.assertIn("event: conversation_resumed", joined_events)
            self.assertIn("event: token", joined_events)
            self.assertIn("It is scheduled to dispatch today.", joined_events)
            self.assertIn("event: complete", joined_events)

        # Verify only delta messages saved
        mock_save_msg.assert_called_once()
        saved = mock_save_msg.call_args.kwargs.get("messages")
        self.assertEqual(len(saved), 2)
        self.assertEqual(saved[0]["content"], "My tracking says pending")
        self.assertEqual(saved[1]["content"], "It is scheduled to dispatch today.")



class TestConversationDetailRetrieval(unittest.TestCase):

    def setUp(self):
        self.mock_pool = MagicMock()
        self.conversation_id = "00000000-0000-0000-0000-000000000001"
        self.user_id = "user-123"

    @patch("customer_support.api.services.chat_service.create_image_signed_url")
    @patch("customer_support.api.services.chat_service.get_conversation_messages")
    @patch("customer_support.api.services.chat_service.get_conversation_metadata")
    def test_get_conversation_detail_uses_database_messages(
        self,
        mock_get_metadata,
        mock_get_messages,
        mock_signed_url,
    ):
        """
        get_conversation_detail must retrieve all messages from public.conversation_messages
        and NOT query LangGraph checkpoints.
        """
        import datetime

        mock_get_metadata.return_value = {
            "conversation_id": self.conversation_id,
            "status": "awaiting_input",
            "created_at": datetime.datetime.now(),
            "updated_at": datetime.datetime.now(),
        }

        mock_get_messages.return_value = [
            {
                "message_id": 1,
                "role": "user",
                "content": "First issue",
                "storage_path": "path/to/img.png",
            },
            {
                "message_id": 2,
                "role": "assistant",
                "content": "First response",
                "storage_path": None,
            },
            {
                "message_id": 3,
                "role": "user",
                "content": "Clarification reply",
                "storage_path": None,
            },
        ]
        mock_signed_url.return_value = "https://signed.url/img.png"

        with patch("customer_support.api.services.graph.api_graph") as mock_graph:
            detail = get_conversation_detail(
                conversation_id=self.conversation_id,
                pool=self.mock_pool,
                user_id=self.user_id,
            )
            # LangGraph get_state should NEVER be called
            mock_graph.get_state.assert_not_called()

        self.assertEqual(len(detail.messages), 3)
        self.assertEqual(detail.messages[0].role, "user")
        self.assertEqual(detail.messages[0].image_url, "https://signed.url/img.png")
        self.assertEqual(detail.messages[1].role, "assistant")
        self.assertEqual(detail.messages[2].content, "Clarification reply")


if __name__ == "__main__":
    unittest.main()
