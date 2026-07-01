"""JWT authentication utilities."""
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRATION_HOURS
from app.database import get_db, execute_query

security = HTTPBearer(auto_error=False)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=JWT_EXPIRATION_HOURS))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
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


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current student user from JWT token or auth_token cookie."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    user_id = payload.get("sub")
    if user_type != "student" or not user_id:
        raise HTTPException(status_code=401, detail="Invalid token type")
    user = execute_query(conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (user_id,), fetch_one=True)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return dict(user)


def get_current_admin(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current admin user from JWT token or auth_token cookie."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    user_id = payload.get("sub")
    if user_type != "admin" or not user_id:
        raise HTTPException(status_code=401, detail="Admin access required")
    admin = execute_query(conn, "SELECT * FROM admin_users WHERE id = %s AND is_active = TRUE", (user_id,), fetch_one=True)
    if not admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    return dict(admin)


def get_current_agency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns current agency from JWT token or auth_token cookie."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    agency_id = payload.get("sub")
    if user_type != "agency" or not agency_id:
        raise HTTPException(status_code=401, detail="Agency access required")
    agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (agency_id,), fetch_one=True)
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found or not approved")
    return dict(agency)


def get_current_user_or_agency(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns either a student user or an agency from JWT or cookie. Used for shared endpoints."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    uid = payload.get("sub")

    if user_type == "student":
        user = execute_query(conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"type": "student", "id": str(user["id"]), "data": dict(user)}
    elif user_type == "agency":
        agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        return {"type": "agency", "id": str(agency["id"]), "data": dict(agency)}
    else:
        raise HTTPException(status_code=401, detail="Invalid token type")


def get_current_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    conn=Depends(get_db),
):
    """Returns the authenticated principal (student, agency, or admin) and lets the
    caller perform the appropriate ownership check. Use when an endpoint should be
    callable by a request's owner OR an admin."""
    token = credentials.credentials if credentials else request.cookies.get("auth_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(token)
    user_type = payload.get("type")
    uid = payload.get("sub")

    if user_type == "student":
        user = execute_query(conn, "SELECT * FROM users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"type": "student", "id": str(user["id"]), "data": dict(user)}
    elif user_type == "agency":
        agency = execute_query(conn, "SELECT * FROM agencies WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        return {"type": "agency", "id": str(agency["id"]), "data": dict(agency)}
    elif user_type == "admin":
        admin = execute_query(conn, "SELECT * FROM admin_users WHERE id = %s AND is_active = TRUE", (uid,), fetch_one=True)
        if not admin:
            raise HTTPException(status_code=404, detail="Admin not found")
        return {"type": "admin", "id": str(admin["id"]), "data": dict(admin)}
    else:
        raise HTTPException(status_code=401, detail="Invalid token type")
