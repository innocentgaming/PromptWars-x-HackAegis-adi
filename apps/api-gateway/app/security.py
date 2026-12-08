"""Gateway security: password hashing, token revocation, 6-role RBAC, safety guard, headers, rate limit."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from schemas import UserRole
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from database.connection import get_db
from database.models import RevokedTokenModel

from .config import get_settings
from .errors import build_error_payload

bearer_scheme = HTTPBearer(auto_error=False)

PROHIBITED_CLINICAL_TERMS = (
    "diagnose",
    "diagnosis",
    "prescribe",
    "prescription",
    "prognosis",
    "dosage recommendation",
)


@dataclass(frozen=True)
class ActorContext:
    user_id: str
    role: UserRole
    actor_name: str
    organization_id: str
    jti: str


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and random salt."""
    actual_salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt, 120_000)
    return f"{base64.b64encode(actual_salt).decode('ascii')}${base64.b64encode(digest).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored salted hash."""
    try:
        salt_b64, digest_b64 = stored_hash.split("$", 1)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(expected, actual)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_token(
    *,
    user_id: str,
    role: UserRole,
    actor_name: str,
    organization_id: str = "ORG-ALL",
    ttl_seconds: int = 3600,
) -> str:
    settings = get_settings()
    payload = {
        "jti": uuid.uuid4().hex,
        "uid": user_id,
        "role": role.value,
        "actor": actor_name,
        "org": organization_id,
        "exp": int(time.time()) + ttl_seconds,
    }
    encoded = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.effective_auth_secret.encode("utf-8"),
        encoded.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return f"{encoded}.{_b64encode(sig)}"


def verify_token(token: str) -> dict[str, object]:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token format.")
    encoded, sig_str = parts
    expected = hmac.new(
        settings.effective_auth_secret.encode("utf-8"),
        encoded.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    try:
        actual = _b64decode(sig_str)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed signature.") from exc
    if not hmac.compare_digest(expected, actual):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature.")
    try:
        payload = json.loads(_b64decode(encoded).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Corrupted token.") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired.")
    return payload


def get_current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
    db: Annotated[Session, Depends(get_db)] = None,  # type: ignore[assignment]
) -> ActorContext:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    payload = verify_token(credentials.credentials)
    jti = str(payload.get("jti", ""))
    if db is not None and jti and db.get(RevokedTokenModel, jti) is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been logged out.")
    return ActorContext(
        user_id=str(payload.get("uid", "USR-DEMO")),
        role=UserRole(str(payload["role"])),
        actor_name=str(payload.get("actor", "Operator")),
        organization_id=str(payload.get("org", "ORG-ALL")),
        jti=jti,
    )


def require_roles(*allowed_roles: UserRole) -> Callable[..., ActorContext]:
    def _checker(actor: Annotated[ActorContext, Depends(get_current_actor)]) -> ActorContext:
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{actor.role.value}' is not authorized.",
            )
        return actor

    return _checker


class GatewayHardeningMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, security headers, rate limiting, and clinical scope guard."""

    def __init__(self, app, max_per_minute: int = 120) -> None:
        super().__init__(app)
        self.max_per_minute = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        req_id = f"req_{uuid.uuid4().hex[:8]}"
        request.state.request_id = req_id

        if not request.url.path.startswith("/health"):
            client_ip = request.client.host if request.client else "unknown"
            now = time.time()
            window = self._hits[client_ip]
            while window and window[0] < now - 60.0:
                window.popleft()
            if len(window) >= self.max_per_minute:
                return Response(
                    content=json.dumps(build_error_payload("RATE_LIMITED", "Rate limit exceeded.", req_id)),
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    media_type="application/json",
                )
            window.append(now)

        if request.method in {"POST", "PUT", "PATCH"}:
            body_bytes = await request.body()
            body_lower = body_bytes.decode("utf-8", errors="ignore").lower()
            for term in PROHIBITED_CLINICAL_TERMS:
                if term in body_lower:
                    return Response(
                        content=json.dumps(
                            build_error_payload(
                                "SAFETY_SCOPE_VIOLATION",
                                f"Prohibited clinical/diagnostic term '{term}'. MediGrid AI coordinates operations only.",
                                req_id,
                            )
                        ),
                        status_code=status.HTTP_400_BAD_REQUEST,
                        media_type="application/json",
                    )

        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-MediGrid-Scope"] = "Operational-Coordination-Only"
        return response
