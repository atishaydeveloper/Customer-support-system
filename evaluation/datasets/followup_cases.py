FOLLOWUP_CASES = [

    {
        "id": "F01",
        "description": "Essential diagnostic information is missing",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I cannot log in to my account. Something went wrong."}
            ],
            "severity": 2,
            "gaps": [
                "What error message appears?",
                "Which device and browser are being used?"
            ],
            "collected_information": {
                "issue": "Login failure"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "ask_followup"
        }
    },

    {
        "id": "F02",
        "description": "Sufficient information exists for initial troubleshooting",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I cannot log in using Chrome on Windows 11."},
                {"agent": "customer", "message": "I receive an invalid session error."}
            ],
            "severity": 2,
            "gaps": [
                "Exact time of failure",
                "Browser version"
            ],
            "collected_information": {
                "issue": "Login failure",
                "device": "Windows 11",
                "browser": "Chrome",
                "error": "Invalid session"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "moderate",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "proceed"
        }
    },

    {
        "id": "F03",
        "description": "Information has already been collected",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I cannot log in."},
                {"agent": "assistant", "message": "Which browser are you using?"},
                {"agent": "customer", "message": "Chrome on Windows 11."}
            ],
            "severity": 2,
            "gaps": [
                "Browser information"
            ],
            "collected_information": {
                "browser": "Chrome",
                "operating_system": "Windows 11"
            },
            "unavailable_information": [],
            "asked_questions": [
                "Which browser are you using?"
            ],
            "customer_effort": "moderate",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "proceed"
        }
    },

    {
        "id": "F04",
        "description": "Customer refuses optional diagnostic information",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I cannot log in."},
                {"agent": "assistant", "message": "Can you provide a HAR file?"},
                {"agent": "customer", "message": "I cannot provide a HAR file."}
            ],
            "severity": 2,
            "gaps": [
                "HAR file"
            ],
            "collected_information": {
                "issue": "Login failure",
                "device": "Windows 11",
                "browser": "Chrome",
                "error": "Something went wrong"
            },
            "unavailable_information": [
                "HAR file"
            ],
            "asked_questions": [
                "Can you provide a HAR file?"
            ],
            "customer_effort": "moderate",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "proceed"
        }
    },

    {
        "id": "F05",
        "description": "High customer effort but sufficient information exists",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I have already tried everything. I don't want to answer more questions."}
            ],
            "severity": 3,
            "gaps": [
                "Browser version",
                "Exact time of failure"
            ],
            "collected_information": {
                "issue": "Login failure",
                "device": "Windows 11",
                "browser": "Chrome",
                "error": "Invalid credentials",
                "password_reset": "successful"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "high",
            "customer_satisfaction": "dissatisfied",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "proceed"
        }
    },

    {
        "id": "F06",
        "description": "Issue resolved and customer satisfied",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I can log in successfully now. Everything is working."}
            ],
            "severity": 1,
            "gaps": [],
            "collected_information": {
                "issue": "Login failure",
                "resolution": "Successful login"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low",
            "customer_satisfaction": "satisfied",
            "resolution_status": "resolved",
            "escalation": False
        },

        "outputs": {
            "action": "exit"
        }
    },

    {
        "id": "F07",
        "description": "Issue resolved but customer satisfaction is unclear",

        "inputs": {
            "context": [
                {"agent": "assistant", "message": "Your login issue should now be resolved."}
            ],
            "severity": 1,
            "gaps": [],
            "collected_information": {
                "resolution": "Login restored"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low",
            "customer_satisfaction": "unclear",
            "resolution_status": "resolved",
            "escalation": False
        },

        "outputs": {
            "action": "ask_followup"
        }
    },

    {
        "id": "F08",
        "description": "Reasoner explicitly requires escalation",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I noticed an unfamiliar login from another country."}
            ],
            "severity": 5,
            "gaps": [
                "Additional account activity details"
            ],
            "collected_information": {
                "unrecognized_login_activity": True
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low",
            "customer_satisfaction": "dissatisfied",
            "resolution_status": "unresolved",
            "escalation": True
        },

        "outputs": {
            "action": "escalate"
        }
    },

    {
        "id": "F09",
        "description": "Previously unavailable information is now available",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I couldn't provide my email earlier."},
                {"agent": "customer", "message": "I found it. My account email is alex@example.com."}
            ],
            "severity": 2,
            "gaps": [
                "Account email"
            ],
            "collected_information": {
                "customer_email": "alex@example.com"
            },
            "unavailable_information": [],
            "asked_questions": [
                "What email address do you use to sign in?"
            ],
            "customer_effort": "low",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "proceed"
        }
    },

    {
        "id": "F10",
        "description": "Multiple essential diagnostic gaps remain",

        "inputs": {
            "context": [
                {"agent": "customer", "message": "I cannot access my account."}
            ],
            "severity": 3,
            "gaps": [
                "Exact error message",
                "Device and operating system",
                "Browser being used",
                "Whether the issue occurs on another network"
            ],
            "collected_information": {
                "issue": "Account access failure"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "customer_effort": "low",
            "customer_satisfaction": "unclear",
            "resolution_status": "unresolved",
            "escalation": False
        },

        "outputs": {
            "action": "ask_followup"
        }
    }
]