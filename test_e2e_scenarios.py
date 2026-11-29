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
    get_conversation_detail,
)
from customer_support.api.services.request_router import (
    RouterDecision,
    RequestRouterOutput,
)
from langchain_core.messages import HumanMessage, AIMessage


class MockQueryResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class InMemoryConnection:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def transaction(self):
        return self

    def execute(self, query: str, params: tuple = ()):
        norm = " ".join(query.strip().split()).upper()
        now = datetime.datetime.now(datetime.timezone.utc)

        # 1. conversation_ownership
        if "INSERT INTO PUBLIC.CONVERSATION_OWNERSHIP" in norm:
            conv_id = params[0]
            user_id = params[1]
            company_id = params[2] if len(params) > 2 else "crackers"
            self.db["ownership"][conv_id] = {
                "conversation_id": conv_id,
                "user_id": user_id,
                "company_id": company_id,
                "status": "active",
                "last_message_preview": None,
                "created_at": now,
                "updated_at": now,
            }
            return MockQueryResult([])

        if "FROM PUBLIC.COMPANIES" in norm:
            cid = params[0] if params else "crackers"
            return MockQueryResult([{
                "id": cid,
                "name": "Crackers" if cid == "crackers" else cid.title(),
                "domain": f"{cid}.shop",
                "support_email": f"support@{cid}.shop",
                "tagline": "Test tagline",
                "greeting": "Test greeting",
                "index": "crackers-customer-support-v2",
                "created_at": now,
                "updated_at": now,
            }])

        if "SELECT EXISTS" in norm and "FROM PUBLIC.CONVERSATION_OWNERSHIP" in norm:
            conv_id, user_id = params
            exists = (
                conv_id in self.db["ownership"]
                and self.db["ownership"][conv_id]["user_id"] == user_id
            )
            return MockQueryResult([{"is_owner": exists}])

        if "SELECT CONVERSATION_ID FROM PUBLIC.CONVERSATION_OWNERSHIP" in norm and "FOR UPDATE" in norm:
            conv_id = params[0]
            exists = conv_id in self.db["ownership"]
            return MockQueryResult([{"conversation_id": conv_id}] if exists else [])

        if "UPDATE PUBLIC.CONVERSATION_OWNERSHIP" in norm:
            if "STATUS = 'ACTIVE'" in norm and len(params) == 1:
                conv_id = params[0]
                if conv_id in self.db["ownership"]:
                    self.db["ownership"][conv_id]["status"] = "active"
                    self.db["ownership"][conv_id]["updated_at"] = now
                return MockQueryResult([])
            status, preview, conv_id = params
            if conv_id in self.db["ownership"]:
                self.db["ownership"][conv_id]["status"] = status
                self.db["ownership"][conv_id]["last_message_preview"] = preview
                self.db["ownership"][conv_id]["updated_at"] = now
            return MockQueryResult([])

        if "FROM PUBLIC.CONVERSATION_OWNERSHIP" in norm and "WHERE CONVERSATION_ID = %S AND USER_ID = %S" in norm:
            conv_id, user_id = params
            rec = self.db["ownership"].get(conv_id)
            if rec and rec["user_id"] == user_id:
                return MockQueryResult([rec])
            return MockQueryResult([])

        # 2. conversation_requests
        if "INSERT INTO PUBLIC.CONVERSATION_REQUESTS" in norm:
            if len(params) == 4:
                conv_id, company_id, orig_q, status = params
            else:
                conv_id, orig_q, status = params
                company_id = "crackers"
            actual_dict = orig_q.obj if hasattr(orig_q, "obj") else (orig_q if isinstance(orig_q, dict) else {})
            req_id = str(uuid4())
            rec = {
                "request_id": req_id,
                "conversation_id": conv_id,
                "company_id": company_id,
                "original_query": actual_dict,
                "intent": None,
                "status": status,
                "created_at": now,
                "updated_at": now,
            }
            self.db["requests"][req_id] = rec
            return MockQueryResult([{"request_id": req_id}])

        if "UPDATE PUBLIC.CONVERSATION_REQUESTS" in norm and "STATUS = 'FAILED'" in norm and "STATUS = 'PROCESSING'" in norm:
            timeout_sec = params[0]
            conv_id = params[1] if len(params) > 1 else None
            reaped = []
            for r in self.db["requests"].values():
                if r["status"] == "processing":
                    if conv_id and r["conversation_id"] != conv_id:
                        continue
                    age = (now - r["updated_at"]).total_seconds()
                    if age >= timeout_sec:
                        r["status"] = "failed"
                        r["updated_at"] = now
                        reaped.append({"request_id": r["request_id"], "conversation_id": r["conversation_id"]})
            return MockQueryResult(reaped)

        if "FROM PUBLIC.CONVERSATION_REQUESTS" in norm and "ORIGINAL_QUERY->>'IDEMPOTENCY_KEY' = %S" in norm:
            conv_id, idem_key = params
            for r in reversed(list(self.db["requests"].values())):
                orig_q = r.get("original_query") or {}
                if isinstance(orig_q, dict) and orig_q.get("idempotency_key") == idem_key and r["conversation_id"] == conv_id:
                    return MockQueryResult([r])
            return MockQueryResult([])

        if "UPDATE PUBLIC.CONVERSATION_REQUESTS" in norm:
            req_id = params[-1]
            if req_id in self.db["requests"]:
                rec = self.db["requests"][req_id]
                rec["updated_at"] = now
                if "STATUS = %S" in norm and "INTENT = %S" in norm:
                    rec["status"] = params[0]
                    rec["intent"] = params[1]
                elif "STATUS = %S" in norm:
                    rec["status"] = params[0]
                elif "INTENT = %S" in norm:
                    rec["intent"] = params[0]
            return MockQueryResult([])

        if "SELECT * FROM PUBLIC.CONVERSATION_REQUESTS WHERE REQUEST_ID = %S" in norm:
            req_id = params[0]
            rec = self.db["requests"].get(req_id)
            return MockQueryResult([rec] if rec else [])

        if "FROM PUBLIC.CONVERSATION_REQUESTS" in norm and "STATUS = 'AWAITING_INPUT'" in norm:
            conv_id = params[0]
            matching = [
                r for r in self.db["requests"].values()
                if r["conversation_id"] == conv_id and r["status"] == "awaiting_input"
            ]
            matching.sort(key=lambda x: x["updated_at"], reverse=True)
            return MockQueryResult(matching)

        if "FROM PUBLIC.CONVERSATION_REQUESTS" in norm and "STATUS = 'PROCESSING'" in norm:
            conv_id = params[0]
            matching = [
                r for r in self.db["requests"].values()
                if r["conversation_id"] == conv_id and r["status"] == "processing"
            ]
            matching.sort(key=lambda x: x["created_at"], reverse=True)
            return MockQueryResult(matching)

        if "FROM PUBLIC.CONVERSATION_REQUESTS" in norm and "WHERE CONVERSATION_ID = %S" in norm:
            conv_id = params[0]
            matching = [
                r for r in self.db["requests"].values()
                if r["conversation_id"] == conv_id
            ]
            matching.sort(key=lambda x: x["created_at"])
            return MockQueryResult(matching)

        # 3. conversation_messages
        if "SELECT COALESCE(MAX(SEQUENCE_NUMBER), 0) AS LAST_SEQUENCE" in norm:
            conv_id = params[0]
            msgs = [m for m in self.db["messages"] if m["conversation_id"] == conv_id]
            last_seq = max([m["sequence_number"] for m in msgs], default=0)
            return MockQueryResult([{"last_sequence": last_seq}])

        if "INSERT INTO PUBLIC.CONVERSATION_MESSAGES" in norm:
            conv_id, req_id, seq, role, content, storage_path = params
            msg_id = len(self.db["messages"]) + 1
            rec = {
                "message_id": msg_id,
                "conversation_id": conv_id,
                "request_id": req_id,
                "sequence_number": seq,
                "role": role,
                "content": content,
                "storage_path": storage_path,
                "created_at": now,
            }
            self.db["messages"].append(rec)
            return MockQueryResult([rec])

        if "FROM PUBLIC.CONVERSATION_MESSAGES" in norm and "WHERE CONVERSATION_ID = %S AND REQUEST_ID = %S" in norm:
            conv_id, req_id = params
            matching = [m for m in self.db["messages"] if m["conversation_id"] == conv_id and m["request_id"] == req_id]
            matching.sort(key=lambda x: x["sequence_number"])
            return MockQueryResult(matching)

        if "FROM PUBLIC.CONVERSATION_MESSAGES" in norm and "WHERE CONVERSATION_ID = %S" in norm:
            conv_id = params[0]
            matching = [m for m in self.db["messages"] if m["conversation_id"] == conv_id]
            matching.sort(key=lambda x: x["sequence_number"])
            return MockQueryResult(matching)

        if "FROM PUBLIC.CONVERSATION_MESSAGES" in norm and "ROLE = 'ASSISTANT'" in norm:
            req_id = params[0]
            matching = [
                m for m in self.db["messages"]
                if m["request_id"] == req_id and m["role"] == "assistant"
            ]
            matching.sort(key=lambda x: x["sequence_number"], reverse=True)
            return MockQueryResult(matching[:1])

        if "FROM PUBLIC.CONVERSATION_MESSAGES" in norm and "WHERE REQUEST_ID = %S" in norm:
            req_id = params[0]
            matching = [m for m in self.db["messages"] if m["request_id"] == req_id]
            matching.sort(key=lambda x: x["sequence_number"])
            return MockQueryResult(matching)

        # 4. conversation_precontext
        if "INSERT INTO PUBLIC.CONVERSATION_PRECONTEXT" in norm:
            conv_id, req_id, orig_q, intent, summary = params
            rec = {
                "conversation_id": conv_id,
                "request_id": req_id,
                "original_query": orig_q if isinstance(orig_q, dict) else {},
                "intent": intent,
                "summary": summary,
                "created_at": now,
            }
            self.db["precontext"].append(rec)
            return MockQueryResult([])

        if "FROM PUBLIC.CONVERSATION_PRECONTEXT" in norm:
            conv_id, limit = params
            matching = [
                p for p in self.db["precontext"]
                if p["conversation_id"] == conv_id
            ]
            matching.sort(key=lambda x: x["created_at"], reverse=True)
            return MockQueryResult(matching[:limit])

        print(f"[UNHANDLED QUERY]: {query} params: {params}")
        return MockQueryResult([])


