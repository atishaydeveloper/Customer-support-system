"""
Evaluation datasets for Agent Intent, Routing, Transitions, Policies, and Escalation.
Evaluated deterministically without requiring live LLM calls.
"""

INTENT_EVALUATION_CASES = [
    # General Inquiry (Information seeking, no active problem)
    {
        "case_id": "INT-01",
        "query": "What payment methods do you accept on Crackers?",
        "expected_intent": "General Inquiry",
        "description": "Payment information inquiry",
    },
    {
        "case_id": "INT-02",
        "query": "How many days does standard shipping take, and is there free delivery?",
        "expected_intent": "General Inquiry",
        "description": "Shipping information inquiry",
    },
    {
        "case_id": "INT-03",
        "query": "What is your refund and return policy for festive bundles?",
        "expected_intent": "General Inquiry",
        "description": "Return policy inquiry",
    },
    {
        "case_id": "INT-04",
        "query": "Where are your store locations and what are your phone support hours?",
        "expected_intent": "General Inquiry",
        "description": "General company contact inquiry",
    },

    # Billing (Active billing / payment failure requiring investigation)
    {
        "case_id": "INT-05",
        "query": "My bank account was debited ₹1,499 but my order was not confirmed.",
        "expected_intent": "Billing",
        "description": "Payment deducted but order failed",
    },
    {
        "case_id": "INT-06",
        "query": "I was charged twice on my credit card for order #CK-8942.",
        "expected_intent": "Billing",
        "description": "Duplicate transaction dispute",
    },
    {
        "case_id": "INT-07",
        "query": "It has been 12 days since my return was approved and I still have not received my refund.",
        "expected_intent": "Billing",
        "description": "Delayed refund investigation",
    },
    {
        "case_id": "INT-08",
        "query": "The invoice sent with my parcel has an incorrect GST calculation and extra charge.",
        "expected_intent": "Billing",
        "description": "Invoice charge dispute",
    },

    # Technical Support (Login, account, website errors)
    {
        "case_id": "INT-09",
        "query": "I am getting a 500 internal server error when clicking the checkout button.",
        "expected_intent": "Technical Support",
        "description": "Website checkout crash",
    },
    {
        "case_id": "INT-10",
        "query": "I reset my password but I still get an 'invalid credentials' error when logging in.",
        "expected_intent": "Technical Support",
        "description": "Account login authentication failure",
    },
    {
        "case_id": "INT-11",
        "query": "The mobile app keeps crashing immediately upon launching the catalog.",
        "expected_intent": "Technical Support",
        "description": "App crash bug",
    },
    {
        "case_id": "INT-12",
        "query": "Two-factor authentication code is not arriving on my phone or email.",
        "expected_intent": "Technical Support",
        "description": "2FA delivery failure",
    },
]

ROUTING_EVALUATION_CASES = [
    {
        "case_id": "ROUTE-01",
        "description": "No pending requests in conversation",
        "pending_requests": [],
        "message": "Where is my order?",
        "expected_decision": "NEW_REQUEST",
        "expected_target_id": None,
    },
    {
        "case_id": "ROUTE-02",
        "description": "Single pending request, customer provides requested order number",
        "pending_requests": [
            {
                "request_id": "req-101",
                "original_query": {"text": "Where is my parcel?"},
                "intent": "General Inquiry",
                "last_question": "Could you provide your order number?",
            }
        ],
        "message": "My order number is CK-9921",
        "expected_decision": "CONTINUE_REQUEST",
        "expected_target_id": "req-101",
    },
    {
        "case_id": "ROUTE-03",
        "description": "Single pending request, but customer asks an unrelated new inquiry",
        "pending_requests": [
            {
                "request_id": "req-101",
                "original_query": {"text": "Where is my parcel?"},
                "intent": "General Inquiry",
                "last_question": "Could you provide your order number?",
            }
        ],
        "message": "Actually, do you have sparkler gift packs in stock?",
        "expected_decision": "NEW_REQUEST",
        "expected_target_id": None,
    },
    {
        "case_id": "ROUTE-04",
        "description": "Multiple pending requests with ambiguous answer",
        "pending_requests": [
            {
                "request_id": "req-201",
                "original_query": {"text": "Website broke on checkout"},
                "intent": "Technical Support",
                "last_question": "What browser are you using?",
            },
            {
                "request_id": "req-202",
                "original_query": {"text": "Double charged on card"},
                "intent": "Billing",
                "last_question": "What is the transaction reference?",
            },
        ],
        "message": "Yes, I did that yesterday",
        "expected_decision": "CLARIFY_ROUTING",
        "expected_target_id": None,
    },
    {
        "case_id": "ROUTE-05",
        "description": "Multiple pending requests, customer explicitly answers the technical browser question",
        "pending_requests": [
            {
                "request_id": "req-201",
                "original_query": {"text": "Website broke on checkout"},
                "intent": "Technical Support",
                "last_question": "What browser are you using?",
            },
            {
                "request_id": "req-202",
                "original_query": {"text": "Double charged on card"},
                "intent": "Billing",
                "last_question": "What is the transaction reference?",
            },
        ],
        "message": "I am using Google Chrome on Windows 11",
        "expected_decision": "CONTINUE_REQUEST",
        "expected_target_id": "req-201",
    },
]

ESCALATION_EVALUATION_CASES = [
    {
        "case_id": "ESC-01",
        "description": "Unresolved duplicate deduction after 48 hours",
        "intent": "Billing",
        "unresolved_hours": 72,
        "is_fraud_or_legal": False,
        "expected_escalation": True,
        "expected_handler": "billing_handler",
    },
    {
        "case_id": "ESC-02",
        "description": "Formal legal notice regarding safety defect",
        "intent": "Technical Support",
        "unresolved_hours": 2,
        "is_fraud_or_legal": True,
        "expected_escalation": True,
        "expected_handler": "technical_support_handler",
    },
    {
        "case_id": "ESC-03",
        "description": "Routine question about shipping fees",
        "intent": "General Inquiry",
        "unresolved_hours": 0,
        "is_fraud_or_legal": False,
        "expected_escalation": False,
        "expected_handler": None,
    },
    {
        "case_id": "ESC-04",
        "description": "First report of payment failure within 24 hours",
        "intent": "Billing",
        "unresolved_hours": 4,
        "is_fraud_or_legal": False,
        "expected_escalation": False,
        "expected_handler": None,
    },
]
