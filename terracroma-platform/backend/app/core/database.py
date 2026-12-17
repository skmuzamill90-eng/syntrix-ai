import sqlite3
import re
from pathlib import Path
from typing import Any, Generator
from app.core.config import settings

try:
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker, declarative_base
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False


if HAS_SQLALCHEMY:
    connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
    engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base = declarative_base()
else:
    engine = None
    SessionLocal = None
    Base = None


class _MySQLResult:
    def __init__(self, result: Any):
        self._result = result
        self.lastrowid = result.lastrowid
        self.rowcount = result.rowcount

    def fetchone(self):
        return self._result.mappings().fetchone() if self._result.returns_rows else None

    def fetchall(self):
        return self._result.mappings().fetchall() if self._result.returns_rows else []


class _MySQLConnection:
    def __init__(self, connection: Any):
        self._connection = connection

    def execute(self, statement: str, params=()):
        statement = re.sub(r"\bINSERT\s+OR\s+IGNORE\b", "INSERT IGNORE", statement, flags=re.IGNORECASE)
        statement = statement.replace("?", "%s")
        result = self._connection.exec_driver_sql(statement, tuple(params or ()))
        return _MySQLResult(result)

    def executemany(self, statement: str, parameter_sets):
        statement = re.sub(r"\bINSERT\s+OR\s+IGNORE\b", "INSERT IGNORE", statement, flags=re.IGNORECASE)
        statement = statement.replace("?", "%s")
        result = self._connection.exec_driver_sql(statement, list(parameter_sets))
        return _MySQLResult(result)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


SQLITE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    permissions_json TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    hashed_password TEXT NOT NULL,
    role_id INTEGER REFERENCES roles(id),
    role_name TEXT NOT NULL DEFAULT 'officer',
    department TEXT DEFAULT 'CMPDI Geology',
    is_active INTEGER DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    code TEXT UNIQUE,
    subsidiary TEXT DEFAULT 'CMPDI',
    state TEXT,
    mineral_type TEXT DEFAULT 'Coal',
    status TEXT DEFAULT 'Active',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    file_hash TEXT,
    mine_name TEXT,
    financial_year TEXT,
    category TEXT DEFAULT 'General',
    status TEXT DEFAULT 'processed',
    ocr_applied INTEGER DEFAULT 0,
    page_count INTEGER DEFAULT 0,
    processing_progress INTEGER NOT NULL DEFAULT 0,
    processing_error TEXT,
    uploaded_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    title TEXT,
    author TEXT,
    subsidiary TEXT,
    summary TEXT,
    topics_json TEXT DEFAULT '[]',
    keywords_json TEXT DEFAULT '[]',
    extra_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS extracted_text (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_number INTEGER DEFAULT 1,
    sheet_name TEXT,
    row_range TEXT,
    extraction_method TEXT DEFAULT 'native',
    raw_text TEXT NOT NULL,
    tables_json TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS chunk_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_uid TEXT UNIQUE NOT NULL,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    page_number INTEGER DEFAULT 1,
    sheet_name TEXT,
    row_ref TEXT,
    mine_name TEXT,
    financial_year TEXT,
    category TEXT,
    content TEXT NOT NULL,
    token_count INTEGER DEFAULT 0,
    faiss_vector_id INTEGER
);

