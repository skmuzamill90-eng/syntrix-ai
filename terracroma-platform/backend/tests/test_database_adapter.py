import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import _MySQLConnection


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


def test_mysql_adapter_translates_legacy_sqlite_insert_and_parameters():
    raw_connection = _FakeConnection()
    connection = _MySQLConnection(raw_connection)

    result = connection.execute(
        "INSERT OR IGNORE INTO mines (name) VALUES (?)",
        ("Mine A",),
    )

    assert raw_connection.statement == "INSERT IGNORE INTO mines (name) VALUES (%s)"
    assert raw_connection.params == ("Mine A",)
    assert result.lastrowid == 12


def test_mysql_adapter_exposes_mapping_rows():
    connection = _MySQLConnection(_FakeConnection())

    row = connection.execute("SELECT id, name FROM mines").fetchone()

    assert row["id"] == 7
    assert dict(row) == {"id": 7, "name": "Mine A"}
