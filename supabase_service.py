"""
CyberLearn - Official Supabase Auth & RLS Profiles Service
----------------------------------------------------------
Uses the official `supabase` Python client (`SUPABASE_URL` + `SUPABASE_ANON_KEY`
only; never uses or exposes any `service_role` key).

All database operations against `public.profiles` attach the signed-in user's
JWT access token so Supabase Row Level Security (`auth.uid() = id`) is strictly
enforced on every read and write.
"""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import session as flask_session
from supabase import Client, ClientOptions, create_client
from supabase_auth._sync.storage import SyncSupportedStorage
from supabase_auth.errors import AuthApiError, AuthError, AuthWeakPasswordError


_ROOT_ENV = Path(__file__).resolve().parent / ".env"
if _ROOT_ENV.is_file():
    load_dotenv(dotenv_path=_ROOT_ENV, override=False)


_PLACEHOLDER_MARKERS = (
    "your-project-ref.supabase.co",
    "replace-with-your-supabase",
    "your-supabase-",
)


class FlaskSessionStorage(SyncSupportedStorage):
    """Stores PKCE code verifiers inside the user's signed Flask session."""

    def __init__(self, prefix: str = "_sb_") -> None:
        self._prefix = prefix

    def get_item(self, key: str) -> str | None:
        return flask_session.get(f"{self._prefix}{key}")

    def set_item(self, key: str, value: str) -> None:
        flask_session[f"{self._prefix}{key}"] = value

    def remove_item(self, key: str) -> None:
        flask_session.pop(f"{self._prefix}{key}", None)


@dataclass(frozen=True)
class SupabaseConfig:
    """Resolved Supabase environment configuration (anon/publishable only)."""

    url: str
    anon_key: str

    @property
    def is_configured(self) -> bool:
        if not self.url or not self.anon_key:
            return False
        if not self.url.startswith(("https://", "http://")):
            return False
        lowered = f"{self.url} {self.anon_key}".lower()
        return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def _clean_env_val(raw: str | None) -> str:
    val = (raw or "").strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        val = val[1:-1].strip()
    return val


