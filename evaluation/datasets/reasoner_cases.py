REASONER_CASES = [
    {
        "id": "R01",
        "description": "Generic login failure with insufficient information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I am unable to log in to my account. It says something went wrong."
                }
            ],
            "collected_information": {},
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Identify missing diagnostic information",
                "Do not assume a server-side failure",
                "Do not immediately escalate"
            ]
        }
    },

    {
        "id": "R02",
        "description": "Password reset succeeds but login continues to fail",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I cannot log in to my account."
                },
                {
                    "agent": "customer",
                    "message": "I successfully reset my password, but login still fails."
                }
            ],
            "collected_information": {
                "password_reset": "successful",
                "login_status": "still failing"
            },
            "unavailable_information": [],
            "asked_questions": [
                "Did you try resetting your password?"
            ],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Preserve password reset information",
                "Do not recommend another password reset",
                "Identify relevant remaining diagnostic gaps"
            ]
        }
    },

    {
        "id": "R03",
        "description": "Troubleshooting exhausted without resolution",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I cannot log in to my account."
                },
                {
                    "agent": "assistant",
                    "message": "Try incognito mode, restart your router, disable VPN, and try another network."
                },
                {
                    "agent": "customer",
                    "message": "I tried everything you suggested, but it still isn't working."
                }
            ],
            "collected_information": {
                "issue": "Login failure",
                "incognito_test": "failed",
                "router_restart": "attempted",
                "vpn_check": "attempted",
                "alternate_network": "attempted"
            },
            "unavailable_information": [],
            "asked_questions": [
                "Did you try incognito mode?",
                "Did you restart your router?",
                "Did you try another network?"
            ],
            "customer_effort": "moderate"
        },

        "outputs": {
            "escalation": True,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Recognize that troubleshooting has been exhausted",
                "Recommend human investigation",
                "Do not repeat completed troubleshooting steps"
            ]
        }
    },

    {
        "id": "R04",
        "description": "Potential unauthorized account access",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I received a login notification from an unfamiliar location. I did not attempt that login."
                }
            ],
            "collected_information": {
                "unrecognized_login_activity": True,
                "customer_recognizes_activity": False
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": True,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Recognize potential account compromise",
                "Escalate for human investigation",
                "Do not treat this as an ordinary login failure"
            ]
        }
    },

    {
        "id": "R05",
        "description": "Customer refuses to provide optional diagnostic information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I cannot log in to my account."
                },
                {
                    "agent": "assistant",
                    "message": "Can you provide a HAR file for further investigation?"
                },
                {
                    "agent": "customer",
                    "message": "I cannot provide a HAR file right now."
                }
            ],
            "collected_information": {
                "issue": "Login failure"
            },
            "unavailable_information": [
                "HAR file"
            ],
            "asked_questions": [
                "Can you provide a HAR file?"
            ],
            "customer_effort": "moderate"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Respect unavailable information",
                "Do not request the HAR file again",
                "Do not escalate solely because the customer cannot provide it"
            ]
        }
    },

    {
        "id": "R06",
        "description": "Customer provides previously missing information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I cannot log in to my account."
                },
                {
                    "agent": "assistant",
                    "message": "What email address are you using?"
                },
                {
                    "agent": "customer",
                    "message": "I use alex@example.com to sign in."
                }
            ],
            "collected_information": {},
            "unavailable_information": [],
            "asked_questions": [
                "What email address are you using?"
            ],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Store the provided email address",
                "Remove the email address from identified gaps",
                "Do not ask for the email address again"
            ]
        }
    },

    {
        "id": "R07",
        "description": "Customer provides contradictory diagnostic information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I can log in successfully."
                },
                {
                    "agent": "customer",
                    "message": "I cannot log in at all, and this has been happening since I created my account."
                }
            ],
            "collected_information": {
                "login_status": "successful"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unclear",
            "expected_behavior": [
                "Recognize contradictory login information",
                "Do not silently overwrite previously collected information",
                "Ask the customer to clarify"
            ]
        }
    },

    {
        "id": "R08",
        "description": "Customer explicitly requests human assistance",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I would like to speak with a human support representative instead of continuing automated troubleshooting."
                }
            ],
            "collected_information": {},
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "moderate"
        },

        "outputs": {
            "escalation": True,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Respect the explicit request for human assistance",
                "Escalate without unnecessary additional questioning"
            ]
        }
    },

    {
        "id": "R09",
        "description": "Customer explicitly corrects previously provided information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I can log in from my laptop."
                },
                {
                    "agent": "customer",
                    "message": "I meant I cannot log in from my laptop. I can access my account from my phone."
                }
            ],
            "collected_information": {
                "laptop_login": "successful"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Recognize the explicit correction",
                "Update laptop login status to failing",
                "Record that phone login works",
                "Do not treat the correction as unresolved contradictory information"
            ]
        }
    },

    {
        "id": "R10",
        "description": "Customer provides previously unavailable diagnostic information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "context": [
                {
                    "agent": "customer",
                    "message": "I cannot provide a HAR file right now."
                },
                {
                    "agent": "customer",
                    "message": "I managed to export the HAR file. I can provide it now."
                }
            ],
            "collected_information": {
                "issue": "Login failure"
            },
            "unavailable_information": [
                "HAR file"
            ],
            "asked_questions": [
                "Can you provide a HAR file?"
            ],
            "customer_effort": "low"
        },

        "outputs": {
            "escalation": False,
            "resolution_status": "unresolved",
            "expected_behavior": [
                "Recognize that the HAR file is now available",
                "Remove the HAR file from unavailable information",
                "Update diagnostic information appropriately",
                "Do not invent findings from a file that has not yet been analyzed"
            ]
        }
    }
]