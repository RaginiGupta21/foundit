"""Shared FastAPI dependencies: rate limiting, token headers, admin auth."""
import hmac
import time
from collections import defaultdict, deque
from typing import Optional

from fastapi import Header, Request

from app import config
from app.errors import DomainError

_hits: dict = defaultdict(deque)


def client_ip(request: Request) -> str:
    if config.TRUST_PROXY:
        fwd = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(name: str, max_calls: int, window_s: int):
    """Sliding-window limiter (in-memory; fine for a single-process pilot)."""
    def dep(request: Request):
        if not config.RATE_LIMIT_ENABLED:
            return
        key, now = (name, client_ip(request)), time.time()
        q = _hits[key]
        while q and q[0] < now - window_s:
            q.popleft()
        if len(q) >= max_calls:
            raise DomainError("Too many requests - please slow down and try again later.", 429)
        q.append(now)
    return dep


def reset_rate_limits():
    _hits.clear()


def manage_token(x_manage_token: Optional[str] = Header(default=None)) -> Optional[str]:
    return x_manage_token


def claim_token(x_claim_token: Optional[str] = Header(default=None)) -> Optional[str]:
    return x_claim_token


def require_admin(request: Request, x_admin_password: Optional[str] = Header(default=None)):
    rate_limit("admin-auth", 10, 300)(request)
    if not x_admin_password or not hmac.compare_digest(x_admin_password.encode(), config.ADMIN_PASSWORD.encode()):
        raise DomainError("Admin password required.", 401)
