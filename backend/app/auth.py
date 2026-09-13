"""JWT authentication utilities."""
import uuid as _uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from jwt import PyJWTError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRATION_HOURS
from app.database import get_db, execute_query

security = HTTPBearer(auto_error=False)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(hours=JWT_EXPIRATION_HOURS))
    # "iat" lets us reject tokens minted before a password change; "jti" gives
    # logout something concrete to revoke.
    to_encode.update({"exp": expire, "iat": now, "jti": _uuid.uuid4().hex})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def revoke_token(conn, payload: dict) -> None:
    """Add a token's jti to the revocation list until it would expire anyway.

    Without this, logout only deletes the client's cookie: a token already
    captured elsewhere keeps working for the rest of its lifetime, which makes
    "log out" meaningless on a shared machine or after a token leak.
    """
    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti or not exp:
        return  # pre-dates jti; nothing addressable to revoke
    try:
        expires_at = datetime.fromtimestamp(float(exp), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return
    execute_query(
        conn,
        """INSERT INTO revoked_tokens (jti, expires_at) VALUES (%s, %s)
           ON CONFLICT (jti) DO NOTHING""",
        (jti, expires_at),
    )
    # Opportunistic cleanup so the table cannot grow without bound.
    execute_query(conn, "DELETE FROM revoked_tokens WHERE expires_at < NOW()")


def assert_token_not_revoked(conn, payload: dict) -> None:
    """Reject a token whose jti was revoked by logout."""
    jti = payload.get("jti")
    if not jti:
        return
    row = execute_query(
        conn,
        "SELECT 1 AS hit FROM revoked_tokens WHERE jti = %s AND expires_at > NOW()",
        (jti,),
        fetch_one=True,
    )
    if row:
        raise HTTPException(status_code=401, detail="Session ended. Please log in again.")


def assert_token_fresh(payload: dict, account: dict) -> None:
    """Reject a token that was issued before the account's last password change.

    Without this, a password reset (self-service or after a compromise) leaves
    every previously-issued JWT valid until it expires on its own, so resetting
    the password does not actually evict an attacker who already has a session.
    """
    changed_at = account.get("password_changed_at")
    if not changed_at:
        return
    issued_at = payload.get("iat")
    if issued_at is None:
        # Pre-dates the iat claim; it must therefore pre-date the reset too.
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    try:
        issued_dt = datetime.fromtimestamp(float(issued_at), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        raise HTTPException(status_code=401, detail="Invalid token")
    if changed_at.tzinfo is None:
        changed_at = changed_at.replace(tzinfo=timezone.utc)
    # "iat" is whole seconds while password_changed_at has microsecond
    # precision, so compare at second granularity. Truncating the change time
    # down (rather than allowing a second of slack either way) keeps a token
    # minted in the same second as the reset valid, while any token from an
    # earlier second is rejected.
    changed_at = changed_at.replace(microsecond=0)
    if issued_dt < changed_at:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")


def decode_token(token: str) -> dict:
    """Decode and verify a session token.

    The algorithm is pinned to the single configured one, so a token that
    declares a different ``alg`` (or ``none``) is rejected outright rather than
    being verified under whatever it asked for.
    """
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")


def get_optional_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[str]:
    """Extract JWT from Authorization: Bearer header or auth_token cookie. Returns None if neither."""
    if credentials:
        return credentials.credentials
    return request.cookies.get("auth_token")


def _require_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> str:
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return token


def _token_from(request: Request, credentials: Optional[HTTPAuthorizationCredentials]) -> str:
    """Bearer header first, then the httpOnly cookie."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return token


def _assert_session_valid(conn, payload: dict, account: dict) -> None:
    """Both session-level checks, applied together at every entry point.

    Revocation covers logout; freshness covers password changes. Splitting them
    across call sites is how one of them ends up missing on a route.
    """
    assert_token_not_revoked(conn, payload)
    assert_token_fresh(payload, account)


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current student user from JWT token or auth_token cookie."""
    payload = decode_token(_token_from(request, credentials))
    user_type = payload.get("type")
    user_id = payload.get("sub")
    if user_type != "student" or not user_id:
        raise HTTPException(status_code=401, detail="Invalid token type")
    user = execute_query(
        conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (user_id,), fetch_one=True
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    _assert_session_valid(conn, payload, user)
    return dict(user)


def get_current_admin(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current admin user from JWT token or auth_token cookie."""
    payload = decode_token(_token_from(request, credentials))
    user_type = payload.get("type")
    user_id = payload.get("sub")
    if user_type != "admin" or not user_id:
        raise HTTPException(status_code=401, detail="Admin access required")
    admin = execute_query(
        conn, "SELECT * FROM admin_users WHERE id = %s AND is_active = TRUE", (user_id,), fetch_one=True
    )
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    _assert_session_valid(conn, payload, admin)
    return dict(admin)


def get_current_agency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current agency from JWT token or auth_token cookie."""
    payload = decode_token(_token_from(request, credentials))
    user_type = payload.get("type")
    agency_id = payload.get("sub")
    if user_type != "agency" or not agency_id:
        raise HTTPException(status_code=401, detail="Agency access required")
    agency = execute_query(
        conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (agency_id,), fetch_one=True
    )
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found or not approved")
    _assert_session_valid(conn, payload, agency)
    return dict(agency)


def _resolve_principal(conn, payload: dict, allow_admin: bool):
    """Shared body for the multi-role dependencies below."""
    user_type = payload.get("type")
    uid = payload.get("sub")

    if user_type == "student":
        user = execute_query(
            conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True
        )
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        _assert_session_valid(conn, payload, user)
        return {"type": "student", "id": str(user["id"]), "data": dict(user)}

    if user_type == "agency":
        agency = execute_query(
            conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True
        )
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        _assert_session_valid(conn, payload, agency)
        return {"type": "agency", "id": str(agency["id"]), "data": dict(agency)}

    if allow_admin and user_type == "admin":
        admin = execute_query(
            conn, "SELECT * FROM admin_users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True
        )
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")
        _assert_session_valid(conn, payload, admin)
        return {"type": "admin", "id": str(admin["id"]), "data": dict(admin)}

    raise HTTPException(status_code=401, detail="Invalid token type")


def get_current_user_or_agency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns either a student user or an agency from JWT or cookie. Used for shared endpoints."""
    payload = decode_token(_token_from(request, credentials))
    return _resolve_principal(conn, payload, allow_admin=False)


def get_current_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns the authenticated principal (student, agency, or admin) and lets the
    caller perform the appropriate ownership check. Use when an endpoint should be
    callable by a request's owner OR an admin."""
    payload = decode_token(_token_from(request, credentials))
    return _resolve_principal(conn, payload, allow_admin=True)
