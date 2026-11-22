import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import httpx
from dotenv import load_dotenv

load_dotenv()

supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_ANON_KEY")

email = input("Enter your test account email: ").strip()

response = httpx.post(
    f"{supabase_url.rstrip('/')}/auth/v1/otp",
    headers={
        "apikey": supabase_key,
        "Content-Type": "application/json",
    },
    json={
        "email": email,
        "create_user": True,
    },
    timeout=15,
)

print("Status:", response.status_code)
print("Response:", response.json())