"""SQLAlchemy ORM Models for MySQL 8+ (16 core tables)."""
from app.core.database import Base, HAS_SQLALCHEMY

if HAS_SQLALCHEMY:
    from datetime import datetime
    from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

    class Role(Base):
        __tablename__ = "roles"
        id = Column(Integer, primary_key=True, index=True)
        name = Column(String(64), unique=True, nullable=False)
        description = Column(String(255))
        permissions_json = Column(Text, default="[]")

    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True, index=True)
        email = Column(String(255), unique=True, index=True, nullable=False)
        full_name = Column(String(255), nullable=False)
        hashed_password = Column(String(255), nullable=False)
        role_id = Column(Integer, ForeignKey("roles.id"), nullable=True)
        role_name = Column(String(64), default="officer", nullable=False)
        department = Column(String(128), default="CMPDI Geology")
        is_active = Column(Boolean, default=True)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class Mine(Base):
        __tablename__ = "mines"
        id = Column(Integer, primary_key=True, index=True)
        name = Column(String(255), unique=True, nullable=False)
        code = Column(String(64), unique=True)
        subsidiary = Column(String(128), default="CMPDI")
        state = Column(String(128))
        mineral_type = Column(String(64), default="Coal")
        status = Column(String(64), default="Active")
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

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
        ocr_applied = Column(Boolean, default=False)
        page_count = Column(Integer, default=0)
        processing_progress = Column(Integer, default=0, nullable=False)
        processing_error = Column(Text)
        uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class DocumentMetadata(Base):
        __tablename__ = "document_metadata"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        title = Column(String(255))
        author = Column(String(255))
        subsidiary = Column(String(128))
        summary = Column(Text)
        topics_json = Column(Text, default="[]")
        keywords_json = Column(Text, default="[]")
        extra_json = Column(Text, default="{}")

    class ExtractedText(Base):
        __tablename__ = "extracted_text"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        page_number = Column(Integer, default=1)
        sheet_name = Column(String(128))
        row_range = Column(String(64))
        extraction_method = Column(String(64), default="native")
        raw_text = Column(Text, nullable=False)
        tables_json = Column(Text, default="[]")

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

    class ExtractedRecord(Base):
        __tablename__ = "extracted_records"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        mine_name = Column(String(255), nullable=False)
        financial_year = Column(String(32), nullable=False)
        metric_type = Column(String(64), default="production")
        target_production = Column(Float, nullable=True)
        actual_production = Column(Float, nullable=True)
        unit = Column(String(32), default="MT")
        overburden_removal = Column(Float, nullable=True)
        stripping_ratio = Column(Float, nullable=True)
        coal_grade = Column(String(64), nullable=True)
        geological_params_json = Column(Text, default="{}")
        safety_info_json = Column(Text, default="{}")
        equipment_info_json = Column(Text, default="{}")
        page_number = Column(Integer, default=1)
        sheet_name = Column(String(128))
        source_excerpt = Column(Text)
        validation_status = Column(String(32), default="pending")
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class ValidationResult(Base):
        __tablename__ = "validation_results"
        id = Column(Integer, primary_key=True, index=True)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
        record_id = Column(Integer, ForeignKey("extracted_records.id", ondelete="CASCADE"), nullable=True)
        rule_name = Column(String(128), nullable=False)
        severity = Column(String(32), nullable=False)
        message = Column(Text, nullable=False)
        field_name = Column(String(64))
        resolved = Column(Boolean, default=False)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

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
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class ChatConversation(Base):
        __tablename__ = "chat_conversations"
        id = Column(Integer, primary_key=True, index=True)
        user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
        title = Column(String(255), nullable=False)
        mode = Column(String(64), default="assistant")
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())
        updated_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class ChatMessage(Base):
        __tablename__ = "chat_messages"
        id = Column(Integer, primary_key=True, index=True)
        conversation_id = Column(Integer, ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
        role = Column(String(32), nullable=False)
        content = Column(Text, nullable=False)
        confidence = Column(Float, nullable=True)
        evidence_strength = Column(String(32), nullable=True)
        citations_json = Column(Text, default="[]")
        extracted_values_json = Column(Text, default="[]")
        conflict_warnings_json = Column(Text, default="[]")
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class Report(Base):
        __tablename__ = "reports"
        id = Column(Integer, primary_key=True, index=True)
        title = Column(String(255), nullable=False)
        report_type = Column(String(128), nullable=False)
        mine_name = Column(String(255))
        financial_year = Column(String(32))
        date_range = Column(String(64))
        parameters_json = Column(Text, default="{}")
        summary_text = Column(Text)
        pdf_path = Column(String(512))
        docx_path = Column(String(512))
        validation_warnings_json = Column(Text, default="[]")
        created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class ReportSource(Base):
        __tablename__ = "report_sources"
        id = Column(Integer, primary_key=True, index=True)
        report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False)
        document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
        filename = Column(String(255), nullable=False)
        page_number = Column(Integer, default=1)
        excerpt = Column(Text)

    class Notification(Base):
        __tablename__ = "notifications"
        id = Column(Integer, primary_key=True, index=True)
        alert_type = Column(String(64), nullable=False)
        severity = Column(String(32), default="info")
        title = Column(String(255), nullable=False)
        message = Column(Text, nullable=False)
        related_entity_type = Column(String(64))
        related_entity_id = Column(Integer, nullable=True)
        is_read = Column(Boolean, default=False)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())

    class AuditLog(Base):
        __tablename__ = "audit_logs"
        id = Column(Integer, primary_key=True, index=True)
        user_id = Column(Integer, nullable=True)
        user_email = Column(String(255))
        action = Column(String(128), nullable=False)
        entity_type = Column(String(64))
        entity_id = Column(Integer, nullable=True)
        details = Column(Text)
        created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat())
