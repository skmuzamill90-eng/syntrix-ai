"""SQLAlchemy ORM models for SYNTRIX MySQL 8+."""
from app.core.database import Base, HAS_SQLALCHEMY

if HAS_SQLALCHEMY:
    from datetime import datetime

    from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, text
    from sqlalchemy.orm import relationship

    class Role(Base):
        __tablename__ = "roles"
        id = Column(Integer, primary_key=True, index=True)
        name = Column(String(64), unique=True, nullable=False)
        description = Column(String(255))
        permissions_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )

        users = relationship("User", back_populates="role")

    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True, index=True)
        email = Column(String(255), unique=True, index=True, nullable=False)
        full_name = Column(String(255), nullable=False)
        hashed_password = Column(String(255), nullable=False)
        role_id = Column(Integer, ForeignKey("roles.id"), nullable=True)
        role_name = Column(String(64), default="officer", nullable=False)
        department = Column(String(128), default="CMPDI Geology")
        is_active = Column(Boolean, default=True, nullable=False)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        role = relationship("Role", back_populates="users")
        documents = relationship("Document", back_populates="uploaded_by_user")
        conversations = relationship("ChatConversation", back_populates="user")
        reports = relationship("Report", back_populates="created_by_user")
        verified_conflicts = relationship("DataConflict", back_populates="verified_by_user")

    class Mine(Base):
        __tablename__ = "mines"
        id = Column(Integer, primary_key=True, index=True)
        name = Column(String(255), unique=True, nullable=False)
        code = Column(String(64), unique=True)
        subsidiary = Column(String(128), default="CMPDI")
        state = Column(String(128))
        mineral_type = Column(String(64), default="Coal")
        status = Column(String(64), default="Active")
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    class Document(Base):
        __tablename__ = "documents"
        id = Column(Integer, primary_key=True, index=True)
        filename = Column(String(255), nullable=False)
        original_filename = Column(String(255), nullable=False)
        file_path = Column(String(512), nullable=False)
        file_type = Column(String(32), nullable=False)
        file_size_bytes = Column(Integer, nullable=False)
        file_hash = Column(String(128), index=True)
        mine_name = Column(String(255))
        financial_year = Column(String(32))
        category = Column(String(128), default="General")
        status = Column(String(64), default="processed")
        ocr_applied = Column(Boolean, default=False, nullable=False)
        page_count = Column(Integer, default=0)
        processing_progress = Column(Integer, default=0, nullable=False)
        processing_error = Column(Text)
        uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        uploaded_by_user = relationship("User", back_populates="documents")
        document_metadata = relationship(
            "DocumentMetadata",
            back_populates="document",
            uselist=False,
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        extracted_text = relationship(
            "ExtractedText",
            back_populates="document",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        chunks = relationship(
            "ChunkMetadata",
            back_populates="document",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        records = relationship(
            "ExtractedRecord",
            back_populates="document",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        validations = relationship(
            "ValidationResult",
            back_populates="document",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        conflicts_a = relationship(
            "DataConflict",
            foreign_keys="DataConflict.doc_a_id",
            back_populates="doc_a",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        conflicts_b = relationship(
            "DataConflict",
            foreign_keys="DataConflict.doc_b_id",
            back_populates="doc_b",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )
        report_sources = relationship(
            "ReportSource",
            back_populates="document",
            passive_deletes=True,
        )

    class DocumentMetadata(Base):
        __tablename__ = "document_metadata"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        title = Column(String(255))
        author = Column(String(255))
        subsidiary = Column(String(128))
        summary = Column(Text)
        topics_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        keywords_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        extra_json = Column(
            JSON,
            default=dict,
            server_default=text("(JSON_OBJECT())"),
            nullable=False,
        )

        document = relationship("Document", back_populates="document_metadata")

    class ExtractedText(Base):
        __tablename__ = "extracted_text"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        page_number = Column(Integer, default=1)
        sheet_name = Column(String(128))
        row_range = Column(String(64))
        extraction_method = Column(String(64), default="native")
        raw_text = Column(Text, nullable=False)
        tables_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )

        document = relationship("Document", back_populates="extracted_text")

    class ChunkMetadata(Base):
        __tablename__ = "chunk_metadata"
        id = Column(Integer, primary_key=True, index=True)
        chunk_uid = Column(String(128), unique=True, nullable=False)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        chunk_index = Column(Integer, nullable=False)
        page_number = Column(Integer, default=1)
        sheet_name = Column(String(128))
        row_ref = Column(String(64))
        mine_name = Column(String(255))
        financial_year = Column(String(32))
        category = Column(String(128))
        content = Column(Text, nullable=False)
        token_count = Column(Integer, default=0)
        faiss_vector_id = Column(Integer, nullable=True)

        document = relationship("Document", back_populates="chunks")

    class ExtractedRecord(Base):
        __tablename__ = "extracted_records"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        mine_name = Column(String(255), nullable=False)
        financial_year = Column(String(32), nullable=False)
        metric_type = Column(String(64), default="production", nullable=False)
        target_production = Column(Float)
        actual_production = Column(Float)
        unit = Column(String(32), default="MT")
        overburden_removal = Column(Float)
        stripping_ratio = Column(Float)
        coal_grade = Column(String(64))
        geological_params_json = Column(
            JSON,
            default=dict,
            server_default=text("(JSON_OBJECT())"),
            nullable=False,
        )
        safety_info_json = Column(
            JSON,
            default=dict,
            server_default=text("(JSON_OBJECT())"),
            nullable=False,
        )
        equipment_info_json = Column(
            JSON,
            default=dict,
            server_default=text("(JSON_OBJECT())"),
            nullable=False,
        )
        page_number = Column(Integer, default=1)
        sheet_name = Column(String(128))
        source_excerpt = Column(Text)
        validation_status = Column(String(32), default="pending")
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        document = relationship("Document", back_populates="records")
        validations = relationship(
            "ValidationResult",
            back_populates="record",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )

    class ValidationResult(Base):
        __tablename__ = "validation_results"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        record_id = Column(Integer, ForeignKey("extracted_records.id", ondelete="CASCADE"), nullable=True)
        rule_name = Column(String(128), nullable=False)
        severity = Column(String(32), nullable=False)
        message = Column(Text, nullable=False)
        field_name = Column(String(64))
        resolved = Column(Boolean, default=False, nullable=False)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        document = relationship("Document", back_populates="validations")
        record = relationship("ExtractedRecord", back_populates="validations")

    class DataConflict(Base):
        __tablename__ = "data_conflicts"
        id = Column(Integer, primary_key=True, index=True)
        mine_name = Column(String(255), nullable=False)
        financial_year = Column(String(32), nullable=False)
        field_name = Column(String(128), nullable=False)
        doc_a_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"))
        doc_a_name = Column(String(255), nullable=False)
        doc_a_value = Column(String(255), nullable=False)
        doc_a_page = Column(Integer, default=1)
        doc_b_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"))
        doc_b_name = Column(String(255), nullable=False)
        doc_b_value = Column(String(255), nullable=False)
        doc_b_page = Column(Integer, default=1)
        status = Column(String(32), default="open")
        verified_value = Column(String(255))
        verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        resolution_notes = Column(Text)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        doc_a = relationship(
            "Document",
            foreign_keys=[doc_a_id],
            back_populates="conflicts_a",
        )
        doc_b = relationship(
            "Document",
            foreign_keys=[doc_b_id],
            back_populates="conflicts_b",
        )
        verified_by_user = relationship("User", back_populates="verified_conflicts")

    class ChatConversation(Base):
        __tablename__ = "chat_conversations"
        id = Column(Integer, primary_key=True, index=True)
        user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
        title = Column(String(255), nullable=False)
        mode = Column(String(64), default="assistant")
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
        updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        user = relationship("User", back_populates="conversations")
        messages = relationship(
            "ChatMessage",
            back_populates="conversation",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )

    class ChatMessage(Base):
        __tablename__ = "chat_messages"
        id = Column(Integer, primary_key=True, index=True)
        conversation_id = Column(Integer, ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
        role = Column(String(32), nullable=False)
        content = Column(Text, nullable=False)
        confidence = Column(Float)
        evidence_strength = Column(String(32))
        citations_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        extracted_values_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        conflict_warnings_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        conversation = relationship("ChatConversation", back_populates="messages")

    class Report(Base):
        __tablename__ = "reports"
        id = Column(Integer, primary_key=True, index=True)
        title = Column(String(255), nullable=False)
        report_type = Column(String(128), nullable=False)
        mine_name = Column(String(255))
        financial_year = Column(String(32))
        date_range = Column(String(64))
        parameters_json = Column(
            JSON,
            default=dict,
            server_default=text("(JSON_OBJECT())"),
            nullable=False,
        )
        summary_text = Column(Text)
        pdf_path = Column(String(512))
        docx_path = Column(String(512))
        validation_warnings_json = Column(
            JSON,
            default=list,
            server_default=text("(JSON_ARRAY())"),
            nullable=False,
        )
        created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        created_by_user = relationship("User", back_populates="reports")
        sources = relationship(
            "ReportSource",
            back_populates="report",
            cascade="all, delete-orphan",
            passive_deletes=True,
        )

    class ReportSource(Base):
        __tablename__ = "report_sources"
        id = Column(Integer, primary_key=True, index=True)
        report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
        filename = Column(String(255), nullable=False)
        page_number = Column(Integer, default=1)
        excerpt = Column(Text)

        report = relationship("Report", back_populates="sources")
        document = relationship("Document", back_populates="report_sources")

    class Notification(Base):
        __tablename__ = "notifications"
        id = Column(Integer, primary_key=True, index=True)
        alert_type = Column(String(64), nullable=False)
        severity = Column(String(32), default="info")
        title = Column(String(255), nullable=False)
        message = Column(Text, nullable=False)
        related_entity_type = Column(String(64))
        related_entity_id = Column(Integer)
        is_read = Column(Boolean, default=False, nullable=False)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    class AuditLog(Base):
        __tablename__ = "audit_logs"
        id = Column(Integer, primary_key=True, index=True)
        user_id = Column(Integer)
        user_email = Column(String(255))
        action = Column(String(128), nullable=False)
        entity_type = Column(String(64))
        entity_id = Column(Integer)
        details = Column(Text)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