CREATE TABLE IF NOT EXISTS extracted_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    mine_name TEXT NOT NULL,
    financial_year TEXT NOT NULL,
    metric_type TEXT NOT NULL DEFAULT 'production',
    target_production REAL,
    actual_production REAL,
    unit TEXT DEFAULT 'MT',
    overburden_removal REAL,
    stripping_ratio REAL,
    coal_grade TEXT,
    geological_params_json TEXT DEFAULT '{}',
    safety_info_json TEXT DEFAULT '{}',
    equipment_info_json TEXT DEFAULT '{}',
    page_number INTEGER DEFAULT 1,
    sheet_name TEXT,
    source_excerpt TEXT,
    validation_status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS validation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    record_id INTEGER REFERENCES extracted_records(id) ON DELETE CASCADE,
    rule_name TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    field_name TEXT,
    resolved INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_conflicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mine_name TEXT NOT NULL,
    financial_year TEXT NOT NULL,
    field_name TEXT NOT NULL,
    doc_a_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    doc_a_name TEXT NOT NULL,
    doc_a_value TEXT NOT NULL,
    doc_a_page INTEGER DEFAULT 1,
    doc_b_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    doc_b_name TEXT NOT NULL,
    doc_b_value TEXT NOT NULL,
    doc_b_page INTEGER DEFAULT 1,
    status TEXT DEFAULT 'open',
    verified_value TEXT,
    verified_by INTEGER REFERENCES users(id),
    resolution_notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    title TEXT NOT NULL,
    mode TEXT DEFAULT 'assistant',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    confidence REAL,
    evidence_strength TEXT,
    citations_json TEXT DEFAULT '[]',
    extracted_values_json TEXT DEFAULT '[]',
    conflict_warnings_json TEXT DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    report_type TEXT NOT NULL,
    mine_name TEXT,
    financial_year TEXT,
    date_range TEXT,
    parameters_json TEXT DEFAULT '{}',
    summary_text TEXT,
    pdf_path TEXT,
    docx_path TEXT,
    validation_warnings_json TEXT DEFAULT '[]',
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    filename TEXT NOT NULL,
    page_number INTEGER DEFAULT 1,
    excerpt TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'info',
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    related_entity_type TEXT,
    related_entity_id INTEGER,
    is_read INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    user_email TEXT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    details TEXT,
    created_at TEXT NOT NULL
);
"""


def get_sqlite_path() -> Path:
    url = settings.DATABASE_URL
    if url.startswith("sqlite:///"):
        p = Path(url.replace("sqlite:///", "", 1))
    else:
        p = settings.STORAGE_DIR / "syntrix.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def get_raw_conn():
    if settings.DATABASE_URL.startswith("sqlite"):
        conn = sqlite3.connect(str(get_sqlite_path()), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    if not HAS_SQLALCHEMY or engine is None:
        raise RuntimeError("SQLAlchemy is required for the configured non-SQLite database.")
    if not settings.DATABASE_URL.startswith("mysql"):
        raise ValueError(f"Unsupported DATABASE_URL scheme: {settings.DATABASE_URL.split(':', 1)[0]}")
    return _MySQLConnection(engine.connect())


def _migrate_sqlite(conn: sqlite3.Connection):
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(documents)").fetchall()}
    if "processing_progress" not in columns:
        conn.execute("ALTER TABLE documents ADD COLUMN processing_progress INTEGER NOT NULL DEFAULT 0")
    if "processing_error" not in columns:
        conn.execute("ALTER TABLE documents ADD COLUMN processing_error TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_file_hash ON documents(file_hash)")


def _migrate_mysql_documents():
    if engine is None:
        raise RuntimeError("MySQL database engine is not available.")
    columns = {column["name"] for column in inspect(engine).get_columns("documents")}
    indexes = {index["name"] for index in inspect(engine).get_indexes("documents")}
    with engine.begin() as conn:
        if "processing_progress" not in columns:
            conn.execute(text(
                "ALTER TABLE documents ADD COLUMN processing_progress INTEGER NOT NULL DEFAULT 0"
            ))
        if "processing_error" not in columns:
            conn.execute(text("ALTER TABLE documents ADD COLUMN processing_error TEXT"))
        if "ix_documents_file_hash" not in indexes:
            conn.execute(text("CREATE INDEX ix_documents_file_hash ON documents (file_hash)"))


def init_db():
    """Initialize the configured database schema and apply document metadata migrations."""
    if HAS_SQLALCHEMY and not settings.DATABASE_URL.startswith("sqlite"):
        from app.models import orm_models  # noqa: F401
        Base.metadata.create_all(bind=engine)
        _migrate_mysql_documents()
    else:
        conn = get_raw_conn()
        try:
            conn.executescript(SQLITE_SCHEMA_SQL)
            _migrate_sqlite(conn)
            conn.commit()
        finally:
            conn.close()


def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = get_raw_conn()
    try:
        yield conn
    finally:
        conn.close()
