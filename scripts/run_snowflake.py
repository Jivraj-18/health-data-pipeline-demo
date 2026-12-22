"""Run a SQL file from snowflake/ against Snowflake.

    pip install snowflake-connector-python python-dotenv
    python scripts/run_snowflake.py snowflake/01_connection.sql

Placeholders such as {{STORAGE_ACCOUNT}} are filled in from
local/environment.md, and the login comes from scripts/.env. Neither file is
ever published.
"""

import os
import re
import sys
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDERS = {
    "{{STORAGE_ACCOUNT}}": "Storage account",
    "{{AZURE_TENANT_ID}}": "Azure tenant ID",
}


def setting(label):
    """The first `value` in a row such as: | Region | ... `value` ... |"""
    notes = (ROOT / "local" / "environment.md").read_text(encoding="utf-8")
    row = re.search(rf"^\|\s*{re.escape(label)}\s*\|[^`\n]*`([^`\n]+)`", notes, re.MULTILINE)
    if not row:
        raise SystemExit(f"'{label}' was not found in local/environment.md")
    return row.group(1)


def connect():
    load_dotenv(ROOT / "scripts" / ".env")
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], token=os.environ["SNOWFLAKE_TOKEN"],
        authenticator="PROGRAMMATIC_ACCESS_TOKEN", role="MDF_BUILDER", warehouse="MDF_WH",
        login_timeout=60)


def read_sql(path, extras=()):
    """The file's SQL with every placeholder filled in."""
    sql = Path(path).read_text(encoding="utf-8")
    for placeholder, label in PLACEHOLDERS.items():
        if placeholder in sql:
            sql = sql.replace(placeholder, setting(label))
    for extra in extras:
        name, value = extra.split("=", 1)
        sql = sql.replace("{{" + name + "}}", value)
    if unknown := re.search(r"\{\{\w+\}\}", sql):
        raise SystemExit(f"Unknown placeholder: {unknown.group()}")
    return sql


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/run_snowflake.py <file.sql> [NAME=value ...]")
    sql = read_sql(sys.argv[1], sys.argv[2:])

    connection = connect()
    try:
        for cursor in connection.execute_string(sql, remove_comments=True):
            for row in cursor:
                print(" | ".join(str(value) for value in row))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
