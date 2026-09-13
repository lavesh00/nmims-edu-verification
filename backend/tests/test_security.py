"""Security regression tests.

Each test pins down one fixed vulnerability so it cannot silently come back.
None of these require a live database - the DB dependency is overridden.
"""
import inspect
import io as _io
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import auth as auth_mod
from app.config import _parse_origins
from app.database import get_db
from app.rate_limit import limiter
from app.security import (
    ALLOWED_DOC_EXTENSIONS,
    read_upload_limited,
    resolve_upload_path,
    safe_mime_for,
    sanitize_download_filename,
    validate_email_address,
    validate_password,
    validated_extension,
)


# -- Fixtures ------------------------------------------------

@pytest.fixture
def client():
    """TestClient with the DB dependency stubbed out."""
    import app.main as main

    def _fake_db():
        yield object()

    main.app.dependency_overrides[get_db] = _fake_db
    limiter.reset()
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()
    limiter.reset()


# -- Rate limiting -------------------------------------------

class TestRateLimiting:
    """Pins the throttles on credential and public endpoints.

    Auth endpoints were already throttled; several unauthenticated endpoints
    (/track, /resubmit, /public, agency registration, the payment-status
    lookups) had no per-route limit at all and relied only on the global
    60/minute. These tests keep all of them covered."""

    def test_all_route_limits_live_on_the_app_limiter(self):
        import app.main as main

        assert main.app.state.limiter is limiter
        names = {k.split(".")[-1] for k in limiter._route_limits}
        # The auth endpoints an attacker would brute-force must be covered.
        for required in ("login", "admin_login", "agency_login", "signup",
                         "forgot_password", "reset_password"):
            assert required in names, "%s has no per-route rate limit" % required

    def test_public_endpoints_are_rate_limited(self):
        names = {k.split(".")[-1] for k in limiter._route_limits}
        # Unauthenticated endpoints that previously had no per-route limit.
        for required in ("agency_register", "create_public_verification_request",
                         "track_verification_request", "resubmit_rejected_request",
                         "submit_reviewer_comment", "initiate_payment_public",
                         "verify_payment_status", "resolve_gq_payment"):
            assert required in names, "%s has no per-route rate limit" % required

    def test_admin_login_is_throttled_at_five_per_minute(self, client, monkeypatch):
        import app.routes.auth_routes as ar

        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: None)

        body = {"username": "admin", "password": "wrong-password"}
        statuses = [client.post("/api/auth/admin/login", json=body).status_code
                    for _ in range(7)]

        assert statuses[:5] == [401] * 5, statuses
        assert 429 in statuses[5:], "brute-force not throttled: %s" % statuses


# -- Security headers ----------------------------------------

