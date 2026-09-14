"""Compare the connected database with schema.sql, the one place tables are defined."""
import os
import re

SCHEMA_SQL = os.path.join(os.path.dirname(__file__), "schema.sql")
_NOT_A_COLUMN = re.compile(r"(UNIQUE|PRIMARY|CONSTRAINT|FOREIGN|CHECK|EXCLUDE)\b", re.I)
_TABLE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s*\((.*?)\n\s*\);", re.S | re.I)


def expected_columns(path=SCHEMA_SQL):
    """Every (table, column) that schema.sql defines."""
    with open(path, encoding="utf-8") as f:
        sql = re.sub(r"--[^\n]*", "", f.read())
    columns = set()
    for table, body in _TABLE.findall(sql):
        for line in body.split("\n"):
            line = line.strip()
            if not line or _NOT_A_COLUMN.match(line):
                continue
            columns.add((table.lower(), line.split()[0].strip('",').lower()))
    return columns


def missing_columns(cur):
    """Columns schema.sql defines that the connected database lacks, as "table.column"."""
    cur.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema()"
    )
    present = {(t.lower(), c.lower()) for t, c in cur.fetchall()}
    return sorted("%s.%s" % tc for tc in expected_columns() - present)