class InMemoryDatabasePool:
    def __init__(self):
        self.db = {
            "ownership": {},
            "requests": {},
            "messages": [],
            "precontext": [],
        }

    def connection(self):
        return InMemoryConnection(self.db)


class TestEndToEndScenarios(unittest.TestCase):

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
    # Scenario 1: Multi-Request Customer Journey (Non-Streaming)
    # Turn 1: Request 1 starts -> interrupts for user input
    # Turn 2: Follow-up resumes Request 1 -> completes Request 1
    # Turn 3: Customer asks second question in same conversation -> router starts
    #         Request 2 -> Request 2 completes
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_multi_request_journey_non_streaming(
        self,
        mock_graph,
        mock_route,
    ):
        # --- TURN 1: Start Conversation (Request 1) ---
        interrupt_payload = {
            "type": "customer_input_required",
            "message": "Could you provide your order number?",
        }
        mock_interrupt = MagicMock()
        mock_interrupt.value = interrupt_payload

        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Could you provide your order number?"),
            ],
            "intent": "General Inquiry",
            "status": "awaiting_input",
            "__interrupt__": [mock_interrupt],
        }

        resp1 = start_conversation(
            request=StartConversationRequest(message="Where is my order?"),
            pool=self.pool,
            current_user=self.test_user,
        )
        conv_id = resp1.conversation_id
        self.assertEqual(resp1.status, "awaiting_input")
        self.assertTrue(resp1.requires_input)
        self.assertEqual(resp1.message, "Could you provide your order number?")

        # Verify DB state after Turn 1
        requests_after_1 = [
            r for r in self.pool.db["requests"].values() if r["conversation_id"] == conv_id
        ]
        self.assertEqual(len(requests_after_1), 1)
        req1_id = requests_after_1[0]["request_id"]
        self.assertEqual(requests_after_1[0]["status"], "awaiting_input")
        self.assertEqual(len(self.pool.db["messages"]), 2)

        # --- TURN 2: Customer Follows Up on Request 1 ---
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=req1_id,
            clarification_message=None,
            reasoning="Customer provided order number for pending order issue.",
        )

        prior_state = MagicMock()
        prior_state.values = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Could you provide your order number?"),
            ]
        }
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]
        mock_graph.get_state.return_value = prior_state

        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Where is my order?"),
                AIMessage(content="Could you provide your order number?"),
                HumanMessage(content="Order is #CR-8822"),
                AIMessage(content="Order #CR-8822 has shipped and arrives Friday!"),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        resp2 = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Order is #CR-8822"),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp2.status, "completed")
        self.assertFalse(resp2.requires_input)
        self.assertEqual(resp2.message, "Order #CR-8822 has shipped and arrives Friday!")

        # Verify DB state after Turn 2
        req1 = self.pool.db["requests"][req1_id]
        self.assertEqual(req1["status"], "completed")
        self.assertEqual(len(self.pool.db["messages"]), 4)

        # --- TURN 3: Customer Submits Unrelated Request 2 in Same Conversation ---
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="New inquiry about return policy.",
        )

        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="What is your return policy?"),
                AIMessage(content="You have 30 days to return unopened items."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }

        resp3 = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="What is your return policy?"),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp3.status, "completed")
        self.assertEqual(resp3.message, "You have 30 days to return unopened items.")

        # Verify DB state after Turn 3: exactly 2 distinct requests
        requests_after_3 = [
            r for r in self.pool.db["requests"].values() if r["conversation_id"] == conv_id
        ]
        self.assertEqual(len(requests_after_3), 2)
        req2_id = [r["request_id"] for r in requests_after_3 if r["request_id"] != req1_id][0]
        self.assertEqual(self.pool.db["requests"][req2_id]["status"], "completed")

        # Verify chronological sequence in message store
        conv_messages = [m for m in self.pool.db["messages"] if m["conversation_id"] == conv_id]
        self.assertEqual(len(conv_messages), 6)
        sequences = [m["sequence_number"] for m in conv_messages]
        self.assertEqual(sequences, [1, 2, 3, 4, 5, 6])
        self.assertEqual(conv_messages[0]["request_id"], req1_id)
        self.assertEqual(conv_messages[1]["request_id"], req1_id)
        self.assertEqual(conv_messages[2]["request_id"], req1_id)
        self.assertEqual(conv_messages[3]["request_id"], req1_id)
        self.assertEqual(conv_messages[4]["request_id"], req2_id)
        self.assertEqual(conv_messages[5]["request_id"], req2_id)

    # =========================================================================
    # Scenario 2: Multi-Request Ambiguity & Clarification Flow
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_multi_request_ambiguity_and_clarification(
        self,
        mock_graph,
        mock_route,
    ):
        conv_id = str(uuid4())
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "awaiting_input",
            "last_message_preview": None,
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        req1_id = str(uuid4())
        req2_id = str(uuid4())
        self.pool.db["requests"][req1_id] = {
            "request_id": req1_id,
            "conversation_id": conv_id,
            "original_query": {"text": "Billing issue"},
            "intent": "Billing",
            "status": "awaiting_input",
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }
        self.pool.db["requests"][req2_id] = {
            "request_id": req2_id,
            "conversation_id": conv_id,
            "original_query": {"text": "Login issue"},
            "intent": "Technical Support",
            "status": "awaiting_input",
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        # Step 1: Customer sends ambiguous "Yes" -> Router returns CLARIFY_ROUTING
        clarification_text = "I see both a billing question and a login issue open. Which one are you referring to?"
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CLARIFY_ROUTING,
            target_request_id=None,
            clarification_message=clarification_text,
            reasoning="Ambiguous reply with two open issues.",
        )

        resp = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Yes, please."),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp.status, "awaiting_input")
        self.assertTrue(resp.requires_input)
        self.assertEqual(resp.message, clarification_text)

        # Check DB: Both user message and clarification saved with request_id = None
        messages = [m for m in self.pool.db["messages"] if m["conversation_id"] == conv_id]
        self.assertEqual(len(messages), 2)
        self.assertIsNone(messages[0]["request_id"])
        self.assertEqual(messages[0]["content"], "Yes, please.")
        self.assertIsNone(messages[1]["request_id"])
        self.assertEqual(messages[1]["content"], clarification_text)

        # Step 2: Customer clarifies "The billing question" -> Router returns CONTINUE_REQUEST for req1
        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=req1_id,
            clarification_message=None,
            reasoning="Customer explicitly chose the billing issue.",
        )

        prior_state = MagicMock()
        prior_state.values = {"messages": [HumanMessage(content="Billing issue")]}
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]
        mock_graph.get_state.return_value = prior_state

        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Billing issue"),
                HumanMessage(content="The billing question"),
                AIMessage(content="Your refund has been approved!"),
            ],
            "intent": "Billing",
            "status": "completed",
        }

        resp2 = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="The billing question"),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp2.status, "completed")
        self.assertEqual(resp2.message, "Your refund has been approved!")

        self.assertEqual(self.pool.db["requests"][req1_id]["status"], "completed")
        self.assertEqual(self.pool.db["requests"][req2_id]["status"], "awaiting_input")

    # =========================================================================
    # Scenario 3: Complete Streaming Multi-Request Journey
    # =========================================================================
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_multi_request_streaming_journey(
        self,
        mock_graph,
        mock_route,
    ):
        mock_graph.stream.return_value = [
            {"type": "custom", "data": {"type": "token", "content": "Checking "}},
            {"type": "custom", "data": {"type": "token", "content": "your account."}},
        ]
        snapshot_1 = MagicMock()
        snapshot_1.values = {
            "messages": [
                HumanMessage(content="Help me"),
                AIMessage(content="Checking your account."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }
        snapshot_1.tasks = []
        mock_graph.get_state.return_value = snapshot_1

        gen1 = stream_start_conversation(
            request=StartConversationRequest(message="Help me"),
            pool=self.pool,
            current_user=self.test_user,
        )
        events1 = list(gen1)
        body1 = "".join(events1)

        self.assertIn("event: conversation_started", body1)
        self.assertIn("event: token", body1)
        self.assertIn("Checking ", body1)
        self.assertIn("your account.", body1)
        self.assertIn("event: complete", body1)

        conv_id = list(self.pool.db["ownership"].keys())[0]

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.NEW_REQUEST,
            target_request_id=None,
            clarification_message=None,
            reasoning="New inquiry in existing stream",
        )

        mock_graph.stream.return_value = [
            {"type": "custom", "data": {"type": "token", "content": "Shipping "}},
            {"type": "custom", "data": {"type": "token", "content": "takes 2 days."}},
        ]
        snapshot_2 = MagicMock()
        snapshot_2.values = {
            "messages": [
                HumanMessage(content="Shipping time?"),
                AIMessage(content="Shipping takes 2 days."),
            ],
            "intent": "General Inquiry",
            "status": "completed",
        }
        snapshot_2.tasks = []
        mock_graph.get_state.return_value = snapshot_2

        gen2 = stream_continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Shipping time?"),
            pool=self.pool,
            current_user=self.test_user,
        )
        events2 = list(gen2)
        body2 = "".join(events2)

        self.assertIn("event: conversation_resumed", body2)
        self.assertIn("event: token", body2)
        self.assertIn('"content": "Shipping "', body2)
        self.assertIn('"content": "takes 2 days."', body2)
        self.assertIn("event: complete", body2)
        self.assertEqual(len(self.pool.db["requests"]), 2)

    # =========================================================================
    # Scenario 4: Human Escalation Lifecycle Journey
    # =========================================================================
    @patch("customer_support.api.services.graph.api_graph")
    def test_escalation_lifecycle_journey(
        self,
        mock_graph,
    ):
        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="I was charged $500 mistakenly!"),
                AIMessage(content="I have escalated this case to our Billing Escalations team."),
            ],
            "intent": "Billing",
            "status": "escalated",
            "escalation": True,
        }

        resp = start_conversation(
            request=StartConversationRequest(message="I was charged $500 mistakenly!"),
            pool=self.pool,
            current_user=self.test_user,
        )
        self.assertEqual(resp.status, "escalated")
        self.assertFalse(resp.requires_input)

        requests = list(self.pool.db["requests"].values())
        self.assertEqual(requests[0]["status"], "escalated")
        pending = [r for r in requests if r["status"] == "awaiting_input"]
        self.assertEqual(len(pending), 0)

        # Turn 2: Customer asks another question in the same conversation after escalation
        with patch("customer_support.api.services.chat_service.route_conversation_message") as mock_route:
            mock_route.return_value = RequestRouterOutput(
                decision=RouterDecision.NEW_REQUEST,
                target_request_id=None,
                clarification_message=None,
                reasoning="Previous request was escalated; starting new request.",
            )
            mock_graph.invoke.return_value = {
                "messages": [
                    HumanMessage(content="Also what are your support operating hours?"),
                    AIMessage(content="Our support team operates 9 AM to 6 PM Monday to Friday."),
                ],
                "intent": "FAQ",
                "status": "completed",
            }
            resp2 = continue_conversation(
                request=ContinueConversationRequest(
                    conversation_id=resp.conversation_id,
                    message="Also what are your support operating hours?",
                ),
                pool=self.pool,
                current_user=self.test_user,
            )
            self.assertEqual(resp2.status, "completed")
            self.assertEqual(resp2.conversation_id, resp.conversation_id)
            self.assertEqual(resp2.message, "Our support team operates 9 AM to 6 PM Monday to Friday.")

            requests_after = list(self.pool.db["requests"].values())
            self.assertEqual(len(requests_after), 2)
            self.assertEqual(requests_after[0]["status"], "escalated")
            self.assertEqual(requests_after[1]["status"], "completed")

    # =========================================================================
    # Scenario 5: Conversation Detail Retrieval (Page Refresh)
    # =========================================================================
    @patch("customer_support.api.services.chat_service.create_image_signed_url")
    def test_conversation_detail_retrieval_after_refresh(
        self,
        mock_signed_url,
    ):
        mock_signed_url.return_value = "https://storage.supabase.co/signed/screenshot.png"

        conv_id = str(uuid4())
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "active",
            "last_message_preview": "Last message preview",
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        req1_id = str(uuid4())
        req2_id = str(uuid4())
        self.pool.db["messages"].extend([
            {
                "message_id": 1,
                "conversation_id": conv_id,
                "request_id": req1_id,
                "sequence_number": 1,
                "role": "user",
                "content": "First problem with screenshot",
                "storage_path": "user/conv/img.png",
                "created_at": datetime.datetime.now(datetime.timezone.utc),
            },
            {
                "message_id": 2,
                "conversation_id": conv_id,
                "request_id": req1_id,
                "sequence_number": 2,
                "role": "assistant",
                "content": "First solution",
                "storage_path": None,
                "created_at": datetime.datetime.now(datetime.timezone.utc),
            },
            {
                "message_id": 3,
                "conversation_id": conv_id,
                "request_id": None,
                "sequence_number": 3,
                "role": "assistant",
                "content": "Which issue are you referring to?",
                "storage_path": None,
                "created_at": datetime.datetime.now(datetime.timezone.utc),
            },
            {
                "message_id": 4,
                "conversation_id": conv_id,
                "request_id": req2_id,
                "sequence_number": 4,
                "role": "user",
                "content": "Second problem",
                "storage_path": None,
                "created_at": datetime.datetime.now(datetime.timezone.utc),
            },
        ])

        data = get_conversation_detail(
            conversation_id=conv_id,
            pool=self.pool,
            user_id=self.test_user_id,
        )

        self.assertEqual(str(data.conversation_id), conv_id)
        self.assertEqual(len(data.messages), 4)
        self.assertEqual(data.messages[0].content, "First problem with screenshot")
        self.assertEqual(data.messages[0].image_url, "https://storage.supabase.co/signed/screenshot.png")
        self.assertEqual(data.messages[1].content, "First solution")
        self.assertEqual(data.messages[2].content, "Which issue are you referring to?")
        self.assertEqual(data.messages[3].content, "Second problem")

    # =========================================================================
    # Scenario 6: Image Attachment Handling Across Continuations
    # =========================================================================
    @patch("customer_support.api.services.chat_service.process_uploaded_image")
    @patch("customer_support.api.services.chat_service.route_conversation_message")
    @patch("customer_support.api.services.graph.api_graph")
    def test_image_attachment_continuation(
        self,
        mock_graph,
        mock_route,
        mock_process_image,
    ):
        conv_id = str(uuid4())
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "awaiting_input",
            "last_message_preview": None,
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        req_id = str(uuid4())
        self.pool.db["requests"][req_id] = {
            "request_id": req_id,
            "conversation_id": conv_id,
            "original_query": {"text": "Website broke"},
            "intent": "Technical Support",
            "status": "awaiting_input",
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        mock_process_image.return_value = {
            "storage_path": f"{self.test_user_id}/{conv_id}/error.png",
            "image_analysis": "Screenshot shows 500 Internal Server Error on checkout button.",
        }

        mock_route.return_value = RequestRouterOutput(
            decision=RouterDecision.CONTINUE_REQUEST,
            target_request_id=req_id,
            clarification_message=None,
            reasoning="Customer provided error screenshot.",
        )

        prior_state = MagicMock()
        prior_state.values = {"messages": [HumanMessage(content="Website broke")]}
        prior_task = MagicMock()
        prior_task.interrupts = ["customer_input_required"]
        prior_state.tasks = [prior_task]
        mock_graph.get_state.return_value = prior_state

        mock_graph.invoke.return_value = {
            "messages": [
                HumanMessage(content="Website broke"),
                HumanMessage(content="Here is the screenshot"),
                AIMessage(content="We identified the checkout issue and deployed a fix."),
            ],
            "intent": "Technical Support",
            "status": "completed",
        }

        resp = continue_conversation(
            request=ContinueConversationRequest(conversation_id=conv_id, message="Here is the screenshot"),
            pool=self.pool,
            current_user=self.test_user,
            image_bytes=b"fake-png-bytes",
            image_content_type="image/png",
        )
        self.assertEqual(resp.status, "completed")

        mock_process_image.assert_called_once()
        messages = [m for m in self.pool.db["messages"] if m["conversation_id"] == conv_id]
        self.assertEqual(messages[0]["storage_path"], f"{self.test_user_id}/{conv_id}/error.png")

    # =========================================================================
    # Scenario 7: Concurrency Guard - Reject message during in-flight processing
    # =========================================================================
    def test_in_flight_processing_rejection(self):
        conv_id = str(uuid4())
        self.pool.db["ownership"][conv_id] = {
            "conversation_id": conv_id,
            "user_id": self.test_user_id,
            "status": "processing",
            "last_message_preview": None,
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        req_id = str(uuid4())
        self.pool.db["requests"][req_id] = {
            "request_id": req_id,
            "conversation_id": conv_id,
            "original_query": {"text": "In flight query"},
            "intent": None,
            "status": "processing",
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "updated_at": datetime.datetime.now(datetime.timezone.utc),
        }

        with self.assertRaises(ValueError) as cm:
            continue_conversation(
                request=ContinueConversationRequest(conversation_id=conv_id, message="Wait, also this!"),
                pool=self.pool,
                current_user=self.test_user,
            )
        self.assertIn("currently being processed", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