class TestSecurityHeaders:
    def test_hardening_headers_present(self, client):
        h = client.get("/api/health").headers
        assert h["X-Content-Type-Options"] == "nosniff"
        assert h["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in h["Content-Security-Policy"]
        assert h["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert h["Cross-Origin-Opener-Policy"] == "same-origin"
        assert h["Cache-Control"] == "no-store"

    def test_hsts_set_outside_development(self, client):
        from app.config import IS_DEV
        h = client.get("/api/health").headers
        assert ("Strict-Transport-Security" in h) is (not IS_DEV)

    def test_interactive_docs_are_closed_in_production(self, client):
        from app.config import IS_DEV
        if not IS_DEV:
            assert client.get("/docs").status_code == 404
            assert client.get("/openapi.json").status_code == 404


# -- CORS ----------------------------------------------------

class TestCorsOriginParsing:
    def test_wildcard_is_rejected(self):
        # "*" with allow_credentials=True makes Starlette reflect any Origin.
        assert _parse_origins("*") == []
        assert _parse_origins("https://good.example,*") == ["https://good.example"]

    def test_non_url_placeholder_is_dropped(self):
        assert _parse_origins("Change with frontend url") == []

    def test_valid_origins_kept_and_normalised(self):
        assert _parse_origins("https://a.example/, http://b.example") == [
            "https://a.example", "http://b.example",
        ]


# -- Uploads -------------------------------------------------

class _FakeUpload:
    def __init__(self, data, filename="x.pdf"):
        self.filename = filename
        self.file = _io.BytesIO(data)
        self.content_type = "text/html"  # attacker-chosen; must never be trusted


class TestUploadValidation:
    @pytest.mark.parametrize("name", [
        "shell.php", "payload.html", "icon.svg", "run.exe", "doc.pdf.html", "noext",
    ])
    def test_dangerous_extensions_rejected(self, name):
        with pytest.raises(HTTPException) as exc:
            validated_extension(name, ALLOWED_DOC_EXTENSIONS)
        assert exc.value.status_code == 400

    @pytest.mark.parametrize("name", ["a.pdf", "B.PDF", "scan.JPeG", "cert.docx"])
    def test_allowed_extensions_accepted(self, name):
        assert validated_extension(name, ALLOWED_DOC_EXTENSIONS) in ALLOWED_DOC_EXTENSIONS

    def test_oversized_upload_aborted_midstream(self):
        # 5 MB body against a 1 MB cap: must raise rather than buffer it all.
        up = _FakeUpload(b"A" * (5 * 1024 * 1024))
        with pytest.raises(HTTPException) as exc:
            read_upload_limited(up, max_bytes=1024 * 1024)
        assert exc.value.status_code == 413

    def test_upload_within_limit_is_returned_intact(self):
        payload = b"B" * 4096
        assert read_upload_limited(_FakeUpload(payload), max_bytes=1024 * 1024) == payload

    def test_mime_is_derived_from_extension_not_the_client(self):
        assert safe_mime_for(".pdf") == "application/pdf"
        assert safe_mime_for(".png") == "image/png"
        # Anything unmapped degrades to a non-renderable type.
        assert safe_mime_for(".html") == "application/octet-stream"


class TestFilenameSanitisation:
    @pytest.mark.parametrize("raw,forbidden", [
        ('evil".pdf', '"'),
        ("a\r\nX-Injected: 1.pdf", "\n"),
        ("../../../etc/passwd", "/"),
        ("..\\..\\windows\\win.ini", "\\"),
    ])
    def test_header_breaking_characters_removed(self, raw, forbidden):
        assert forbidden not in sanitize_download_filename(raw)

    def test_empty_name_falls_back(self):
        assert sanitize_download_filename("", "fallback.pdf") == "fallback.pdf"
        assert sanitize_download_filename("...") == "download"


class TestPathTraversal:
    @pytest.mark.parametrize("rel", [
        "../../../../etc/passwd",
        "..\\..\\..\\windows\\win.ini",
        "marksheets/../../../../secret.env",
    ])
    def test_escape_attempts_blocked(self, tmp_path, rel):
        with pytest.raises(HTTPException) as exc:
            resolve_upload_path(str(tmp_path), rel)
        assert exc.value.status_code == 404

    def test_legitimate_stored_path_resolves(self, tmp_path):
        target = tmp_path / "marksheets"
        target.mkdir()
        (target / "abc.pdf").write_bytes(b"x")
        assert resolve_upload_path(str(tmp_path), "marksheets/abc.pdf").endswith("abc.pdf")


# -- Input validation ----------------------------------------

class TestEmailValidation:
    @pytest.mark.parametrize("bad", [
        "a@b.com\nBcc: attacker@evil.test",   # mail header injection
        "a@b.com\r\nSubject: spam",
        "not-an-email",
        "@nodomain.com",
        "a@b",
        "",
        "x" * 250 + "@example.com",
    ])
    def test_malformed_and_injecting_addresses_rejected(self, bad):
        with pytest.raises(HTTPException) as exc:
            validate_email_address(bad)
        assert exc.value.status_code == 400

    @pytest.mark.parametrize("good", [
        "student@nmims.edu", " user.name+tag@sub.example.co.in ",
    ])
    def test_valid_addresses_accepted(self, good):
        assert validate_email_address(good) == good.strip()


class TestPasswordPolicy:
    @pytest.mark.parametrize("bad", ["", "short", "1234567"])
    def test_weak_passwords_rejected(self, bad):
        with pytest.raises(HTTPException):
            validate_password(bad)

    def test_absurdly_long_password_rejected(self):
        # bcrypt only reads 72 bytes; unbounded input is a CPU sink.
        with pytest.raises(HTTPException):
            validate_password("a" * 5000)

    def test_reasonable_password_accepted(self):
        assert validate_password("correct-horse-9") == "correct-horse-9"


# -- Session invalidation ------------------------------------

class TestTokenFreshness:
    def test_token_issued_before_password_change_is_rejected(self):
        now = datetime.now(timezone.utc)
        payload = {"iat": (now - timedelta(hours=2)).timestamp()}
        account = {"password_changed_at": now - timedelta(minutes=5)}
        with pytest.raises(HTTPException) as exc:
            auth_mod.assert_token_fresh(payload, account)
        assert exc.value.status_code == 401

    def test_token_issued_after_password_change_is_accepted(self):
        now = datetime.now(timezone.utc)
        payload = {"iat": now.timestamp()}
        account = {"password_changed_at": now - timedelta(minutes=5)}
        auth_mod.assert_token_fresh(payload, account)  # must not raise

    def test_token_one_second_older_than_the_reset_is_rejected(self):
        # Guards the second-granularity comparison: a token from the previous
        # second must not survive the reset.
        now = datetime.now(timezone.utc).replace(microsecond=0)
        payload = {"iat": (now - timedelta(seconds=1)).timestamp()}
        with pytest.raises(HTTPException):
            auth_mod.assert_token_fresh(payload, {"password_changed_at": now})

    def test_token_minted_in_the_same_second_as_the_reset_survives(self):
        # The new token handed back by the reset flow itself must keep working.
        now = datetime.now(timezone.utc).replace(microsecond=500000)
        payload = {"iat": now.replace(microsecond=0).timestamp()}
        auth_mod.assert_token_fresh(payload, {"password_changed_at": now})

    def test_legacy_token_without_iat_rejected_after_a_reset(self):
        account = {"password_changed_at": datetime.now(timezone.utc)}
        with pytest.raises(HTTPException):
            auth_mod.assert_token_fresh({}, account)

    def test_account_that_never_reset_is_unaffected(self):
        auth_mod.assert_token_fresh({}, {"password_changed_at": None})

    def test_issued_tokens_carry_iat(self):
        token = auth_mod.create_access_token({"sub": "u1", "type": "student"})
        assert "iat" in auth_mod.decode_token(token)


# -- Authorization -------------------------------------------

class TestPaymentOwnership:
    """POST /api/payments/initiate had no ownership check: any authenticated
    principal could act on any verification_id."""

    @staticmethod
    def _rows(**over):
        row = {"user_id": "owner-1", "agency_id": None, "receiver_email": "owner@x.test"}
        row.update(over)
        return row

    def _call(self, monkeypatch, req_row, current_user):
        import app.routes.payment_routes as pr
        monkeypatch.setattr(pr, "execute_query", lambda *a, **k: req_row)
        pr._assert_payment_ownership(None, "vid-1", current_user)

    def test_initiate_enforces_ownership(self):
        import app.routes.payment_routes as pr
        src = inspect.getsource(pr.initiate_payment)
        assert "_assert_payment_ownership" in src, "initiate_payment lost its ownership check"

    def test_other_agency_denied(self, monkeypatch):
        user = {"type": "agency", "id": "agency-B", "data": {}}
        with pytest.raises(HTTPException) as exc:
            self._call(monkeypatch, self._rows(agency_id="agency-A"), user)
        assert exc.value.status_code == 403

    def test_owning_agency_allowed(self, monkeypatch):
        user = {"type": "agency", "id": "agency-A", "data": {}}
        self._call(monkeypatch, self._rows(agency_id="agency-A"), user)

    def test_other_student_denied(self, monkeypatch):
        user = {"type": "student", "id": "student-B", "data": {"email": "mallory@x.test"}}
        with pytest.raises(HTTPException) as exc:
            self._call(monkeypatch, self._rows(), user)
        assert exc.value.status_code == 403

    def test_owning_student_allowed_by_row(self, monkeypatch):
        user = {"type": "student", "id": "owner-1", "data": {"email": "other@x.test"}}
        self._call(monkeypatch, self._rows(), user)

    def test_matching_receiver_email_is_no_longer_enough(self, monkeypatch):
        # Superseded by finding A-04: signup verifies no address, so an account
        # whose email happens to equal receiver_email proves nothing.
        user = {"type": "student", "id": "someone-else", "data": {"email": "owner@x.test"}}
        with pytest.raises(HTTPException) as exc:
            self._call(monkeypatch, self._rows(user_id=None), user)
        assert exc.value.status_code == 403


class TestSuperAdminGating:
    """Destructive admin endpoints were gated only by the React UI."""

    def test_plain_admin_rejected(self):
        from app.routes.admin_routes import _require_super_admin
        with pytest.raises(HTTPException) as exc:
            _require_super_admin({"role": "admin"})
        assert exc.value.status_code == 403

    def test_super_admin_allowed(self):
        from app.routes.admin_routes import _require_super_admin
        _require_super_admin({"role": "super_admin"})

    @pytest.mark.parametrize("fn_name", ["delete_agency", "delete_user", "delete_admin",
                                         "create_admin", "list_admins"])
    def test_destructive_routes_call_the_gate(self, fn_name):
        import app.routes.admin_routes as ar
        assert "_require_super_admin" in inspect.getsource(getattr(ar, fn_name)), fn_name


# -- Unauthenticated endpoints -------------------------------

class TestUnauthenticatedAccess:
    @pytest.mark.parametrize("method,path", [
        ("get", "/api/admin/verification-requests"),
        ("get", "/api/admin/agencies"),
        ("get", "/api/admin/users"),
        ("get", "/api/admin/admins"),
        ("get", "/api/admin/reports"),
        ("get", "/api/admin/reports/export"),
        ("get", "/api/admin/analytics/dashboard"),
        ("get", "/api/verification-requests/mine"),
        ("get", "/api/verification-requests/drafts"),
    ])
    def test_protected_endpoints_reject_anonymous_callers(self, client, method, path):
        assert getattr(client, method)(path).status_code in (401, 403)


# -- Credential generation -----------------------------------

class TestTrackingNumberEntropy:
    def test_tracking_numbers_use_a_csprng(self):
        from app.routes import verification_routes as vr

        src = inspect.getsource(vr._generate_tracking_number)
        assert "secrets.choice" in src
        assert "random.choices" not in src

    def test_tracking_numbers_are_well_formed_and_unique(self):
        from app.routes.verification_routes import _generate_tracking_number
        values = {_generate_tracking_number() for _ in range(500)}
        assert len(values) == 500
        assert all(v.startswith("VER-") and len(v) == 12 for v in values)

# -- Transaction atomicity -----------------------------------

class TestFailedRequestsLeaveNoTrace:
    """get_db committed from a finally block, so a handler that wrote rows and
    then raised still had those writes committed. Agency registration created
    the account even when the mandatory ID-proof upload was rejected."""

    class _FakeConn:
        def __init__(self):
            self.commits = 0
            self.rollbacks = 0

        def commit(self):
            self.commits += 1

        def rollback(self):
            self.rollbacks += 1

    def _run(self, raise_exc):
        import app.database as db

        conn = self._FakeConn()
        pool = type("P", (), {"getconn": lambda self: conn, "putconn": lambda self, c: None})()
        original = db.get_pool
        db.get_pool = lambda: pool
        try:
            gen = db.get_db()
            next(gen)
            if raise_exc:
                with pytest.raises(HTTPException):
                    gen.throw(HTTPException(status_code=400, detail="validation failed"))
            else:
                next(gen, None)
        finally:
            db.get_pool = original
        return conn

    def test_failed_request_is_rolled_back_not_committed(self):
        conn = self._run(raise_exc=True)
        assert conn.commits == 0, "partial writes from a failed request were committed"
        assert conn.rollbacks >= 1

    def test_successful_request_is_committed(self):
        conn = self._run(raise_exc=False)
        assert conn.commits == 1

    def test_agency_registration_validates_before_writing(self):
        import app.routes.auth_routes as ar

        src = inspect.getsource(ar.agency_register)
        validate_at = src.index("validated_extension(")
        insert_at = src.index("INSERT INTO agencies")
        assert validate_at < insert_at, (
            "the ID-proof upload must be validated before the account row is inserted"
        )

# -- Reviewer forward tokens ---------------------------------

class TestReviewerForwardTokens:
    """Reviewer access is proof-of-possession only. An expired token used to
    fall through to a legacy email-only branch, so expiry failed OPEN; that
    branch has since been removed entirely."""

    def _check(self, monkeypatch, rows, supplied):
        from app.routes import verification_routes as vr
        monkeypatch.setattr(vr, "execute_query", lambda *a, **k: rows)
        return vr._reviewer_token_ok(None, "vid-1", "reviewer@example.com", supplied)

    def test_valid_unexpired_token_accepted(self, monkeypatch):
        rows = [{"token": "good-token", "is_valid": True}]
        assert self._check(monkeypatch, rows, "good-token") is True

    def test_expired_token_rejected(self, monkeypatch):
        rows = [{"token": "old-token", "is_valid": False}]
        assert self._check(monkeypatch, rows, "old-token") is False

    def test_expired_token_does_not_fall_back_to_email_only(self, monkeypatch):
        # The reviewer's address is in forwarded_to, but every token has
        # expired: access must be denied, not silently granted.
        rows = [{"token": "old-token", "is_valid": False}]
        assert self._check(monkeypatch, rows, None) is False

    def test_wrong_token_rejected(self, monkeypatch):
        rows = [{"token": "good-token", "is_valid": True}]
        assert self._check(monkeypatch, rows, "guessed-token") is False

    def test_missing_token_rejected_when_one_was_issued(self, monkeypatch):
        rows = [{"token": "good-token", "is_valid": True}]
        assert self._check(monkeypatch, rows, None) is False

    def test_reforwarding_keeps_the_older_link_working(self, monkeypatch):
        rows = [{"token": "newer", "is_valid": True}, {"token": "older", "is_valid": True}]
        assert self._check(monkeypatch, rows, "older") is True
        assert self._check(monkeypatch, rows, "newer") is True

    def test_no_token_row_means_no_access(self, monkeypatch):
        # The email-only fallback is gone: being listed in forwarded_to is not
        # proof of anything, since that list is readable by anyone who can
        # already see the request. An admin restores access by re-forwarding.
        assert self._check(monkeypatch, [], None) is False
        assert self._check(monkeypatch, [], "any-token") is False

# -- In-portal document viewing ------------------------------

class TestStoredFilesAreNeverServedInline:
    """The portal previews documents by fetching the bytes and rendering them
    itself. The server must therefore keep sending every stored upload as an
    attachment with a server-derived type — flipping this to `inline` to "make
    preview work" would let a legacy mis-typed upload render as a top-level
    document."""

    def test_attachment_download_forces_attachment_disposition(self, client, monkeypatch, tmp_path):
        from app.routes import verification_routes as vr

        stored = tmp_path / "marksheets"
        stored.mkdir()
        (stored / "abc123.pdf").write_bytes(b"%PDF-1.4 test")

        req_uuid = "3f2504e0-4f89-11d3-9a0c-0305e82c3301"
        att_uuid = "9f8b1c22-1111-4444-8888-0305e82c3302"
        att = {
            "id": att_uuid, "verification_id": req_uuid,
            "file_path": "marksheets/abc123.pdf", "stored_name": "abc123.pdf",
            # Deliberately hostile stored values, as a pre-fix row would have.
            "original_name": 'evil".html', "mime_type": "text/html",
        }
        monkeypatch.setattr(vr, "UPLOAD_DIR", str(tmp_path))
        monkeypatch.setattr(vr, "execute_query", lambda *a, **k: att)
        monkeypatch.setattr(vr, "_authorize_request_access", lambda *a, **k: att)

        res = client.get("/api/verification-requests/%s/attachments/%s" % (req_uuid, att_uuid))

        assert res.status_code == 200
        # Type comes from the stored extension, never the stored mime_type column.
        assert res.headers["content-type"] == "application/pdf"
        assert res.headers["content-disposition"].startswith("attachment")
        assert '"' not in res.headers["content-disposition"].split("filename=")[1][1:-1]
        assert res.headers["x-content-type-options"] == "nosniff"

    def test_agency_id_proof_forces_attachment_disposition(self):
        import app.routes.admin_routes as ar
        src = inspect.getsource(ar.get_agency_id_proof)
        assert "attachment; filename=" in src
        assert "inline" not in src
        # Type is derived, so a legacy .svg/.html id proof degrades to octet-stream.
        assert "safe_mime_for(ext)" in src


# ============================================================
# Findings from the adversarial (running-application) pass
# ============================================================

class _ConnReturning(object):
    """Minimal stand-in for a DB connection used by the revocation check."""

    def __init__(self, row):
        self._row = row


@pytest.fixture(autouse=True)
def _stub_execute_query_for_revocation(monkeypatch):
    """assert_token_not_revoked goes through execute_query; feed it a row."""
    real = auth_mod.execute_query

    def fake(conn, query, params=None, fetch_one=False, fetch_all=False):
        if isinstance(conn, _ConnReturning):
            return conn._row
        return real(conn, query, params, fetch_one, fetch_all)

    monkeypatch.setattr(auth_mod, "execute_query", fake)


class TestFeeExemptionIsGranted(object):
    """A-01. The zero-fee "Government" request type used to be inferred from
    agencies.agency_type - free text the applicant types on the PUBLIC
    registration form. Registering as a "Government Body" therefore bought a
    permanent 100% fee waiver. Entitlement now comes from an admin-set flag."""

    def _resolve(self, **agency_fields):
        from app.routes.verification_routes import _resolve_request_type
        return _resolve_request_type({"type": "agency", "data": agency_fields}, "Regular")

    def test_self_declared_government_body_gets_no_waiver(self):
        assert self._resolve(agency_type="Government Body", fee_exempt=False) == "Regular"
        assert self._resolve(agency_type="government body", fee_exempt=False) == "Regular"

    def test_admin_granted_flag_is_what_grants_the_waiver(self):
        assert self._resolve(agency_type="Background Verification", fee_exempt=True) == "Government"

    def test_client_can_never_self_declare_the_government_type(self):
        from app.routes.verification_routes import _resolve_request_type
        for principal in ({"type": "agency", "data": {"fee_exempt": False}},
                          {"type": "student", "data": {}}):
            with pytest.raises(HTTPException) as exc:
                _resolve_request_type(principal, "Government")
            assert exc.value.status_code == 400

    def test_fee_path_no_longer_reads_agency_type(self):
        from app.routes import verification_routes as vr
        code = inspect.getsource(vr._resolve_request_type).split('"""')[-1]
        assert "agency_type" not in code
        assert "fee_exempt" in code

    def test_granting_the_exemption_is_super_admin_only(self):
        import app.routes.admin_routes as ar
        src = inspect.getsource(ar.set_agency_fee_exemption)
        assert "_require_super_admin" in src
        assert "reason is required" in src

    def test_agency_type_is_restricted_to_an_allowlist(self):
        from app.routes.auth_routes import ALLOWED_AGENCY_TYPES
        assert "Government Body" in ALLOWED_AGENCY_TYPES
        assert "<script>alert(1)</script>" not in ALLOWED_AGENCY_TYPES

    def test_allowlist_matches_the_options_the_ui_offers(self):
        """A backend allowlist that drifts from the UI silently breaks signup."""
        import re
        from app.routes.auth_routes import ALLOWED_AGENCY_TYPES

        tsx_path = os.path.join(
            os.path.dirname(__file__), "..", "..", "frontend", "src", "pages",
            "ThirdPartyRegisterPage.tsx",
        )
        if not os.path.exists(tsx_path):
            pytest.skip("frontend sources not present")
        with open(tsx_path, encoding="utf-8") as fh:
            block = fh.read().split("const agencyTypes = [")[1].split("];")[0]
        assert set(re.findall(r'"([^"]+)"', block)) == ALLOWED_AGENCY_TYPES


class TestLogoutRevokesTheToken(object):
    """A-02. Logout only deleted the cookie, so a token captured elsewhere kept
    working for the rest of its 24-hour life."""

    def test_issued_tokens_carry_a_jti_to_revoke(self):
        payload = auth_mod.decode_token(auth_mod.create_access_token({"sub": "u1", "type": "student"}))
        assert payload.get("jti")

    def test_revoked_jti_is_rejected(self):
        with pytest.raises(HTTPException) as exc:
            auth_mod.assert_token_not_revoked(_ConnReturning({"hit": 1}), {"jti": "abc123"})
        assert exc.value.status_code == 401

    def test_unrevoked_jti_passes(self):
        auth_mod.assert_token_not_revoked(_ConnReturning(None), {"jti": "abc123"})

    def test_token_without_a_jti_is_not_blocked(self):
        # Pre-dates jti; freshness and expiry still apply to it.
        auth_mod.assert_token_not_revoked(_ConnReturning({"hit": 1}), {})

    def test_logout_actually_calls_the_revocation(self):
        import app.routes.auth_routes as ar
        assert "revoke_token" in inspect.getsource(ar.logout)

    def test_every_principal_path_checks_revocation(self):
        # A dependency that skips this is a route where logout does nothing.
        for fn in (auth_mod.get_current_user, auth_mod.get_current_admin,
                   auth_mod.get_current_agency, auth_mod._resolve_principal):
            assert "_assert_session_valid" in inspect.getsource(fn), fn.__name__
        assert "assert_token_not_revoked" in inspect.getsource(auth_mod._assert_session_valid)


class TestResubmissionCannotSwapTheCandidate(object):
    """A-03. A paid, rejected request could be re-pointed at a different person
    for free: one fee covered an unlimited series of candidates, while the
    invoice on file still named the first."""

    def test_sap_number_is_immutable_on_resubmission(self):
        from app.routes import verification_routes as vr
        src = inspect.getsource(vr.resubmit_rejected_request)
        assert "cannot be changed on a resubmission" in src

    def test_resubmissions_are_capped(self):
        from app.routes import verification_routes as vr
        assert vr._MAX_RESUBMISSIONS >= 1
        assert "_MAX_RESUBMISSIONS" in inspect.getsource(vr.resubmit_rejected_request)


class TestUnverifiedEmailIsNotAnOwnershipFactor(object):
    """A-04. Payment ownership accepted "your account email equals the request's
    receiver_email". Signup verifies no address, so registering as a victim
    exposed their payment record."""

    @staticmethod
    def _call(monkeypatch, row, user):
        import app.routes.payment_routes as pr
        monkeypatch.setattr(pr, "execute_query", lambda *a, **k: row)
        pr._assert_payment_ownership(None, "vid", user)

    def test_matching_email_alone_grants_nothing(self, monkeypatch):
        row = {"user_id": None, "agency_id": None, "receiver_email": "victim@example.com"}
        user = {"type": "student", "id": "attacker-id", "data": {"email": "victim@example.com"}}
        with pytest.raises(HTTPException) as exc:
            self._call(monkeypatch, row, user)
        assert exc.value.status_code == 403

    def test_owning_row_still_grants_access(self, monkeypatch):
        row = {"user_id": "owner-id", "agency_id": None, "receiver_email": "other@example.com"}
        user = {"type": "student", "id": "owner-id", "data": {"email": "owner@example.com"}}
        self._call(monkeypatch, row, user)

    def test_ownership_check_no_longer_reads_the_email(self):
        import app.routes.payment_routes as pr
        code = inspect.getsource(pr._assert_payment_ownership).split('"""')[-1]
        student_branch = code.split('elif current_user["type"] == "student":')[-1]
        active = [l for l in student_branch.splitlines() if not l.strip().startswith("#")]
        assert "receiver_email" not in "\n".join(active)


class TestMalformedIdentifiers(object):
    """A-05. A non-UUID path parameter reached PostgreSQL and raised
    InvalidTextRepresentation - an unhandled 500 on attacker-controlled input."""

    @pytest.mark.parametrize("bad", ["not-a-uuid", "' OR 1=1--", "", "123", "../../etc/passwd"])
    def test_non_uuid_is_a_404_not_a_crash(self, bad):
        from app.security import valid_uuid_or_404
        with pytest.raises(HTTPException) as exc:
            valid_uuid_or_404(bad)
        assert exc.value.status_code == 404

    def test_real_uuid_passes_through(self):
        from app.security import valid_uuid_or_404
        u = "3f2504e0-4f89-11d3-9a0c-0305e82c3301"
        assert valid_uuid_or_404(u) == u

    def test_database_cast_errors_are_mapped_to_404(self):
        import app.main as main
        import psycopg2
        assert psycopg2.errors.InvalidTextRepresentation in main.app.exception_handlers


class TestUniquenessRaces(object):
    """A-06. Two concurrent signups for one address both passed the pre-check;
    the loser surfaced the constraint violation as a 500."""

    def test_unique_violation_is_mapped_to_409(self):
        import app.main as main
        import psycopg2
        assert psycopg2.errors.UniqueViolation in main.app.exception_handlers


class TestRootEndpointDiscretion(object):
    """A-07. The root endpoint advertised /docs (and a build version) even when
    the docs were switched off."""

    def test_docs_path_only_advertised_when_docs_are_served(self, client):
        from app.config import ENABLE_API_DOCS
        body = client.get("/").json()
        assert ("docs" in body) is bool(ENABLE_API_DOCS)

    def test_no_version_disclosure(self, client):
        assert "version" not in client.get("/").json()


# ============================================================
# Network / response data-exposure findings
# ============================================================

class TestSessionTokenNotInResponseBody(object):
    """N-01. All four auth endpoints echoed the JWT in the JSON body even though
    the SPA authenticates from the httpOnly cookie. A JS-readable copy defeats
    part of the point of httpOnly."""

    def test_no_auth_route_returns_a_token_in_the_body(self):
        import app.routes.auth_routes as ar
        for fn in (ar.login, ar.signup, ar.admin_login, ar.agency_login):
            src = inspect.getsource(fn)
            assert '"access_token"' not in src, fn.__name__
            assert '"token_type"' not in src, fn.__name__
            # the cookie is still set
            assert "_set_auth_cookie" in src, fn.__name__


class TestExternalViewHidesInternalWorkflow(object):
    """N-02. The public tracking response carried the internal reviewer email
    addresses, the admin's forwarding remark and the reviewer's comment. The
    applicant's UI hid them; the API sent them anyway."""

    INTERNAL = ("forwardedTo", "forwardReason",
                "reviewerComment", "reviewerCommentBy")

    def _req_row(self):
        return {
            "id": "3f2504e0-4f89-11d3-9a0c-0305e82c3301",
            "tracking_number": "VER-ABCD1234", "requester_type": "student",
            "first_name": "A", "last_name": "B", "student_number": "SAP1",
            "request_type": "Regular", "base_amount": 100, "gst_amount": 18,
            "amount_payable": 118, "application_status": "In Review", "status": "IN_PROCESS",
            "forwarded_to": ["reviewer@internal.example"],
            "forwarded_to_admin_id": None,
            "forward_reason": "please double-check the 2019 record",
            "reviewer_comment": "looks off", "reviewer_comment_by": "reviewer@internal.example",
        }

    def _build(self, monkeypatch, **kw):
        from app.routes import verification_routes as vr
        monkeypatch.setattr(vr, "execute_query", lambda *a, **k: None)  # no attachments/payment
        return vr._build_request_out(object(), self._req_row(), **kw)

    def test_external_view_omits_every_internal_field(self, monkeypatch):
        out = self._build(monkeypatch)  # default include_internal=False
        for field in self.INTERNAL:
            assert field not in out, "%s leaked to the external view" % field
        # ...and none of the internal values appear anywhere in the payload
        import json
        blob = json.dumps(out)
        assert "reviewer@internal.example" not in blob
        assert "please double-check" not in blob

    def test_internal_view_includes_them_for_admins_and_reviewers(self, monkeypatch):
        out = self._build(monkeypatch, include_internal=True)
        for field in self.INTERNAL:
            assert field in out, "%s missing from the internal view" % field

    def test_applicant_track_branch_uses_the_external_view(self):
        # The applicant branch of /track must not opt into the internal view.
        from app.routes import verification_routes as vr
        src = inspect.getsource(vr.track_verification_request)
        applicant_branch = src.split("Reviewer path")[0]
        assert "include_internal=True" not in applicant_branch

    def test_admin_wrapper_uses_the_internal_view(self):
        import app.routes.admin_routes as ar
        assert "include_internal=True" in inspect.getsource(ar._build_request_out)


# ============================================================
# Response minimisation: the browser receives only what screens read
# ============================================================

_ADMIN_ID = "11111111-1111-4111-8111-111111111111"
_OTHER_ADMIN_ID = "22222222-2222-4222-8222-222222222222"
_AGENCY_ID = "33333333-3333-4333-8333-333333333333"
_STUDENT_ID = "44444444-4444-4444-8444-444444444444"

_PERSONAL_MARKERS = ("admin@nmims.edu", "System Administrator", "9876543210",
                     "ABCDE1234F", "27ABCDE1234F1Z5", "Victim", "Person")


def _admin_row(**over):
    row = {"id": _ADMIN_ID, "username": "admin", "password_hash": "x",
           "full_name": "System Administrator", "email": "admin@nmims.edu",
           "role": "super_admin", "is_active": True, "password_changed_at": None,
           "created_at": None}
    row.update(over)
    return row


def _agency_row(**over):
    row = {"id": _AGENCY_ID, "legal_name": "Acme Verifiers", "agency_type": "Government Body",
           "year_of_establishment": 2001, "registration_license_number": "LIC-1",
           "country_of_registration": "India", "registered_address": "1 Road",
           "operational_address": "1 Road", "website_url": "https://acme.com",
           "gst_number": "27ABCDE1234F1Z5", "pan_number": "ABCDE1234F",
           "contact_first_name": "Victim", "contact_last_name": "Person",
           "contact_designation": "Head", "contact_email": "ops@acme.com",
           "contact_mobile": "9876543210", "contact_alternate_phone": None,
           "registration_status": "Approved", "is_active": True, "fee_exempt": False,
           "password_hash": "x", "password_changed_at": None, "created_at": None,
           "rejection_remarks": None, "fee_exempt_reason": None,
           "fee_exempt_granted_at": None, "total_requests": 0, "approved_requests": 0}
    row.update(over)
    return row


def _student_row(**over):
    row = {"id": _STUDENT_ID, "email": "victim@example.com", "password_hash": "x",
           "first_name": "Victim", "last_name": "Person", "phone": "9876543210",
           "user_type": "student", "is_active": True, "password_changed_at": None}
    row.update(over)
    return row


def _bearer(sub, kind):
    return {"Authorization": "Bearer " + auth_mod.create_access_token({"sub": sub, "type": kind})}


def _personal_data_in(body_text):
    return [m for m in _PERSONAL_MARKERS if m in body_text]


def _session_claims(res):
    """Decode the JWT the login set. httpOnly keeps it from page scripts, but the
    claims are only base64, readable by anyone looking at the Set-Cookie header."""
    import re
    token = re.search(r"auth_token=([^;]+)", res.headers.get("set-cookie", "")).group(1)
    return auth_mod.decode_token(token)


_ALLOWED_CLAIMS = {"sub", "type", "exp", "iat", "jti"}


class TestSessionResponsesCarryNoPersonalData(object):
    """M-01. Login and /auth/me returned the account's id, email, username,
    full name and phone. The SPA reads only the session type, the admin role,
    and the agency's display name and fee-exemption flag, so nothing else is
    sent. /auth/me runs on every page load."""

    def test_admin_login_returns_only_type_and_role(self, client, monkeypatch):
        import app.routes.auth_routes as ar
        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: _admin_row())
        monkeypatch.setattr(ar.bcrypt, "verify", lambda p, h: True)
        res = client.post("/api/auth/admin/login", json={"username": "admin", "password": "x"})
        assert res.status_code == 200
        assert res.json() == {"user": {"userType": "admin", "role": "super_admin"}}
        assert not _personal_data_in(res.text)
        assert "auth_token=" in res.headers.get("set-cookie", "")

    def test_student_login_returns_only_type(self, client, monkeypatch):
        import app.routes.auth_routes as ar
        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: _student_row())
        monkeypatch.setattr(ar.bcrypt, "verify", lambda p, h: True)
        res = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "x"})
        assert res.status_code == 200
        assert res.json() == {"user": {"userType": "student"}}
        assert not _personal_data_in(res.text)

    def test_agency_login_returns_only_display_name_and_exemption(self, client, monkeypatch):
        import app.routes.auth_routes as ar
        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: _agency_row())
        monkeypatch.setattr(ar.bcrypt, "verify", lambda p, h: True)
        res = client.post("/api/auth/agency/login", json={"email": "ops@acme.com", "password": "x"})
        assert res.status_code == 200
        assert res.json() == {"user": {"userType": "agency", "companyName": "Acme Verifiers",
                                       "feeExempt": False}}
        assert not _personal_data_in(res.text)

    @pytest.mark.parametrize("kind,expected", [
        ("admin", {"userType": "admin", "role": "super_admin"}),
        ("student", {"userType": "student"}),
        ("agency", {"userType": "agency", "companyName": "Acme Verifiers", "feeExempt": False}),
    ])
    def test_me_restores_the_session_without_personal_data(self, client, monkeypatch, kind, expected):
        import app.routes.auth_routes as ar
        rows = {"admin": _admin_row(), "student": _student_row(), "agency": _agency_row()}
        ids = {"admin": _ADMIN_ID, "student": _STUDENT_ID, "agency": _AGENCY_ID}
        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: rows[kind])
        monkeypatch.setattr(auth_mod, "execute_query", lambda *a, **k: None)  # not revoked
        res = client.get("/api/auth/me", headers=_bearer(ids[kind], kind))
        assert res.status_code == 200
        assert res.json() == expected
        assert not _personal_data_in(res.text)


