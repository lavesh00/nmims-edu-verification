"""Reusable server-side security controls.

Centralised so every upload / download / email-address path uses the same
validated logic instead of each route re-implementing (and mis-implementing) it.
"""
import os
import re
import unicodedata
from typing import Iterable, Optional

from fastapi import HTTPException, UploadFile

from app.config import MAX_FILE_SIZE

# ── File uploads ────────────────────────────────────────────

# Applicant/admin documents. Deliberately excludes .html/.htm/.svg/.xml (stored
# XSS if ever served inline) and every executable/script extension.
ALLOWED_DOC_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".doc", ".docx"}
# Identity proofs — images and PDF only.
ALLOWED_ID_PROOF_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

# Server-determined content types. The client-supplied Content-Type of a
# multipart part is attacker-controlled and must never be echoed back on
# download, so the stored MIME is derived from the validated extension instead.
_EXT_TO_MIME = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

# Read uploads in chunks so an oversized body is rejected mid-stream instead of
# being buffered into memory in full and only then measured.
_CHUNK = 64 * 1024


def validated_extension(filename: Optional[str], allowed: Iterable[str]) -> str:
    """Return the lower-cased extension of ``filename`` if it is allowed.

    ``os.path.splitext`` never returns a path separator in the extension, so the
    result is always a safe suffix for a server-generated file name.
    """
    ext = os.path.splitext(filename or "file")[1].lower()
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext or 'unknown'}' is not allowed. Accepted: {', '.join(sorted(allowed))}",
        )
    return ext


def safe_mime_for(ext: str) -> str:
    """Server-determined MIME type for a validated extension."""
    return _EXT_TO_MIME.get(ext.lower(), "application/octet-stream")


def read_upload_limited(file: UploadFile, max_bytes: int = MAX_FILE_SIZE) -> bytes:
    """Read an upload, aborting as soon as it exceeds ``max_bytes``.

    Prevents an unauthenticated caller from forcing the process to buffer an
    arbitrarily large body before any size check happens.
    """
    chunks = []
    total = 0
    while True:
        chunk = file.file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {max_bytes // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def read_upload_limited_async(file: UploadFile, max_bytes: int = MAX_FILE_SIZE) -> bytes:
    """Async counterpart of :func:`read_upload_limited` for async handlers."""
    chunks = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {max_bytes // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


_UNSAFE_FILENAME_CHARS = re.compile(r'[^A-Za-z0-9._ -]')


def sanitize_download_filename(name: Optional[str], fallback: str = "download") -> str:
    """Make a client-supplied name safe to place in a Content-Disposition header.

    Strips control characters, quotes, and path separators so the value cannot
    break out of the quoted-string or inject additional header content.
    """
    raw = (name or "").strip()
    # Drop any directory component a client may have supplied.
    raw = raw.replace("\\", "/").split("/")[-1]
    raw = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    cleaned = _UNSAFE_FILENAME_CHARS.sub("_", raw).strip(". ")
    return cleaned[:200] or fallback


def resolve_upload_path(upload_dir: str, relative_path: str) -> str:
    """Resolve a stored relative file path, refusing to escape ``upload_dir``.

    Stored paths are always server-generated, so this is defence in depth: it
    guarantees a corrupted or tampered DB row can never be turned into an
    arbitrary-file read.
    """
    base = os.path.realpath(upload_dir)
    target = os.path.realpath(os.path.join(base, relative_path or ""))
    if target != base and not target.startswith(base + os.sep):
        raise HTTPException(status_code=404, detail="File not found")
    return target


# ── Email addresses ─────────────────────────────────────────

# Conservative address syntax. The point is not RFC-completeness but to
# guarantee the value contains no CR/LF (mail-header injection) and no
# whitespace before it is used as an SMTP recipient or as an auth factor
# in the public tracking flow.
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,63}$")
MAX_EMAIL_LENGTH = 254


def validate_email_address(value: Optional[str], field: str = "email") -> str:
    """Validate and normalise a free-form email address from a form field."""
    candidate = (value or "").strip()
    if len(candidate) > MAX_EMAIL_LENGTH or not _EMAIL_RE.match(candidate):
        raise HTTPException(status_code=400, detail=f"Invalid {field} address.")
    return candidate


_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def strip_control_chars(value: Optional[str]) -> Optional[str]:
    """Remove control characters (CR/LF included) from a free-text field."""
    if value is None:
        return None
    return _CONTROL_CHARS.sub("", value)


# ── Identifiers ─────────────────────────────────────────────

def valid_uuid_or_404(value: Optional[str], label: str = "resource") -> str:
    """Return ``value`` if it is a well-formed UUID, else raise 404.

    Path parameters are typed ``str`` and passed straight into ``WHERE id = %s``
    against a UUID column, so a malformed value reaches PostgreSQL and raises
    InvalidTextRepresentation — an unhandled 500 on fully attacker-controlled
    input. A non-existent identifier is a 404, malformed or not.
    """
    import uuid as _uuid_mod
    try:
        _uuid_mod.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=404, detail=f"{label.capitalize()} not found")
    return str(value)


# ── Passwords ───────────────────────────────────────────────

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def validate_password(password: str) -> str:
    """Enforce the minimum password policy for newly-set passwords.

    The upper bound matters: bcrypt only considers the first 72 bytes, and
    accepting megabyte-long passwords is a cheap CPU-exhaustion vector.
    """
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.",
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Password must be at most {MAX_PASSWORD_LENGTH} characters long.",
        )
    return password
