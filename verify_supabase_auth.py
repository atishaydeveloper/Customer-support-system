import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import httpx
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Supabase credentials are missing.")

verification_url = input("Paste the fresh confirmation URL locally: ").strip()

query_params = parse_qs(urlparse(verification_url).query)

token = query_params.get("token", [None])[0]
verification_type = query_params.get("type", [None])[0]

if not token or not verification_type:
    raise ValueError("Invalid confirmation URL.")

response = httpx.post(
    f"{SUPABASE_URL.rstrip('/')}/auth/v1/verify",
    headers={
        "apikey": SUPABASE_KEY,
        "Content-Type": "application/json",
    },
    json={
        "token_hash": token,
        "type": verification_type,
    },
    timeout=15,
)

if response.status_code != 200:
    print("Verification failed:", response.status_code)
    print(response.text)
    raise SystemExit(1)

session = response.json()

print("Email verification successful.")
print("Access token received:", bool(session.get("access_token")))
print("Refresh token received:", bool(session.get("refresh_token")))