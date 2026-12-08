"""Authentication, password hashing, RBAC, rate limiting, and security headers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings
from .models import UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a per-user random salt."""
    actual_salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt, 120_000)
    return f"{base64.b64encode(actual_salt).decode('ascii')}${base64.b64encode(digest).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        salt_b64, digest_b64 = stored_hash.split("$", 1)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(expected, actual)


# Synthetic demo accounts (hashes generated at startup, never hardcoded plaintext secrets in tokens)
DEMO_USERS: dict[str, tuple[UserRole, str, str]] = {
    "sysadmin": (UserRole.SYSTEM_ADMIN, "System Administrator", hash_password("medigrid-demo")),
    "hospadmin": (UserRole.HOSPITAL_ADMIN, "Hospital Administrator", hash_password("medigrid-demo")),
    "doctor": (UserRole.DOCTOR, "Dr. Priya Nair", hash_password("medigrid-demo")),
    "coordinator": (UserRole.EMERGENCY_COORDINATOR, "Emergency Coordinator", hash_password("medigrid-demo")),
    "inventory": (UserRole.INVENTORY_MANAGER, "Inventory Manager", hash_password("medigrid-demo")),
    "analyst": (UserRole.ANALYST, "Operations Analyst", hash_password("medigrid-demo")),
}


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_token(role: UserRole, actor_name: str, ttl_seconds: int = 3600) -> str:
    """Create an HMAC-SHA256 signed stateless session token."""
    payload = {
        "role": role.value,
        "actor": actor_name,
        "exp": int(time.time()) + ttl_seconds,
    }
    encoded = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return f"{encoded}.{_b64encode(sig)}"


def verify_token(token: str) -> dict[str, object]:
    """Verify HMAC signature and expiry of a session token."""
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token format.",
        )
    encoded, sig_str = parts
    expected_sig = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    try:
        actual_sig = _b64decode(sig_str)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token signature.",
        ) from exc

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token signature.",
        )

    try:
        payload = json.loads(_b64decode(encoded).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Corrupted token payload.",
        ) from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token expired.",
        )
    return payload


def get_current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> tuple[UserRole, str]:
    """Extract and validate the authenticated user role and actor name."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = verify_token(credentials.credentials)
    try:
        role = UserRole(str(payload["role"]))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid role claim.",
        ) from exc
    return role, str(payload.get("actor", "Operator"))


def require_roles(*allowed_roles: UserRole) -> Callable[..., tuple[UserRole, str]]:
    """Dependency enforcing Role-Based Access Control on protected endpoints."""

    def _checker(
        actor: Annotated[tuple[UserRole, str], Depends(get_current_actor)],
    ) -> tuple[UserRole, str]:
        role, _ = actor
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role.value}' is not authorized for this action.",
            )
        return actor

    return _checker


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach hardened security headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window per-client rate limiter."""

    def __init__(self, app, max_per_minute: int = 120) -> None:
        super().__init__(app)
        self.max_per_minute = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        if request.url.path == "/health":
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window = self._hits[client_ip]
        while window and window[0] < now - 60.0:
            window.popleft()
        if len(window) >= self.max_per_minute:
            return Response(
                content=json.dumps({"detail": "Rate limit exceeded. Please slow down."}),
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                media_type="application/json",
            )
        window.append(now)
        return await call_next(request)