class TestSessionTokenClaimsCarryNoPersonalData(object):
    """M-07. The session JWT carried the student's or agency's email and the
    admin's username. The server reads only sub and type; the rest was
    decodable from the Set-Cookie header in DevTools."""

    @pytest.mark.parametrize("path,body,row", [
        ("/api/auth/login", {"email": "victim@example.com", "password": "x"}, _student_row),
        ("/api/auth/admin/login", {"username": "admin", "password": "x"}, _admin_row),
        ("/api/auth/agency/login", {"email": "ops@acme.com", "password": "x"}, _agency_row),
    ])
    def test_login_token_holds_only_routing_claims(self, client, monkeypatch, path, body, row):
        import app.routes.auth_routes as ar
        monkeypatch.setattr(ar, "execute_query", lambda *a, **k: row())
        monkeypatch.setattr(ar.bcrypt, "verify", lambda p, h: True)
        res = client.post(path, json=body)
        assert res.status_code == 200
        claims = _session_claims(res)
        assert set(claims) <= _ALLOWED_CLAIMS, set(claims) - _ALLOWED_CLAIMS
        assert "victim@example.com" not in str(claims) and "ops@acme.com" not in str(claims)

    def test_no_token_is_minted_with_identity_claims(self):
        import app.routes.auth_routes as ar
        src = inspect.getsource(ar)
        calls = src.split("create_access_token({")[1:]
        assert len(calls) == 4  # signup, login, admin login, agency login
        for call in calls:
            claims = call.split("})")[0]
            assert '"email"' not in claims and '"username"' not in claims, claims


