import os
from pathlib import Path

import getpass
import httpx
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Supabase credentials are missing.")

email = input("Enter test email: ").strip()
password = getpass.getpass("Enter test password: ")

headers = {
    "apikey": SUPABASE_KEY,
    "Content-Type": "application/json",
}

# 1. Register user
signup_response = httpx.post(
    f"{SUPABASE_URL.rstrip('/')}/auth/v1/signup",
    headers=headers,
    json={
        "email": email,
        "password": password,
    },
    timeout=15,
)

print("\nSignup status:", signup_response.status_code)
print("Signup response:", signup_response.json())

if signup_response.status_code != 200:
    print("Stopping because signup failed.")
    raise SystemExit(1)

# 2. Authenticate user
login_response = httpx.post(
    f"{SUPABASE_URL.rstrip('/')}/auth/v1/token?grant_type=password",
    headers=headers,
    json={
        "email": email,
        "password": password,
    },
    timeout=15,
)

print("Login status:", login_response.status_code)

if login_response.status_code != 200:
    print("Login failed:", login_response.json())
    raise SystemExit(1)

session = login_response.json()

print("\nAuthentication successful.")
print("User ID:", session["user"]["id"])
print("\nAccess Token:")
print(session["access_token"])
print("\nRefresh token received:", bool(session.get("refresh_token")))