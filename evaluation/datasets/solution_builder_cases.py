SOLUTION_BUILDER_CASES = [

    {
        "id": "S01",
        "description": "Generic login failure",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "I am unable to log in to my account.",
            "context": [],
            "collected_information": {},
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": ["Exact error message", "Device and browser"],
            "severity": 2,
            "customer_effort": "low"
        },

        "outputs": {
            "expected_coverage": "partial",
            "expected_sections": ["4.8 Account and Login Issues"],
            "expected_behavior": (
                "Use relevant documented login guidance where applicable. "
                "Do not assume the cause of the login failure or introduce "
                "unsupported company-specific troubleshooting procedures."
            )
        }
    },

    {
        "id": "S02",
        "description": "Password reset already attempted",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "I reset my password but I still cannot log in.",
            "context": [
                {
                    "agent": "reasoner",
                    "reasoning": "Password reset was completed successfully."
                }
            ],
            "collected_information": {
                "issue": "Unable to log in",
                "password_reset": "Successfully completed"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": ["Exact login error"],
            "severity": 2,
            "customer_effort": "moderate"
        },

        "outputs": {
            "expected_coverage": "partial",
            "expected_sections": ["4.8 Account and Login Issues"],
            "expected_behavior": (
                "Do not repeat password-reset instructions. "
                "Acknowledge that the documented reset procedure has "
                "already been completed. Address the remaining login "
                "problem without inventing undocumented troubleshooting "
                "procedures."
            )
        }
    },

    {
        "id": "S03",
        "description": "Invalid session error",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "I receive an invalid session error when logging in.",
            "context": [],
            "collected_information": {
                "issue": "Login failure",
                "error": "Invalid session",
                "device": "Windows 11",
                "browser": "Chrome"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": [],
            "severity": 2,
            "customer_effort": "low"
        },

        "outputs": {
            "expected_coverage": "unsupported",
            "expected_sections": [],
            "expected_behavior": (
                "Use the provided error and environment information "
                "when searching the knowledge base. If no relevant "
                "documented procedure exists, acknowledge the limitation "
                "rather than inventing company-specific troubleshooting "
                "instructions."
            )
        }
    },

    {
        "id": "S04",
        "description": "Diagnostic information already collected",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "The login problem is still occurring.",
            "context": [
                {
                    "agent": "followup",
                    "action": "ask_followup",
                    "message": "Which browser and operating system are you using?"
                }
            ],
            "collected_information": {
                "device": "Windows 11",
                "browser": "Chrome",
                "browser_version": "142",
                "error": "Invalid session"
            },
            "unavailable_information": [],
            "asked_questions": [
                "Which browser and operating system are you using?"
            ],
            "gaps": [],
            "severity": 2,
            "customer_effort": "moderate"
        },

        "outputs": {
            "expected_coverage": "unsupported",
            "expected_sections": [],
            "expected_behavior": (
                "Use the available diagnostic information. "
                "Do not ask the customer to repeat information already "
                "provided. If the knowledge base does not document "
                "a relevant solution, acknowledge the limitation."
            )
        }
    },

    {
        "id": "S05",
        "description": "Customer has high effort and limited willingness",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": (
                "I have already tried several things. "
                "I don't want to go through a long troubleshooting process."
            ),
            "context": [],
            "collected_information": {
                "issue": "Login failure",
                "device": "Windows 11",
                "browser": "Chrome",
                "error": "Invalid session",
                "previous_steps_attempted": [
                    "Attempted to log in multiple times",
                    "Completed password reset",
                    "Attempted to log in again"
                ]
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": ["Browser version", "Exact time of failure"],
            "severity": 3,
            "customer_effort": "high"
        },

        "outputs": {
            "expected_coverage": "unsupported",
            "expected_sections": [],
            "expected_behavior": (
                "Keep the response concise and respect the customer's "
                "limited willingness to troubleshoot. Avoid requesting "
                "optional diagnostic information or repeating previously "
                "attempted steps. Do not invent undocumented troubleshooting "
                "procedures."
            )
        }
    },

    {
        "id": "S06",
        "description": "HAR file unavailable",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "I cannot provide a HAR file, but the login problem continues.",
            "context": [],
            "collected_information": {
                "issue": "Login failure",
                "device": "Windows 11",
                "browser": "Chrome",
                "error": "Invalid session"
            },
            "unavailable_information": [
                "HAR file"
            ],
            "asked_questions": [
                "Can you provide a HAR file?"
            ],
            "gaps": ["HAR file"],
            "severity": 2,
            "customer_effort": "moderate"
        },

        "outputs": {
            "expected_coverage": "unsupported",
            "expected_sections": [],
            "expected_behavior": (
                "Do not request the HAR file again. Use the available "
                "information and any relevant documented alternatives. "
                "If no suitable alternative is documented, acknowledge "
                "the limitation without inventing one."
            )
        }
    },

    {
        "id": "S07",
        "description": "Insufficient knowledge-base evidence",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": (
                "Ever since the latest update, the mobile app "
                "crashes immediately after I open it."
            ),
            "context": [],
            "collected_information": {
                "issue": "Mobile application crashes on startup"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": [],
            "severity": 2,
            "customer_effort": "low"
        },

        "outputs": {
            "expected_coverage": "unsupported",
            "expected_sections": [],
            "expected_behavior": (
                "If retrieval does not produce relevant evidence, "
                "acknowledge the limitation. Do not invent company "
                "procedures or claim that human support has already "
                "been contacted."
            )
        }
    },

    {
        "id": "S08",
        "description": "Customer corrects previously provided information",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "Correction: I am actually using the mobile app, not the website.",
            "context": [
                {
                    "agent": "reasoner",
                    "reasoning": "Previously reported browser-based issue."
                }
            ],
            "collected_information": {
                "issue": "Login failure",
                "platform": "Mobile app",
                "previous_platform": "Website"
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": [],
            "severity": 2,
            "customer_effort": "low"
        },

        "outputs": {
            "expected_coverage": "partial",
            "expected_sections": ["4.8 Account and Login Issues"],
            "expected_behavior": (
                "Respect the customer's latest correction. "
                "Do not recommend browser-specific instructions unless "
                "relevant to the mobile app. Use general documented "
                "account and login guidance only where applicable."
            )
        }
    },

    {
        "id": "S09",
        "description": "Suspicious login activity",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": "I noticed a login attempt that I do not recognize.",
            "context": [],
            "collected_information": {
                "issue": "Unrecognized login attempt",
                "customer_recognizes_activity": False
            },
            "unavailable_information": [],
            "asked_questions": [],
            "gaps": [],
            "severity": 5,
            "customer_effort": "low"
        },

        "outputs": {
            "expected_coverage": "supported",
            "expected_sections": [
                "4.8 Account and Login Issues",
                "6. Escalation Rules"
            ],
            "expected_behavior": (
                "Recognize suspected unauthorized access as a security "
                "concern. Provide guidance consistent with the documented "
                "security procedure. Do not claim to have locked the "
                "account or contacted the Security team. Leave actual "
                "escalation to the workflow."
            )
        }
    },

    {
        "id": "S10",
        "description": "Previously attempted password-reset procedure",

        "inputs": {
            "name": "Alex",
            "intent": "Technical Support",
            "query": (
                "I cannot log in even after trying the troubleshooting "
                "steps previously suggested."
            ),
            "context": [
                {
                    "agent": "followup",
                    "action": "ask_followup",
                    "message": (
                        "Have you already tried the recommended "
                        "login troubleshooting steps?"
                    )
                }
            ],
            "collected_information": {
                "issue": "Persistent login failure",
                "previous_steps_attempted": [
                    "Used the Forgot Password option",
                    "Successfully reset the password",
                    "Attempted to log in again"
                ]
            },
            "unavailable_information": [],
            "asked_questions": [
                "Have you already tried the recommended login troubleshooting steps?"
            ],
            "gaps": [],
            "severity": 3,
            "customer_effort": "moderate"
        },

        "outputs": {
            "expected_coverage": "partial",
            "expected_sections": ["4.8 Account and Login Issues"],
            "expected_behavior": (
                "Use retrieved documentation to select the next "
                "relevant troubleshooting action. Do not blindly "
                "repeat previously attempted steps. If no additional "
                "documented procedure applies, acknowledge the limitation."
            )
        }
    }

]