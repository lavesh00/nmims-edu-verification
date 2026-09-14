"""Master data: the programme list offered for each school / campus choice."""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import get_db
from app.rate_limit import limiter

UNKNOWN_CAMPUS_ID = 9
MUMBAI = 1
BANGALORE = 2
HYDERABAD = 3  # listed for the school, but no course is recorded there


@pytest.fixture
def client():
    import app.main as main

    def _fake_db():
        yield object()

    main.app.dependency_overrides[get_db] = _fake_db
    limiter.reset()
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()
    limiter.reset()


@pytest.fixture
def db_calls(monkeypatch):
    """Stand-in for execute_query: school 5 runs the same MBA on two campuses."""
    import app.routes.master_routes as mr

    calls = []
    rows = [
        {"id": 11, "name": "Master of Business Administration", "school_id": 5, "campus_id": MUMBAI},
        {"id": 12, "name": "Master of Business Administration", "school_id": 5, "campus_id": BANGALORE},
        {"id": 13, "name": "B.Sc Finance", "school_id": 5, "campus_id": BANGALORE},
    ]

    def fake(conn, query, params=None, fetch_one=False, fetch_all=False):
        calls.append((query, params))
        school = params[0] if params else None
        if "DISTINCT ON (name)" in query:
            seen, out = set(), []
            for r in sorted(rows, key=lambda r: (r["name"], r["id"])):
                if r["school_id"] == school and r["name"] not in seen:
                    seen.add(r["name"])
                    out.append(r)
            return out
        campus = params[1] if params and len(params) > 1 else None
        return [r for r in rows
                if (school is None or r["school_id"] == school) and (campus is None or r["campus_id"] == campus)]

    monkeypatch.setattr(mr, "execute_query", fake)
    return calls


class TestProgrammeListNeverDeadEnds(object):
    """Programme is a required field. A campus with no programme of its own --
    the "Unknown / Campus Not Known" placeholder, or a campus the official list
    names for a school without listing courses there -- returned an empty list,
    so the form could not be submitted."""

    @pytest.mark.parametrize("campus_id", [UNKNOWN_CAMPUS_ID, HYDERABAD])
    def test_campus_without_programmes_offers_the_school_list_once_per_name(self, client, db_calls, campus_id):
        res = client.get("/api/master/programmes", params={"school_id": 5, "campus_id": campus_id})
        assert res.status_code == 200
        names = [p["name"] for p in res.json()["programmes"]]
        assert names == ["B.Sc Finance", "Master of Business Administration"]
        query, params = db_calls[-1]
        assert "DISTINCT ON (name)" in query
        assert "campus_id = %s" not in query
        assert params == (5,)

    def test_campus_with_programmes_still_shows_only_its_own(self, client, db_calls):
        res = client.get("/api/master/programmes", params={"school_id": 5, "campus_id": MUMBAI})
        assert res.status_code == 200
        assert [p["id"] for p in res.json()["programmes"]] == [11]
        assert not any("DISTINCT ON" in q for q, _ in db_calls)

    def test_school_only_listing_is_unchanged(self, client, db_calls):
        res = client.get("/api/master/programmes", params={"school_id": 5})
        assert res.status_code == 200
        assert len(res.json()["programmes"]) == 3
        assert not any("DISTINCT ON" in q for q, _ in db_calls)

    def test_school_with_no_programmes_at_all_stays_empty(self, client, db_calls):
        res = client.get("/api/master/programmes", params={"school_id": 99, "campus_id": MUMBAI})
        assert res.status_code == 200
        assert res.json()["programmes"] == []