class TestAgencyProfileIsOnDemand(object):
    """M-02. An agency's PAN, GST, addresses and phone numbers now come from a
    dedicated endpoint the Profile tab calls, instead of riding on /auth/me."""

    def test_profile_requires_an_agency_session(self, client):
        assert client.get("/api/auth/agency/profile").status_code == 401
        assert client.get("/api/auth/agency/profile",
                          headers=_bearer(_STUDENT_ID, "student")).status_code == 401

    def test_profile_returns_the_registration_record_to_its_owner(self, client, monkeypatch):
        def fake(conn, query, params=None, fetch_one=False, fetch_all=False):
            return None if "revoked_tokens" in query else _agency_row()
        monkeypatch.setattr(auth_mod, "execute_query", fake)
        res = client.get("/api/auth/agency/profile", headers=_bearer(_AGENCY_ID, "agency"))
        assert res.status_code == 200
        body = res.json()
        assert body["panNumber"] == "ABCDE1234F"
        assert body["gstNumber"] == "27ABCDE1234F1Z5"
        assert "id" not in body
        assert "password_hash" not in res.text


class TestAdminListMarksSelfServerSide(object):
    """M-03. The UI compared each admin row's id with the caller's own id, so
    every login response had to carry that id. The server now marks the row."""

    def test_exactly_the_callers_row_is_marked(self, client, monkeypatch):
        import app.routes.admin_routes as adr

        def fake_auth(conn, query, params=None, fetch_one=False, fetch_all=False):
            return None if "revoked_tokens" in query else _admin_row()
        monkeypatch.setattr(auth_mod, "execute_query", fake_auth)
        monkeypatch.setattr(adr, "execute_query", lambda *a, **k: [
            _admin_row(), _admin_row(id=_OTHER_ADMIN_ID, username="other", email="other@nmims.edu")])
        res = client.get("/api/admin/admins", headers=_bearer(_ADMIN_ID, "admin"))
        assert res.status_code == 200
        marked = [a["id"] for a in res.json()["admins"] if a["isSelf"]]
        assert marked == [_ADMIN_ID]


