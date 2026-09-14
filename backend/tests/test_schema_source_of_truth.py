"""schema.sql is the only place tables and columns are defined.

The application must never change tables at runtime: a fresh server gets
everything from schema.sql via `python -m app.db.seed`.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db.schema_check import expected_columns

APP = os.path.join(os.path.dirname(__file__), "..", "app")
TABLE_CHANGE = re.compile(r"\b(ALTER\s+TABLE|CREATE\s+(UNIQUE\s+)?(TABLE|INDEX)|DROP\s+(TABLE|COLUMN|INDEX))\b")
MANUAL_UPGRADE = os.path.join("db", "upgrade_existing_db.py")


class TestSchemaIsTheSourceOfTruth(object):

    def test_application_code_makes_no_table_changes(self):
        offenders = []
        for root, _dirs, files in os.walk(APP):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(root, name)
                rel = os.path.relpath(path, APP)
                if rel == MANUAL_UPGRADE:
                    continue
                with open(path, encoding="utf-8") as f:
                    for number, line in enumerate(f, 1):
                        if TABLE_CHANGE.search(line):
                            offenders.append("%s:%d: %s" % (rel, number, line.strip()))
        assert offenders == []

    def test_schema_sql_defines_the_columns_the_app_writes(self):
        columns = expected_columns()
        for table_column in [
            ("users", "password_changed_at"), ("agencies", "password_changed_at"),
            ("admin_users", "password_changed_at"), ("agencies", "fee_exempt"),
            ("agencies", "fee_exempt_granted_by"), ("agencies", "fee_exempt_granted_at"),
            ("agencies", "fee_exempt_reason"), ("forward_tokens", "expires_at"),
            ("verification_requests", "forward_reason"), ("revoked_tokens", "jti"),
            ("revoked_tokens", "expires_at"), ("revoked_tokens", "revoked_at"),
            ("password_reset_tokens", "token"), ("password_reset_tokens", "used"),
            ("password_reset_tokens", "expires_at"),
        ]:
            assert table_column in columns, table_column

    def test_constraint_lines_are_not_mistaken_for_columns(self):
        columns = expected_columns()
        assert ("school_campuses", "school_id") in columns
        assert not [c for _t, c in columns
                    if c.startswith(("unique", "primary", "constraint", "foreign", "check"))]

    def test_manual_upgrade_adds_only_what_schema_sql_defines(self):
        import app.db.upgrade_existing_db as upgrade
        columns = expected_columns()
        tables = {t for t, _c in columns}
        for _label, sql in upgrade.STATEMENTS:
            assert "IF NOT EXISTS" in sql, sql
            column = re.match(r"ALTER TABLE (\w+) ADD COLUMN IF NOT EXISTS (\w+)", sql)
            if column:
                assert (column.group(1), column.group(2)) in columns, sql
            table = re.match(r"CREATE TABLE IF NOT EXISTS (\w+)", sql.strip())
            if table:
                assert table.group(1) in tables, sql
