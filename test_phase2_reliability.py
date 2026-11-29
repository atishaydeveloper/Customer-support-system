import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4
import datetime

from customer_support.api.schemas.requests import (
    StartConversationRequest,
    ContinueConversationRequest,
)
from customer_support.api.services.chat_service import (
    start_conversation,
    continue_conversation,
    stream_start_conversation,
    stream_continue_conversation,
)
from customer_support.api.services.request_service import (
    create_request,
    reap_stale_processing_requests,
    get_request_by_idempotency_key,
)
from customer_support.api.services.message_service import (
    save_messages,
    get_conversation_messages,
)
from customer_support.api.services.request_router import (
    RouterDecision,
    RequestRouterOutput,
)
from langchain_core.messages import HumanMessage, AIMessage

from test_e2e_scenarios import InMemoryDatabasePool


class TestPhase2Reliability(unittest.TestCase):

    def setUp(self):
        self.pool = InMemoryDatabasePool()
        self.test_user_id = "test-customer-uuid-001"
        self.test_user = {
            "id": self.test_user_id,
            "email": "customer@example.com",
            "user_metadata": {"full_name": "Alice Customer"},
        }
        self.precontext_patcher = patch("customer_support.api.services.chat_service._save_request_precontext")
        self.mock_precontext = self.precontext_patcher.start()
        self.addCleanup(self.precontext_patcher.stop)

    # =========================================================================
    # Test 1: Stale / Abandoned Processing Requests Reaping
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_stale_processing_request_reaped_automatically(
        self,
        mock_graph,
        mock_route,
    ):
        conv_id = str(uuid4())
        past_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=10)

        # Conversation ownership in 'processing'
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "processing",
            "last_message_preview": None,
            "created_at": past_time,
            "updated_at": past_time,
        }

        # Abandoned request stuck in 'processing' from 10 minutes ago
        stale_req_id = str(uuid4())
        self.pool.db["requests"][stale_req_id] = {
            "request_id": stale_req_id,
            "conversation_id": conv_id,
            "original_query": {"text": "Old query"},
            "intent": None,
            "status": "processing",
            "created_at": past_time,
            "updated_at": past_time,
        }

        # Verify reap function marks it as failed
        reaped_count = reap_stale_processing_requests(self.pool, conv_id, stale_timeout_seconds=300)
        self.assertEqual(reaped_count, 1)
        self.assertEqual(self.pool.db["requests"][stale_req_id]["status"], "failed")

        # Now customer continues with a new message
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="New request",
        )
        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Hello again"),
                AIMessage(content="Hello! How can I help you today?"),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        # continue_conversation should not be blocked and should proceed smoothly
        resp = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Hello again"),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp.status, "completed")
        self.assertIn("Hello! How can I help", resp.message)

    # =========================================================================
    # Test 2: Idempotency Key Prevents Duplicate Graph Executions
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_idempotency_key_returns_cached_response(
        self,
        mock_graph,
        mock_route,
    ):
        conv_id = str(uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "active",
            "last_message_preview": None,
            "created_at": now,
            "updated_at": now,
        }

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="New order question",
        )
        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Your order is out for delivery."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        idem_key = "client-uuid-send-001"

        # First call with idempotency key
        resp1 = continue_conversation(
            request=ContinueConversationRequest(
                conversation_id=conv_id,
                message="Where is my order?",
                idempotency_key=idem_key,
            ),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp1.status, "completed")
        self.assertEqual(resp1.message, "Your order is out for delivery.")
        self.assertEqual(mock_graph.invoke.call_count, 1)

        # Retry with the exact same idempotency key
        resp2 = continue_conversation(
            request=ContinueConversationRequest(
                conversation_id=conv_id,
                message="Where is my order?",
                idempotency_key=idem_key,
            ),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp2.status, "completed")
        self.assertEqual(resp2.message, "Your order is out for delivery.")
        # Graph was NOT invoked again!
        self.assertEqual(mock_graph.invoke.call_count, 1)

    # =========================================================================
    # Test 3: Message Service Deduplication on Retry
    # =========================================================================
    def test_message_service_deduplication_on_retry(self):
        conv_id = str(uuid4())
        req_id = str(uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "active",
            "last_message_preview": None,
            "created_at": now,
            "updated_at": now,
        }

        messages = [
            {"role": "user", "content": "Hello", "storage_path": None},
            {"role": "assistant", "content": "Hi there!", "storage_path": None},
        ]

        # First save
        saved1 = save_messages(self.pool, conv_id, req_id, messages)
        self.assertEqual(len(saved1), 2)
        self.assertEqual(len(self.pool.db["messages"]), 2)

        # Repeated save (e.g. API retry)
        saved2 = save_messages(self.pool, conv_id, req_id, messages)
        self.assertEqual(len(saved2), 2)
        # Message count in database remained 2, no duplicates inserted
        self.assertEqual(len(self.pool.db["messages"]), 2)

    # =========================================================================
    # Test 4: SSE GeneratorExit Graceful Cleanup
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_sse_generator_exit_cleans_up_request_state(
        self,
        mock_graph,
        mock_route,
    ):
        conv_id = str(uuid4())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "active",
            "last_message_preview": None,
            "created_at": now,
            "updated_at": now,
        }

        req_id = str(uuid4())
        self.pool.db["requests"][req_id] = {
            "request_id": req_id,
            "conversation_id": conv_id,
            "original_query": {"text": "How do I return?"},
            "intent": "Returns",
            "status": "awaiting_input",
            "created_at": now,
            "updated_at": now,
        }

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=req_id,
            clarification_message=None,
            reasoning="Resuming return request",
        )

        prior_state = MagicMock()
        prior_state.values = {"messages": [HumanMessage(content="How do I return?")]}
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]
        mock_graph.get_state.return_value = prior_state

        def fake_stream(*args, **kwargs):
            yield {"type": "custom", "data": {"type": "token", "content": "You can return "}}
            yield {"type": "custom", "data": {"type": "token", "content": "within 30 days."}}

        mock_graph.stream.side_effect = fake_stream

        gen = stream_continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Here is info"),
            pool=self.pool,
            current_user=self.test_user,
        )

        # Consumer starts reading the stream
        first_event = next(gen)
        self.assertIn("conversation_resumed", first_event)
        second_event = next(gen)
        self.assertIn("token", second_event)

        # Client disconnects! Calling gen.close() triggers GeneratorExit inside the generator
        gen.close()

        # Check request status in database: NOT left in 'processing'!
        updated_req = self.pool.db["requests"][req_id]
        self.assertIn(updated_req["status"], ["awaiting_input", "completed", "failed"])
        self.assertNotEqual(updated_req["status"], "processing")

    # =========================================================================
    # Test 5: Persistence Failure Transitions Request to 'failed'
    # =========================================================================
    @patch("customer_support.api.services.chat_service.save_messages")
    @patch("customer_support.api.services.graph.api_graph")
    def test_persistence_failure_marks_request_failed(
        self,
        mock_graph,
        mock_save,
    ):
        mock_save.side_effect = RuntimeError("Database connection died during save_messages")
        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="My site is down"),
                AIMessage(content="We are looking into it."),
            ],
            "intent": "Technical Support",
            "status": "completed",
        }

        with self.assertRaises(RuntimeError):
            start_conversation(
                request=StartConversationRequest(message="My site is down"),
                pool=self.pool,
                current_user=self.test_user,
            )

        # Verify the created request status is 'failed', not 'completed' or 'processing'
        requests = list(self.pool.db["requests"].values())
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