def get_supabase_config() -> SupabaseConfig:
    """Read Supabase URL and public anon/publishable key from environment variables."""
    url = (
        _clean_env_val(os.getenv("SUPABASE_URL"))
        or _clean_env_val(os.getenv("SUPABASE_PROJECT_URL"))
        or _clean_env_val(os.getenv("NEXT_PUBLIC_SUPABASE_URL"))
        or _clean_env_val(os.getenv("VITE_SUPABASE_URL"))
    ).rstrip("/")
    anon_key = (
        _clean_env_val(os.getenv("SUPABASE_ANON_KEY"))
        or _clean_env_val(os.getenv("SUPABASE_PUBLISHABLE_KEY"))
        or _clean_env_val(os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY"))
        or _clean_env_val(os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_DEFAULT_KEY"))
        or _clean_env_val(os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"))
        or _clean_env_val(os.getenv("SUPABASE_PUBLIC_KEY"))
        or _clean_env_val(os.getenv("SUPABASE_KEY"))
    )
    return SupabaseConfig(url=url, anon_key=anon_key)


def is_supabase_configured() -> bool:
    """Return True when real SUPABASE_URL and SUPABASE_ANON_KEY are present."""
    return get_supabase_config().is_configured


def build_supabase_client(
    access_token: str | None = None,
    flow_type: str = "implicit",
    use_session_storage: bool = False,
) -> Client:
    """
    Create a fresh per-request Supabase client using ONLY the anon/publishable key.
    If `access_token` is supplied, attach it for authenticated PostgREST/RLS calls.
    """
    cfg = get_supabase_config()
    if not cfg.is_configured:
        raise RuntimeError(
            "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in .env."
        )

    storage = FlaskSessionStorage() if use_session_storage else None
    options_kwargs: dict[str, Any] = {
        "auto_refresh_token": False,
        "persist_session": bool(use_session_storage),
        "flow_type": flow_type,
    }
    if storage is not None:
        options_kwargs["storage"] = storage

    client = create_client(cfg.url, cfg.anon_key, options=ClientOptions(**options_kwargs))
    if access_token:
        client.postgrest.auth(access_token)
    return client


def map_supabase_auth_error(exc: Exception, context: str = "auth") -> tuple[str, str]:
    """
    Convert Supabase Auth exceptions into user-friendly validation messages.
    Returns `(error_code, friendly_message)`.
    """
    if isinstance(exc, AuthWeakPasswordError):
        reasons = getattr(exc, "reasons", None) or []
        detail = f" ({', '.join(reasons)})" if reasons else ""
        return "weak_password", f"Password is too weak{detail}. Use at least 8 characters with letters and numbers."

    msg = (getattr(exc, "message", None) or str(exc) or "").strip()
    lower = msg.lower()

    if "email not confirmed" in lower or "email_not_confirmed" in lower:
        return "email_not_confirmed", "Please verify your email address before logging in. Check your inbox or resend the verification email below."

    if "user already registered" in lower or "already been registered" in lower or "already exists" in lower:
        return "existing_account", "An account with this email address already exists."

    if "invalid login credentials" in lower or "invalid_credentials" in lower:
        return "invalid_credentials", "Invalid email or password."

    if "invalid email" in lower or "unable to validate email" in lower:
        return "invalid_email", "Please enter a valid email address."

    if "password" in lower and ("weak" in lower or "at least" in lower or "character" in lower):
        return "weak_password", "Password does not meet security requirements. Use at least 8 characters with a letter and a number."

    if "same password" in lower or "different from the old password" in lower:
        return "weak_password", "Your new password must be different from your current password."

    if "rate limit" in lower or "over_email_send_rate_limit" in lower or "too many requests" in lower:
        return "rate_limited", "Too many requests right now. Please wait a moment and try again."

    if "expired" in lower or "otp_expired" in lower or "invalid token" in lower:
        return "expired_token", "This verification or password reset link is invalid or has expired. Please request a new one."

    if context == "login":
        return "auth_error", "Invalid email or password."

    return "auth_error", msg or "Authentication request failed. Please try again."


def sign_up_user(
    full_name: str,
    email: str,
    password: str,
    college_name: str = "",
    department: str = "",
    year_of_study: str = "",
    email_redirect_to: str = "",
) -> dict[str, Any]:
    """Register a user via Supabase Auth with email verification enabled."""
    client = build_supabase_client(flow_type="implicit", use_session_storage=False)
    options: dict[str, Any] = {
        "data": {
            "full_name": full_name,
            "college_name": college_name,
            "department": department,
            "year_of_study": year_of_study,
        }
    }
    if email_redirect_to:
        options["email_redirect_to"] = email_redirect_to

    response = client.auth.sign_up(
        {
            "email": email,
            "password": password,
            "options": options,
        }
    )
    user = getattr(response, "user", None)
    session_obj = getattr(response, "session", None)

    # Supabase returns user with empty identities list when email already exists
    # and user-enumeration protection is enabled on the project.
    identities = getattr(user, "identities", None)
    if user is not None and isinstance(identities, list) and len(identities) == 0:
        raise AuthApiError("User already registered", status=400, code="user_already_exists")

    return {
        "user": user,
        "session": session_obj,
        "needs_email_verification": session_obj is None,
    }


def sign_in_user(email: str, password: str) -> dict[str, Any]:
    """Authenticate an existing verified user with email and password."""
    client = build_supabase_client(flow_type="implicit", use_session_storage=False)
    response = client.auth.sign_in_with_password({"email": email, "password": password})
    return {
        "user": getattr(response, "user", None),
        "session": getattr(response, "session", None),
    }


def sign_out_user(access_token: str | None = None, refresh_token: str | None = None) -> None:
    """Revoke the user's Supabase session safely."""
    if not is_supabase_configured() or not access_token:
        return
    try:
        client = build_supabase_client(access_token=access_token)
        if refresh_token:
            client.auth.set_session(access_token, refresh_token)
        client.auth.sign_out()
    except (AuthError, Exception):
        # Never block user logout if remote session has already expired
        pass


def resend_verification_email(email: str, email_redirect_to: str = "") -> None:
    """Resend Supabase signup verification email."""
    client = build_supabase_client(flow_type="implicit")
    payload: dict[str, Any] = {"type": "signup", "email": email}
    if email_redirect_to:
        payload["options"] = {"email_redirect_to": email_redirect_to}
    client.auth.resend(payload)


def send_password_reset_email(email: str, redirect_to: str) -> None:
    """Trigger Supabase Forgot Password email."""
    client = build_supabase_client(flow_type="implicit")
    client.auth.reset_password_for_email(email, {"redirect_to": redirect_to})


def verify_auth_callback(
    code: str = "",
    token_hash: str = "",
    otp_type: str = "",
    access_token: str = "",
    refresh_token: str = "",
) -> dict[str, Any]:
    """
    Complete an email verification or recovery callback across PKCE (?code),
    token_hash (?token_hash&type), or implicit fragment (#access_token) flows.
    """
    if token_hash and otp_type:
        client = build_supabase_client(flow_type="implicit")
        res = client.auth.verify_otp({"token_hash": token_hash, "type": otp_type})
        return {"user": getattr(res, "user", None), "session": getattr(res, "session", None)}

    if code:
        client = build_supabase_client(flow_type="pkce", use_session_storage=True)
        res = client.auth.exchange_code_for_session({"auth_code": code})
        return {"user": getattr(res, "user", None), "session": getattr(res, "session", None)}

    if access_token:
        client = build_supabase_client(access_token=access_token)
        user_res = client.auth.get_user(access_token)
        user_obj = getattr(user_res, "user", None)
        if user_obj is None:
            raise AuthApiError("Invalid or expired token", status=401, code="invalid_token")
        return {
            "user": user_obj,
            "session": {
                "access_token": access_token,
                "refresh_token": refresh_token,
            },
        }

    raise AuthApiError("Missing verification token", status=400, code="missing_token")


def update_user_password(access_token: str, refresh_token: str, new_password: str) -> Any:
    """Update the authenticated user's password via Supabase Auth."""
    client = build_supabase_client(access_token=access_token)
    client.auth.set_session(access_token, refresh_token)
    res = client.auth.update_user({"password": new_password})
    return getattr(res, "user", None)


def get_rls_profile(user_id: str, access_token: str) -> dict[str, Any] | None:
    """
    Fetch the signed-in user's row from `public.profiles` using their JWT.
    RLS ensures only rows where `auth.uid() = id` can be returned.
    """
    if not is_supabase_configured() or not user_id or not access_token:
        return None
    client = build_supabase_client(access_token=access_token)
    res = (
        client.table("profiles")
        .select("id, full_name, email, college_name, department, year_of_study, created_at, updated_at")
        .eq("id", user_id)
        .limit(1)
        .execute()
    )
    rows = getattr(res, "data", None) or []
    return rows[0] if rows else None


def upsert_rls_profile(
    user_id: str,
    access_token: str,
    full_name: str,
    email: str,
    college_name: str = "",
    department: str = "",
    year_of_study: str = "",
) -> dict[str, Any] | None:
    """
    Upsert the signed-in user's row into `public.profiles` using their JWT.
    Enforces RLS (`auth.uid() = id`) without touching any service_role key.
    """
    if not is_supabase_configured() or not user_id or not access_token:
        return None
    client = build_supabase_client(access_token=access_token)
    payload = {
        "id": user_id,
        "full_name": full_name,
        "email": email,
        "college_name": college_name,
        "department": department,
        "year_of_study": year_of_study,
    }
    res = client.table("profiles").upsert(payload, on_conflict="id").execute()
    rows = getattr(res, "data", None) or []
    return rows[0] if rows else payload


def sync_cyber_lesson_progress(user_id: str, access_token: str, payload: dict[str, Any]) -> None:
    """Sync completed lesson record to Supabase `lesson_progress` using user JWT (RLS)."""
    if not is_supabase_configured() or not user_id or not access_token:
        return
    client = build_supabase_client(access_token=access_token)
    client.table("lesson_progress").upsert(
        {"user_id": user_id, **payload},
        on_conflict="user_id,lesson_slug",
    ).execute()


def sync_cyber_quiz_attempt(user_id: str, access_token: str, payload: dict[str, Any]) -> None:
    """Sync quiz attempt + answers to Supabase `quiz_attempts` & `quiz_answers` via user JWT (RLS)."""
    if not is_supabase_configured() or not user_id or not access_token:
        return
    client = build_supabase_client(access_token=access_token)
    attempt = payload.get("attempt") or {}
    answers = payload.get("answers") or []
    if attempt:
        client.table("quiz_attempts").insert({"user_id": user_id, **attempt}).execute()
    if answers:
        client.table("quiz_answers").insert([{"user_id": user_id, **a} for a in answers]).execute()


def sync_cyber_badges(user_id: str, access_token: str, badges: list[dict[str, Any]]) -> None:
    """Sync earned badges to Supabase `user_badges` via user JWT (RLS)."""
    if not is_supabase_configured() or not user_id or not access_token or not badges:
        return
    client = build_supabase_client(access_token=access_token)
    rows = [{"user_id": user_id, **b} for b in badges]
    client.table("user_badges").upsert(rows, on_conflict="user_id,badge_slug").execute()


def sync_cyber_xp(user_id: str, access_token: str, payload: dict[str, Any]) -> None:
    """Sync XP and daily streak to Supabase `user_xp` via user JWT (RLS)."""
    if not is_supabase_configured() or not user_id or not access_token:
        return
    client = build_supabase_client(access_token=access_token)
    client.table("user_xp").upsert({"user_id": user_id, **payload}, on_conflict="user_id").execute()
