import base64
import datetime
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
import uuid
from typing import Any

from customer_support.api.services.company_service import create_company, get_company
from customer_support.api.services.prompt_service import seed_default_prompts_for_company

logger = logging.getLogger(__name__)

_EPHEMERAL_ADMIN_SECRET = secrets.token_bytes(32)
_COMPANY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


class InviteRequiredError(PermissionError):
    """Raised when registering an admin for an existing company without a valid invite."""


class DuplicateAdminError(ValueError):
    """Raised when an admin account already exists for (email, company_id)."""


def normalize_company_id(company_id: str) -> str:
    return (company_id or "").strip().lower()


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_company_slug(company_id: str) -> str:
    slug = normalize_company_id(company_id)
    if not _COMPANY_ID_RE.match(slug):
        raise ValueError(
            "Company ID must be 2-63 characters using lowercase letters, numbers, and hyphens."
        )
    return slug


def hash_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not password or not stored_hash:
        return False
    try:
        scheme, salt_hex, dk_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected_dk = bytes.fromhex(dk_hex)
        actual_dk = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=2**14,
            r=8,
            p=1,
            dklen=len(expected_dk),
        )
        return hmac.compare_digest(actual_dk, expected_dk)
    except Exception:
        return False


def _hash_invite_code(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


def _get_admin_token_secret() -> bytes:
    configured = os.getenv("ADMIN_AUTH_SECRET", "").strip()
    if configured:
        return configured.encode("utf-8")

    # Derive an admin-only secret distinct from Supabase customer Auth JWTs.
    material = (
        os.getenv("ADMIN_DATABASE_URL", "").strip()
        or os.getenv("DATABASE_URL", "").strip()
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    if material:
        return hmac.new(
            b"relay-admin-session-secret-v1",
            material.encode("utf-8"),
            hashlib.sha256,
        ).digest()

    return _EPHEMERAL_ADMIN_SECRET


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(val: str) -> bytes:
    padded = val + "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def issue_admin_token(
    admin_account: dict[str, Any],
    *,
    company_id: str | None = None,
    ttl_seconds: int = 86400,
) -> str:
    now = int(time.time())
    scoped_company = normalize_company_id(company_id or admin_account["company_id"])
    payload = {
        "typ": "relay_admin_v1",
        "sub": str(admin_account["id"]),
        "email": normalize_email(admin_account["email"]),
        "full_name": admin_account.get("full_name"),
        "company_id": scoped_company,
        "role": str(admin_account.get("role") or "company_admin"),
        "iat": now,
        "exp": now + ttl_seconds,
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(_get_admin_token_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"relay_admin_v1.{payload_b64}.{_b64url_encode(sig)}"


def verify_admin_token(token: str) -> dict[str, Any] | None:
    if not token or not token.startswith("relay_admin_v1."):
        return None
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "relay_admin_v1":
        return None
    _, payload_b64, sig_b64 = parts
    try:
        expected_sig = hmac.new(
            _get_admin_token_secret(),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(actual_sig, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("typ") != "relay_admin_v1":
            return None
        if int(payload.get("exp") or 0) <= int(time.time()):
            return None
        if not payload.get("sub") or not payload.get("company_id"):
            return None
        return payload
    except Exception:
        return None


def ensure_admin_schema(admin_pool) -> None:
    """
    Idempotently create the dedicated `admin_auth` schema and tables,
    completely separated from customer Supabase Auth (`auth.users`) and customer chat tables.
    """
    if not admin_pool or not hasattr(admin_pool, "connection"):
        return

    statements = [
        "CREATE SCHEMA IF NOT EXISTS admin_auth;",
        """
        CREATE TABLE IF NOT EXISTS admin_auth.admin_accounts (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            company_id TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'company_admin',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (email, company_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS admin_auth.company_invites (
            id BIGSERIAL PRIMARY KEY,
            company_id TEXT NOT NULL,
            code_hash TEXT NOT NULL UNIQUE,
            created_by_admin_id TEXT,
            used_by_admin_id TEXT,
            used_at TIMESTAMPTZ,
            expires_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_admin_accounts_email_company
        ON admin_auth.admin_accounts (LOWER(email), company_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_admin_accounts_company
        ON admin_auth.admin_accounts (company_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_admin_invites_company
        ON admin_auth.company_invites (company_id, created_at DESC);
        """,
    ]

    try:
        with admin_pool.connection() as conn:
            for stmt in statements:
                conn.execute(stmt)
        logger.info("Dedicated admin_auth schema verified.")
    except Exception as exc:
        logger.warning("Admin schema ensure encountered a non-fatal error: %s", exc)


def get_admin_account_by_id(admin_pool, admin_id: str) -> dict[str, Any] | None:
    if not admin_pool or not hasattr(admin_pool, "connection") or not admin_id:
        return None
    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            SELECT id, email, full_name, company_id, role, is_active, created_at
            FROM admin_auth.admin_accounts
            WHERE id = %s;
            """,
            (admin_id,),
        )
        row = res.fetchone() if res else None
        return row if isinstance(row, dict) else None


def _consume_valid_invite(
    admin_pool,
    *,
    company_id: str,
    invite_code: str,
    admin_id: str,
) -> bool:
    code = (invite_code or "").strip()
    if not code:
        return False

    setup_code = os.getenv("ADMIN_SETUP_CODE", "").strip()
    if setup_code and hmac.compare_digest(code, setup_code):
        return True

    if not admin_pool or not hasattr(admin_pool, "connection"):
        return False

    code_hash = _hash_invite_code(code)
    now = datetime.datetime.now(datetime.timezone.utc)
    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            UPDATE admin_auth.company_invites
            SET used_by_admin_id = %s,
                used_at = NOW()
            WHERE company_id = %s
              AND code_hash = %s
              AND used_at IS NULL
              AND (expires_at IS NULL OR expires_at > %s)
            RETURNING id;
            """,
            (admin_id, company_id, code_hash, now),
        )
        row = res.fetchone() if res else None
        return bool(row)


def _has_valid_invite(admin_pool, *, company_id: str, invite_code: str) -> bool:
    code = (invite_code or "").strip()
    if not code:
        return False

    setup_code = os.getenv("ADMIN_SETUP_CODE", "").strip()
    if setup_code and hmac.compare_digest(code, setup_code):
        return True

    if not admin_pool or not hasattr(admin_pool, "connection"):
        return False

    code_hash = _hash_invite_code(code)
    now = datetime.datetime.now(datetime.timezone.utc)
    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            SELECT id
            FROM admin_auth.company_invites
            WHERE company_id = %s
              AND code_hash = %s
              AND used_at IS NULL
              AND (expires_at IS NULL OR expires_at > %s);
            """,
            (company_id, code_hash, now),
        )
        row = res.fetchone() if res else None
        return bool(row)


def register_company_admin(
    app_pool,
    admin_pool,
    *,
    company_id: str,
    email: str,
    password: str,
    full_name: str | None = None,
    company_name: str | None = None,
    domain: str | None = None,
    support_email: str | None = None,
    tagline: str | None = None,
    greeting: str | None = None,
    index: str | None = None,
    invite_code: str | None = None,
) -> dict[str, Any]:
    """
    Create a dedicated company admin account in `admin_auth.admin_accounts`.

    - If `company_id` does not exist yet in `public.companies`: registers the new company
      and creates its initial admin account bound strictly to that `company_id`.
    - If `company_id` already exists: blocks arbitrary signup unless a valid invite code
      scoped to `company_id` (or `ADMIN_SETUP_CODE`) is provided.
    """
    slug = validate_company_slug(company_id)
    norm_email = normalize_email(email)
    if "@" not in norm_email:
        raise ValueError("A valid email address is required.")

    pw_hash = hash_password(password)
    existing_company = get_company(app_pool, slug) if app_pool else None

    if existing_company is not None:
        if not _has_valid_invite(admin_pool, company_id=slug, invite_code=invite_code or ""):
            raise InviteRequiredError(
                f"Company '{slug}' is already registered. Enter an invite code from an existing '{slug}' admin to join."
            )
    else:
        reg_code = os.getenv("ADMIN_REGISTRATION_CODE", "").strip()
        if reg_code and not hmac.compare_digest((invite_code or "").strip(), reg_code):
            raise InviteRequiredError(
                "A valid Relay registration code is required to register a new company."
            )
        clean_name = (company_name or "").strip()
        if not clean_name:
            raise ValueError("Company name is required when registering a new company.")

    # Check duplicate account for (email, company_id) before mutating anything
    with admin_pool.connection() as conn:
        dup_res = conn.execute(
            """
            SELECT id
            FROM admin_auth.admin_accounts
            WHERE LOWER(email) = %s AND company_id = %s;
            """,
            (norm_email, slug),
        )
        if dup_res and dup_res.fetchone():
            raise DuplicateAdminError(
                f"An admin account for '{norm_email}' already exists under company '{slug}'."
            )

    if existing_company is None:
        comp_payload = {
            "id": slug,
            "name": (company_name or "").strip(),
            "domain": (domain or "").strip() or f"{slug}.com",
            "support_email": (support_email or "").strip() or f"support@{slug}.com",
            "tagline": (tagline or "").strip() or "Customer support and assistance.",
            "greeting": (greeting or "").strip()
            or f"Hi! I'm the {(company_name or slug).strip()} support assistant. How can I help you today?",
            "index": (index or "").strip() or "crackers-customer-support-v2",
        }
        existing_company = create_company(app_pool, comp_payload)
        try:
            seed_default_prompts_for_company(app_pool, slug)
        except Exception as exc:
            logger.warning("Failed to seed default prompts for new company %s: %s", slug, exc)

    admin_id = f"adm-{uuid.uuid4().hex[:12]}"
    clean_full_name = (full_name or "").strip() or None

    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            INSERT INTO admin_auth.admin_accounts
                (id, email, password_hash, full_name, company_id, role, is_active)
            VALUES (%s, %s, %s, %s, %s, 'company_admin', TRUE)
            RETURNING id, email, full_name, company_id, role, is_active, created_at;
            """,
            (admin_id, norm_email, pw_hash, clean_full_name, slug),
        )
        account = res.fetchone() if res else None

    if not isinstance(account, dict):
        account = {
            "id": admin_id,
            "email": norm_email,
            "full_name": clean_full_name,
            "company_id": slug,
            "role": "company_admin",
            "is_active": True,
        }

    if invite_code:
        _consume_valid_invite(
            admin_pool,
            company_id=slug,
            invite_code=invite_code,
            admin_id=admin_id,
        )

    token = issue_admin_token(account, company_id=slug)
    return {
        "token": token,
        "admin": {
            "id": account["id"],
            "email": account["email"],
            "full_name": account.get("full_name"),
            "company_id": slug,
            "role": account.get("role", "company_admin"),
        },
        "company": existing_company,
    }


def authenticate_company_admin(
    admin_pool,
    app_pool,
    *,
    company_id: str,
    email: str,
    password: str,
) -> dict[str, Any] | None:
    """
    Authenticate an admin strictly against `admin_auth.admin_accounts` for the supplied `company_id`.
    """
    norm_company = normalize_company_id(company_id)
    norm_email = normalize_email(email)
    if not norm_company or not norm_email or not password:
        return None

    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            SELECT id, email, password_hash, full_name, company_id, role, is_active
            FROM admin_auth.admin_accounts
            WHERE LOWER(email) = %s AND company_id = %s AND is_active = TRUE;
            """,
            (norm_email, norm_company),
        )
        account = res.fetchone() if res else None

        # Superadmins provisioned with company_id = '*' may sign into '*' or a specific existing company
        if not isinstance(account, dict):
            sup_res = conn.execute(
                """
                SELECT id, email, password_hash, full_name, company_id, role, is_active
                FROM admin_auth.admin_accounts
                WHERE LOWER(email) = %s AND company_id = '*' AND role = 'superadmin' AND is_active = TRUE;
                """,
                (norm_email,),
            )
            sup = sup_res.fetchone() if sup_res else None
            if isinstance(sup, dict):
                if norm_company != "*" and app_pool is not None and not get_company(app_pool, norm_company):
                    return None
                account = sup

    if not isinstance(account, dict):
        return None
    if not verify_password(password, str(account.get("password_hash") or "")):
        return None

    if norm_company != "*" and account.get("company_id") != "*":
        if app_pool is not None and not get_company(app_pool, norm_company):
            return None

    scoped_company = "*" if account.get("company_id") == "*" and norm_company == "*" else norm_company
    token = issue_admin_token(account, company_id=scoped_company)
    return {
        "token": token,
        "admin": {
            "id": account["id"],
            "email": account["email"],
            "full_name": account.get("full_name"),
            "company_id": scoped_company,
            "role": account.get("role", "company_admin"),
        },
    }


def create_company_invite(
    admin_pool,
    *,
    company_id: str,
    created_by_admin_id: str,
    ttl_hours: int = 168,
) -> dict[str, Any]:
    slug = validate_company_slug(company_id)
    code = f"RLY-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    code_hash = _hash_invite_code(code)
    expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=ttl_hours)

    with admin_pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO admin_auth.company_invites
                (company_id, code_hash, created_by_admin_id, expires_at)
            VALUES (%s, %s, %s, %s);
            """,
            (slug, code_hash, created_by_admin_id, expires_at),
        )

    return {
        "company_id": slug,
        "invite_code": code,
        "expires_at": expires_at.isoformat(),
    }


def create_admin_account_cli(
    admin_pool,
    *,
    company_id: str,
    email: str,
    password: str,
    full_name: str | None = None,
    role: str = "company_admin",
) -> dict[str, Any]:
    """Operator helper for provisioning an admin or superadmin in `admin_auth.admin_accounts`."""
    slug = "*" if company_id.strip() == "*" and role == "superadmin" else validate_company_slug(company_id)
    norm_email = normalize_email(email)
    pw_hash = hash_password(password)
    admin_id = f"adm-{uuid.uuid4().hex[:12]}"

    with admin_pool.connection() as conn:
        res = conn.execute(
            """
            INSERT INTO admin_auth.admin_accounts
                (id, email, password_hash, full_name, company_id, role, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id, email, full_name, company_id, role, is_active;
            """,
            (admin_id, norm_email, pw_hash, full_name, slug, role),
        )
        row = res.fetchone() if res else None
        return row if isinstance(row, dict) else {
            "id": admin_id,
            "email": norm_email,
            "full_name": full_name,
            "company_id": slug,
            "role": role,
        }