class TestAgencyListOmitsIdentityDocuments(object):
    """M-04. The agency list carried PAN, GST, phone and website for every
    agency, though no list column shows them. The detail view still does."""

    def test_list_rows_have_no_pan_gst_phone_or_website(self, client, monkeypatch):
        import app.routes.admin_routes as adr

        def fake_auth(conn, query, params=None, fetch_one=False, fetch_all=False):
            return None if "revoked_tokens" in query else _admin_row()
        monkeypatch.setattr(auth_mod, "execute_query", fake_auth)
        monkeypatch.setattr(adr, "execute_query", lambda *a, **k: [_agency_row()])
        res = client.get("/api/admin/agencies", headers=_bearer(_ADMIN_ID, "admin"))
        assert res.status_code == 200
        row = res.json()["agencies"][0]
        for field in ("panNumber", "gstNumber", "contactMobile", "websiteUrl", "yearOfEstablishment"):
            assert field not in row, field
        for value in ("ABCDE1234F", "27ABCDE1234F1Z5", "9876543210"):
            assert value not in res.text, value


class TestPaymentIdentifiersAreInternal(object):
    """M-05. Every request payload carried the gateway transaction, order and
    bank-reference identifiers. Only the admin review page reads them."""

    PAYMENT = {"id": "55555555-5555-4555-8555-555555555555", "amount": 7080,
               "payment_status": "completed", "payment_method": "GrayQuest",
               "transaction_id": "TXN-SECRET", "bank_details": "HDFC",
               "gq_application_code": "APP-1", "gq_order_code": "ORD-1",
               "gq_reference_id": "REF-1", "gq_bank_reference_id": "BANK-1",
               "gq_payment_method": "upi", "gq_payment_code": "PAY-1",
               "invoice_number": "INV-1", "paid_at": None}
    GATEWAY = ("id", "transactionId", "bankDetails", "gqApplicationCode", "gqOrderCode",
               "gqReferenceId", "gqBankReferenceId", "gqPaymentCode", "invoiceNumber")

    def _build(self, monkeypatch, **kw):
        from app.routes import verification_routes as vr
        payment = self.PAYMENT

        def fake(conn, query, params=None, fetch_one=False, fetch_all=False):
            if "FROM payments" in query:
                return payment
            return [] if fetch_all else None
        monkeypatch.setattr(vr, "execute_query", fake)
        row = TestExternalViewHidesInternalWorkflow()._req_row()
        return vr._build_request_out(object(), row, **kw)

    def test_external_view_keeps_only_amount_and_status(self, monkeypatch):
        out = self._build(monkeypatch)
        assert out["payment"] == {"amount": 7080.0, "paymentStatus": "completed"}
        assert "TXN-SECRET" not in str(out) and "BANK-1" not in str(out)

    def test_internal_view_keeps_the_gateway_identifiers(self, monkeypatch):
        out = self._build(monkeypatch, include_internal=True)
        for field in self.GATEWAY:
            assert field in out["payment"], field

    def test_internal_admin_id_is_never_sent(self, monkeypatch):
        for kw in ({}, {"include_internal": True}):
            assert "forwardedToAdminId" not in self._build(monkeypatch, **kw)


