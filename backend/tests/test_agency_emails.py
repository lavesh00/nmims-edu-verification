"""Emails sent to third-party agencies on registration, approval and rejection."""
import os
import sys

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import get_db
from app.rate_limit import limiter
from app.services import email_service


_AGENCY = {
    "id": "11111111-1111-1111-1111-111111111111",
    "legal_name": "Acme <Checks>",
    "contact_first_name": "Asha",
    "contact_last_name": "Rao",
    "contact_email": "asha@acme.example",
    "registration_status": "Pending",
}


class _FakeConn:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass


@pytest.fixture
def sent(monkeypatch):
    """Capture every outgoing email instead of sending it."""
    outbox = []
    monkeypatch.setattr(email_service, "_send_email",
                        lambda to, subject, html: outbox.append((to, subject, html)))
    return outbox


class TestTemplates:
    def test_registration_email_says_pending(self, sent):
        email_service.send_agency_registration_email("a@x.example", "Asha Rao", "Acme")
        to, subject, html = sent[0]
        assert to == "a@x.example"
        assert "Registration Received" in subject
        assert "PENDING APPROVAL" in html

    def test_approval_email_links_to_agency_login(self, sent):
        email_service.send_agency_approval_email("a@x.example", "Asha Rao", "Acme")
        _, subject, html = sent[0]
        assert "Approved" in subject
        assert f"{email_service.FRONTEND_URL}/third-party/login" in html

    def test_rejection_email_carries_the_remarks(self, sent):
        email_service.send_agency_rejection_email("a@x.example", "Asha Rao", "Acme", "ID proof unreadable")
        _, subject, html = sent[0]
        assert "Rejected" in subject
        assert "ID proof unreadable" in html

    def test_agency_supplied_text_is_escaped(self, sent):
        email_service.send_agency_rejection_email(
            "a@x.example", "<b>Asha</b>", "<script>x</script>", "<img src=x>")
        html = sent[0][2]
        for raw in ("<b>Asha</b>", "<script>x</script>", "<img src=x>"):
            assert raw not in html


class TestAdminDecisions:
    def _patch(self, monkeypatch, agency):
        import app.routes.admin_routes as adr
        calls = {"approval": [], "rejection": []}
        monkeypatch.setattr(adr, "execute_query",
                            lambda conn, query, *a, **k: agency if query.lstrip().startswith("SELECT") else None)
        monkeypatch.setattr(adr, "send_agency_approval_email", lambda *a: calls["approval"].append(a))
        monkeypatch.setattr(adr, "send_agency_rejection_email", lambda *a: calls["rejection"].append(a))
        return adr, calls

    def test_approval_emails_the_agency(self, monkeypatch):
        adr, calls = self._patch(monkeypatch, dict(_AGENCY))
        conn = _FakeConn()
        adr.approve_agency(_AGENCY["id"], admin={"id": "admin-1"}, conn=conn)
        assert conn.commits == 1
        assert calls["approval"] == [("asha@acme.example", "Asha Rao", "Acme <Checks>")]

    def test_reapproving_does_not_email_again(self, monkeypatch):
        adr, calls = self._patch(monkeypatch, dict(_AGENCY, registration_status="Approved"))
        adr.approve_agency(_AGENCY["id"], admin={"id": "admin-1"}, conn=_FakeConn())
        assert calls["approval"] == []

    def test_rejection_emails_the_agency_with_remarks(self, monkeypatch):
        from app.models.schemas import AgencyReject
        adr, calls = self._patch(monkeypatch, dict(_AGENCY))
        adr.reject_agency(_AGENCY["id"], AgencyReject(remarks="GST mismatch"),
                          admin={"id": "admin-1"}, conn=_FakeConn())
        assert calls["rejection"] == [("asha@acme.example", "Asha Rao", "Acme <Checks>", "GST mismatch")]

    @pytest.mark.parametrize("action", ["approve", "reject"])
    def test_unknown_agency_is_404_and_sends_nothing(self, monkeypatch, action):
        from app.models.schemas import AgencyReject
        adr, calls = self._patch(monkeypatch, None)
        conn = _FakeConn()
        with pytest.raises(HTTPException) as exc:
            if action == "approve":
                adr.approve_agency(_AGENCY["id"], admin={"id": "admin-1"}, conn=conn)
            else:
                adr.reject_agency(_AGENCY["id"], AgencyReject(remarks="x"), admin={"id": "admin-1"}, conn=conn)
        assert exc.value.status_code == 404
        assert conn.commits == 0
        assert calls == {"approval": [], "rejection": []}


class TestRegistration:
    def test_registration_sends_acknowledgement_after_commit(self, monkeypatch, tmp_path):
        import app.config as config
        import app.main as main
        import app.routes.auth_routes as ar

        conn = _FakeConn()
        sent = []

        def fake_query(c, query, *a, **k):
            if query.lstrip().startswith("SELECT"):
                return None  # email not yet registered
            if "INSERT INTO agencies" in query:
                return dict(_AGENCY)
            return None

        monkeypatch.setattr(ar, "execute_query", fake_query)
        monkeypatch.setattr(ar, "send_agency_registration_email",
                            lambda *a: sent.append((conn.commits, a)))
        monkeypatch.setattr(config, "UPLOAD_DIR", str(tmp_path))

        def _fake_db():
            yield conn

        main.app.dependency_overrides[get_db] = _fake_db
        limiter.reset()
        try:
            # No `with`: startup checks the real database schema, which this test stubs out.
            res = TestClient(main.app).post(
                "/api/auth/agency/register",
                data={
                    "legal_name": _AGENCY["legal_name"],
                    "contact_first_name": "Asha",
                    "contact_last_name": "Rao",
                    "contact_email": _AGENCY["contact_email"],
                    "contact_mobile": "9876543210",
                    "password": "Str0ng!Passw0rd#",
                },
                files={"id_proof": ("id.pdf", b"%PDF-1.4 test", "application/pdf")},
            )
        finally:
            main.app.dependency_overrides.clear()
            limiter.reset()

        assert res.status_code == 200, res.text
        # Sent once, and only after the account was committed.
        assert sent == [(1, ("asha@acme.example", "Asha Rao", "Acme <Checks>"))]
