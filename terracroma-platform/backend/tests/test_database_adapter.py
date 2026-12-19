import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

base_url = make_url(dotenv_values(BACKEND_DIR / ".env")["DATABASE_URL"])
os.environ["DATABASE_URL"] = base_url.set(database="syntrix_test").render_as_string(
    hide_password=False
)

from app.core.database import _MySQLSessionAdapter


class _FakeMappings:
    def fetchone(self):
        return {"id": 7, "name": "Mine A"}

    def fetchall(self):
        return [{"id": 7, "name": "Mine A"}]


class _FakeResult:
    lastrowid = 12
    rowcount = 1
    returns_rows = True

    def mappings(self):
        return _FakeMappings()


class _FakeConnection:
    def __init__(self):
        self.statement = None
        self.params = None

    def exec_driver_sql(self, statement, params):
        self.statement = statement
        self.params = params
        return _FakeResult()


class _FakeSession:
    def __init__(self, connection):
        self._connection = connection

    def connection(self):
        return self._connection


def test_mysql_adapter_translates_legacy_insert_and_parameters():
    raw_connection = _FakeConnection()
    connection = _MySQLSessionAdapter(_FakeSession(raw_connection))

    result = connection.execute(
        "INSERT IGNORE INTO mines (name) VALUES (?)",
        ("Mine A",),
    )

    assert raw_connection.statement == "INSERT IGNORE INTO mines (name) VALUES (%s)"
    assert raw_connection.params == ("Mine A",)
    assert result.lastrowid == 12


def test_mysql_adapter_exposes_mapping_rows():
    connection = _MySQLSessionAdapter(_FakeSession(_FakeConnection()))

    row = connection.execute("SELECT id, name FROM mines").fetchone()

    assert row["id"] == 7
    assert row[0] == 7
    assert dict(row) == {"id": 7, "name": "Mine A"}