class TestPublicPaymentStatusIsMinimal(object):
    """M-06. The unauthenticated payment-status lookup, keyed by values that sit
    in a redirect URL, also returned internal payment and request ids."""

    def test_confirmation_page_fields_only(self, client, monkeypatch):
        import app.routes.payment_routes as pr
        monkeypatch.setattr(pr, "execute_query", lambda *a, **k: {
            "id": "55555555-5555-4555-8555-555555555555",
            "verification_id": "66666666-6666-4666-8666-666666666666",
            "amount": 7080, "payment_status": "completed", "tracking_number": "VER-ABCD1234",
            "gq_payment_method": "upi", "invoice_number": "INV-1", "paid_at": None,
            "student_number": "SAP1", "first_name": "Victim", "last_name": "Person",
            "receiver_email": "victim@example.com", "vr_status": "PAYMENT_APPROVED"})
        res = client.get("/api/payments/verify-status", params={"ref": "REF-1", "vid": "x"})
        assert res.status_code == 200
        assert set(res.json()) == {"amount", "paymentStatus", "trackingNumber",
                                   "gqPaymentMethod", "invoiceNumber"}
        assert not _personal_data_in(res.text)
        assert "victim@example.com" not in res.text


class TestOwnerPaymentEndpointsAreReceiptLevel(object):
    """M-08. The owner-scoped /payments/{id} and /payments/history/{id} returned
    the gateway transaction, reference and bank identifiers. They now return
    what a receipt shows."""

    VID = "66666666-6666-4666-8666-666666666666"
    GATEWAY_FIELDS = ("id", "transactionId", "bankDetails", "referenceId")
    GATEWAY_VALUES = ("55555555-5555-4555-8555-555555555555", "TXN-SECRET", "REF-1",
                      "BANK-1", "HDFC", "APP-1", "ORD-1", "PAY-1")

    @pytest.mark.parametrize("path,many", [("/api/payments/history/%s", True),
                                           ("/api/payments/%s", False)])
    def test_no_gateway_identifiers(self, client, monkeypatch, path, many):
        import app.routes.payment_routes as pr
        row = dict(TestPaymentIdentifiersAreInternal.PAYMENT, verification_id=self.VID, created_at=None)

        def fake_auth(conn, query, params=None, fetch_one=False, fetch_all=False):
            return None if "revoked_tokens" in query else _student_row()
        monkeypatch.setattr(auth_mod, "execute_query", fake_auth)
        monkeypatch.setattr(pr, "_assert_payment_ownership", lambda *a, **k: None)
        monkeypatch.setattr(pr, "execute_query", lambda *a, **k: [row] if many else row)

        res = client.get(path % self.VID, headers=_bearer(_STUDENT_ID, "student"))
        assert res.status_code == 200
        items = res.json()["payments"] if many else [res.json()]
        for item in items:
            for field in self.GATEWAY_FIELDS:
                assert field not in item, field
            assert item["amount"] == 7080.0 and item["paymentStatus"] == "completed"
        for value in self.GATEWAY_VALUES:
            assert value not in res.text, value

    def test_ownership_is_still_enforced(self):
        import app.routes.payment_routes as pr
        for fn in (pr.get_payment, pr.get_payment_history):
            assert "_assert_payment_ownership" in inspect.getsource(fn), fn.__name__


class TestAgencyRegistrationEchoesNothing(object):
    """M-09. The unauthenticated registration response returned the new
    account's id and contact email. The page shows only the message."""

    def test_register_response_has_no_id_or_contact_details(self):
        import app.routes.auth_routes as ar
        src = inspect.getsource(ar.agency_register)
        tail = src[src.rindex("return {"):]
        for leaked in ('"id"', '"contactEmail"', '"legalName"', "contact_mobile", "pan_number"):
            assert leaked not in tail, leaked
        assert '"registrationStatus"' in tail
