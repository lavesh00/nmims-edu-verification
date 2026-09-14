"""What a brand-new server depends on before the first request.

Parsing whatever DATABASE_URL the host provides, refusing the public example
JWT secret, reading schema.sql whatever its line endings, and a seed that can
be run twice without harm.
"""
import os
import re
import secrets
import subprocess
import sys

import pytest

BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BACKEND)

from app.config import _parse_database_url
from app.db import schema_check


class TestDatabaseUrl(object):

    def test_plain_url(self):
        assert _parse_database_url("postgresql://app:secret@db.internal:6543/nmims") == {
            "user": "app", "password": "secret", "host": "db.internal",
            "port": "6543", "dbname": "nmims", "sslmode": None}

    def test_postgres_scheme_and_default_port(self):
        parts = _parse_database_url("postgres://app:secret@localhost/nmims")
        assert parts["port"] == "5432" and parts["dbname"] == "nmims"

    def test_percent_encoded_password(self):
        parts = _parse_database_url("postgresql://app:p%40ss%3Aw%2Fo%23rd@localhost:5432/nmims")
        assert parts["password"] == "p@ss:w/o#rd" and parts["host"] == "localhost"

    def test_unencoded_at_and_colon_in_password(self):
        parts = _parse_database_url("postgresql://app:p@ss:word@localhost:5432/nmims")
        assert parts["password"] == "p@ss:word" and parts["host"] == "localhost"

    def test_sslmode_is_an_option_not_part_of_the_database_name(self):
        parts = _parse_database_url("postgresql://app:secret@db.example.com:5432/nmims?sslmode=require")
        assert parts["dbname"] == "nmims" and parts["sslmode"] == "require"

    @pytest.mark.parametrize("url", ["", "mysql://a:b@host/db", "postgresql://a:b@/db", "postgresql://a:b@host/"])
    def test_malformed_url_fails_loudly(self, url):
        with pytest.raises(RuntimeError):
            _parse_database_url(url)


class TestExampleJwtSecretIsRefused(object):

    def _import_config(self, **overrides):
        env = dict(os.environ, FRONTEND_URL="http://localhost:8080", **overrides)
        return subprocess.run([sys.executable, "-c", "import app.config"], cwd=BACKEND,
                              env=env, capture_output=True, text=True)

    def test_production_refuses_the_secret_from_env_example(self):
        with open(os.path.join(BACKEND, ".env.example"), encoding="utf-8") as f:
            example = re.search(r"^JWT_SECRET=(.*)$", f.read(), re.M).group(1).strip()
        result = self._import_config(ENVIRONMENT="production", JWT_SECRET=example)
        assert result.returncode != 0
        assert "placeholder" in result.stderr

    def test_production_accepts_a_generated_secret(self):
        result = self._import_config(ENVIRONMENT="production", JWT_SECRET=secrets.token_urlsafe(48))
        assert result.returncode == 0, result.stderr


class TestSchemaSqlLineEndings(object):

    def test_same_columns_with_lf_and_crlf(self, tmp_path):
        with open(schema_check.SCHEMA_SQL, encoding="utf-8", newline="") as f:
            text = f.read().replace("\r\n", "\n")
        lf, crlf = tmp_path / "lf.sql", tmp_path / "crlf.sql"
        lf.write_bytes(text.encode("utf-8"))
        crlf.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        columns = schema_check.expected_columns(str(lf))
        assert columns == schema_check.expected_columns(str(crlf)) == schema_check.expected_columns()
        assert ("agencies", "fee_exempt") in columns


class _FakeCursor(object):
    def __init__(self, present):
        self.present = present

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, query, params=None):
        pass

    def fetchone(self):
        return (True,)  # the schools table exists

    def fetchall(self):
        return self.present


class _FakeConn(object):
    def __init__(self, present):
        self.present = present

    def cursor(self):
        return _FakeCursor(self.present)

    def rollback(self):
        pass

    def commit(self):
        pass

    def close(self):
        pass


class TestSeedCanRunAgain(object):

    def _patch(self, monkeypatch, present):
        import app.db.seed as seed
        calls = []
        monkeypatch.setattr(seed, "get_conn", lambda: _FakeConn(present))
        monkeypatch.setattr(seed, "run_schema", lambda conn: calls.append("run_schema"))
        for name in ("seed_master_data", "seed_admin", "seed_fee_rules"):
            monkeypatch.setattr(seed, name, lambda conn, name=name: calls.append(name))
        return seed, calls

    def test_existing_tables_are_not_recreated(self, monkeypatch):
        seed, calls = self._patch(monkeypatch, sorted(schema_check.expected_columns()))
        seed.main()
        assert calls == ["seed_master_data", "seed_admin", "seed_fee_rules"]

    def test_existing_tables_missing_columns_stop_with_guidance(self, monkeypatch, capsys):
        seed, calls = self._patch(monkeypatch, [])
        with pytest.raises(SystemExit):
            seed.main()
        assert calls == []
        assert "upgrade_existing_db" in capsys.readouterr().out
