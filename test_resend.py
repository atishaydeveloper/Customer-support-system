import os
import resend
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

resend.api_key = os.getenv("RESEND_API_KEY")

if not resend.api_key:
    raise RuntimeError("RESEND_API_KEY not found.")

response = resend.Emails.send({
    "from": "Relay <onboarding@resend.dev>",
    "to": "atishayj288@gmail.com",
    "subject": "Crackers - Email Delivery Test",
    "html": "<p>Resend email delivery is working.</p>"
})

print("Email sent:", response)