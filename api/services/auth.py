import logging
import os

import httpx

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from customer_support.api.services.admin_auth_service import (
    get_admin_account_by_id,
    normalize_company_id,
    verify_admin_token,
)

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """
    Validate the Supabase access token and return the authenticated user.
    """

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_ANON_KEY")

    if not supabase_url or not supabase_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is not configured.",
        )

    access_token = credentials.credentials

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {access_token}",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{supabase_url.rstrip('/')}/auth/v1/user",
                headers=headers,
            )

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is unavailable.",
        ) from exc

    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to verify authentication.",
        )

    user = response.json()

    if not user.get("id"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication response.",
        )

    return user


def _get_admin_pool(request: Request):
    app_state = getattr(getattr(request, "app", None), "state", None)
    if not app_state:
        return None
    return getattr(app_state, "admin_db_pool", None) or getattr(app_state, "db_pool", None)


async def get_current_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """
    Validate a Relay Admin session token (`relay_admin_v1.*`) against the dedicated
    admin auth database (`admin_auth.admin_accounts`). Customer Supabase JWTs are rejected.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = verify_admin_token(credentials.credentials)
    if claims is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired admin session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    admin_id = str(claims.get("sub") or "")
    token_company_id = normalize_company_id(str(claims.get("company_id") or ""))
    admin_pool = _get_admin_pool(request)

    if admin_pool is not None and hasattr(admin_pool, "connection"):
        account = get_admin_account_by_id(admin_pool, admin_id)
        if not account or not account.get("is_active"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin account not found or inactive.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        db_company = normalize_company_id(str(account.get("company_id") or ""))
        db_role = str(account.get("role") or "company_admin").lower()
        if db_company != "*" and db_company != token_company_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin session company scope mismatch.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return {
            "auth_source": "admin_db",
            "id": str(account["id"]),
            "email": account.get("email"),
            "full_name": account.get("full_name"),
            "company_id": token_company_id,
            "role": db_role,
        }

    return {
        "auth_source": "admin_db",
        "id": admin_id,
        "email": claims.get("email"),
        "full_name": claims.get("full_name"),
        "company_id": token_company_id,
        "role": str(claims.get("role") or "company_admin").lower(),
    }


def _parse_csv_env(var_name: str) -> set[str]:
    raw = os.getenv(var_name, "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def get_admin_access(request: Request, current_user: dict) -> dict:
    """
    Resolve admin privileges.

    When authenticated via `get_current_admin` (`auth_source == 'admin_db'`),
    access is strictly scoped to the admin's `company_id` from `admin_auth.admin_accounts`
    (or superadmin when `role == 'superadmin'` and `company_id == '*'`).
    """
    if current_user.get("auth_source") == "admin_db":
        role = str(current_user.get("role") or "company_admin").lower()
        scoped_company = normalize_company_id(str(current_user.get("company_id") or ""))
        is_superadmin = role == "superadmin" and scoped_company == "*"
        allowed_companies = [] if is_superadmin else ([scoped_company] if scoped_company else [])
        is_admin = is_superadmin or bool(allowed_companies)
        return {
            "user": current_user,
            "user_id": str(current_user.get("id") or ""),
            "email": current_user.get("email"),
            "full_name": current_user.get("full_name"),
            "company_id": scoped_company,
            "is_admin": is_admin,
            "is_superadmin": is_superadmin,
            "allowed_companies": allowed_companies,
        }

    user_id = str(current_user.get("id") or "")
    email = str(current_user.get("email") or "").strip().lower()
    app_metadata = current_user.get("app_metadata") or {}

    is_superadmin = False
    allowed_companies: set[str] = set()

    # 1. Server-managed app_metadata claims (unit-test compatibility)
    role = str(app_metadata.get("role") or "").lower()
    if role in ("superadmin", "owner") or app_metadata.get("is_superadmin") is True:
        is_superadmin = True
    elif role == "admin" or app_metadata.get("is_admin") is True:
        company_ids = app_metadata.get("company_ids")
        if isinstance(company_ids, list) and company_ids:
            allowed_companies.update(str(cid) for cid in company_ids if cid)
        else:
            is_superadmin = True

    # 2. Environment-configured bootstrap superadmins
    admin_emails = _parse_csv_env("ADMIN_EMAILS")
    admin_user_ids = _parse_csv_env("ADMIN_USER_IDS")
    if (email and email in admin_emails) or (user_id and user_id.lower() in admin_user_ids):
        is_superadmin = True

    # 3. Database tenant-admin table (`public.company_admins`)
    pool = getattr(getattr(request, "app", None), "state", None)
    db_pool = getattr(pool, "db_pool", None) if pool else None
    if db_pool is not None and hasattr(db_pool, "connection") and user_id:
        try:
            with db_pool.connection() as conn:
                res = conn.execute(
                    """
                    SELECT company_id, role
                    FROM public.company_admins
                    WHERE user_id = %s;
                    """,
                    (user_id,),
                )
                rows = res.fetchall() or []
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    cid = str(row.get("company_id") or "")
                    db_role = str(row.get("role") or "").lower()
                    if cid == "*" or db_role == "superadmin":
                        is_superadmin = True
                    elif cid:
                        allowed_companies.add(cid)
        except Exception as exc:
            logger.debug("Admin role DB lookup skipped/failed: %s", exc)

    is_admin = is_superadmin or bool(allowed_companies)
    return {
        "user": current_user,
        "user_id": user_id,
        "email": current_user.get("email"),
        "full_name": current_user.get("full_name"),
        "company_id": sorted(allowed_companies)[0] if allowed_companies else ("*" if is_superadmin else None),
        "is_admin": is_admin,
        "is_superadmin": is_superadmin,
        "allowed_companies": sorted(allowed_companies),
    }


async def require_admin(
    request: Request,
    current_user: dict = Depends(get_current_admin),
) -> dict:
    """Require any authenticated admin or superadmin."""
    access = get_admin_access(request, current_user)
    if not access["is_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return access


async def require_superadmin(
    request: Request,
    current_user: dict = Depends(get_current_admin),
) -> dict:
    """Require platform-wide superadmin privileges."""
    access = get_admin_access(request, current_user)
    if not access["is_superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin privileges required.",
        )
    return access


async def require_company_admin(
    company_id: str,
    request: Request,
    current_user: dict = Depends(get_current_admin),
) -> dict:
    """Require admin authorization specifically scoped to `company_id` (or superadmin)."""
    access = get_admin_access(request, current_user)
    if not access["is_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    if not access["is_superadmin"] and company_id not in access["allowed_companies"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You are not authorized to manage company '{company_id}'.",
        )
    return access