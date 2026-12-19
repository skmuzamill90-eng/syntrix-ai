from typing import Any, Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker, declarative_base

from app.core.config import settings


HAS_SQLALCHEMY = True


def _validate_database_url() -> None:
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required. Configure a MySQL URL in .env.")
    if not settings.DATABASE_URL.startswith("mysql+pymysql://"):
        raise ValueError("DATABASE_URL must use mysql+pymysql://.")


_validate_database_url()

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_recycle=settings.DATABASE_POOL_RECYCLE,
    pool_timeout=settings.DATABASE_POOL_TIMEOUT,
    connect_args={"connect_timeout": settings.DATABASE_CONNECT_TIMEOUT},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    bind=engine,
)
Base = declarative_base()


class _MySQLResult:
    def __init__(self, result: Any):
        self._result = result
        self.lastrowid = result.lastrowid
        self.rowcount = result.rowcount

    def fetchone(self):
        row = self._result.mappings().fetchone() if self._result.returns_rows else None
        return _MySQLRow(row) if row is not None else None

    def fetchall(self):
        if not self._result.returns_rows:
            return []
        return [_MySQLRow(row) for row in self._result.mappings().fetchall()]


class _MySQLRow:
    def __init__(self, row: Any):
        self._mapping = row
        self._values = tuple(row.values())

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return self._mapping[key]

    def __iter__(self):
        return iter(self._mapping.keys())

    def __len__(self):
        return len(self._mapping)

    def keys(self):
        return self._mapping.keys()

    def items(self):
        return self._mapping.items()

    def get(self, key, default=None):
        return self._mapping.get(key, default)

    def __repr__(self):
        return repr(self._mapping)


class _MySQLSessionAdapter:
    def __init__(self, session: Session):
        self._session = session

    def execute(self, statement: str, params=()):
        statement = statement.replace("?", "%s")
        result = self._session.connection().exec_driver_sql(
            statement,
            tuple(params or ()),
        )
        return _MySQLResult(result)

    def executemany(self, statement: str, parameter_sets):
        statement = statement.replace("?", "%s")
        result = self._session.connection().exec_driver_sql(
            statement,
            list(parameter_sets),
        )
        return _MySQLResult(result)

    def commit(self):
        self._session.commit()

    def rollback(self):
        self._session.rollback()

    def close(self):
        self._session.close()


DatabaseSession = _MySQLSessionAdapter


DATE_TIME_COLUMNS = {
    "users": ["created_at"],
    "mines": ["created_at"],
    "documents": ["created_at"],
    "extracted_records": ["created_at"],
    "validation_results": ["created_at"],
    "data_conflicts": ["created_at"],
    "chat_conversations": ["created_at", "updated_at"],
    "chat_messages": ["created_at"],
    "reports": ["created_at"],
    "notifications": ["created_at"],
    "audit_logs": ["created_at"],
}

JSON_COLUMNS = {
    "roles": {"permissions_json": "JSON_ARRAY()"},
    "document_metadata": {
        "topics_json": "JSON_ARRAY()",
        "keywords_json": "JSON_ARRAY()",
        "extra_json": "JSON_OBJECT()",
    },
    "extracted_text": {"tables_json": "JSON_ARRAY()"},
    "extracted_records": {
        "geological_params_json": "JSON_OBJECT()",
        "safety_info_json": "JSON_OBJECT()",
        "equipment_info_json": "JSON_OBJECT()",
    },
    "chat_messages": {
        "citations_json": "JSON_ARRAY()",
        "extracted_values_json": "JSON_ARRAY()",
        "conflict_warnings_json": "JSON_ARRAY()",
    },
    "reports": {
        "parameters_json": "JSON_OBJECT()",
        "validation_warnings_json": "JSON_ARRAY()",
    },
}


def get_raw_conn() -> DatabaseSession:
    return DatabaseSession(SessionLocal())


def _migrate_mysql_documents():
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


def _migrate_mysql_schema():
    column_info = {
        table: {
            column["name"]: column
            for column in inspect(engine).get_columns(table)
        }
        for table in set(DATE_TIME_COLUMNS) | set(JSON_COLUMNS)
    }

    with engine.begin() as conn:
        for table, columns in DATE_TIME_COLUMNS.items():
            for column in columns:
                if "DATETIME" in str(column_info[table][column]["type"]).upper():
                    continue
                conn.execute(text(
                    f"""
                    UPDATE `{table}`
                    SET `{column}` = STR_TO_DATE(
                        REPLACE(`{column}`, 'T', ' '),
                        '%Y-%m-%d %H:%i:%s.%f'
                    )
                    WHERE `{column}` IS NOT NULL
                    """
                ))
                conn.execute(text(
                    f"ALTER TABLE `{table}` MODIFY `{column}` DATETIME(6) NOT NULL"
                ))

        for table, columns in JSON_COLUMNS.items():
            for column, default_expression in columns.items():
                column_type = str(column_info[table][column]["type"]).upper()
                column_default = column_info[table][column].get("default")
                if "JSON" in column_type and column_default is not None:
                    continue
                conn.execute(text(
                    f"""
                    ALTER TABLE `{table}`
                    MODIFY `{column}` JSON NOT NULL
                    DEFAULT ({default_expression})
                    """
                ))


def check_db_connection() -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def init_db():
    """Initialize the MySQL schema and apply document metadata migrations."""
    from app.models import orm_models  # noqa: F401

    check_db_connection()
    Base.metadata.create_all(bind=engine)
    _migrate_mysql_schema()
    _migrate_mysql_documents()


def get_db() -> Generator[DatabaseSession, None, None]:
    conn = get_raw_conn()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
