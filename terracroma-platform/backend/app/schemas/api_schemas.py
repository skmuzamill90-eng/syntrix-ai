from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class UserRegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=6)
    department: str = "CMPDI Geology"
    role_name: str = "officer"


class UserLoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class MineCreateRequest(BaseModel):
    name: str
    code: Optional[str] = None
    subsidiary: str = "CMPDI"
    state: Optional[str] = None
    mineral_type: str = "Coal"
    status: str = "Active"


class RagQueryRequest(BaseModel):
    question: str = Field(min_length=2)
    conversation_id: Optional[int] = None
    mine_name: Optional[str] = None
    financial_year: Optional[str] = None
    category: Optional[str] = None
    document_ids: Optional[List[int]] = None
    mode: str = "assistant"  # assistant | parliamentary
    language: str = "en"
    top_k: int = 6


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    mine_name: Optional[str] = None
    financial_year: Optional[str] = None
    category: Optional[str] = None
    top_k: int = 10
    semantic_weight: float = 0.65


class SummarizeRequest(BaseModel):
    document_id: Optional[int] = None
    document_ids: Optional[List[int]] = None
    focus: str = "comprehensive"  # comprehensive | geological | safety | production | comparison


class ConflictResolveRequest(BaseModel):
    verified_value: str
    resolution_notes: str = ""


class ReportGenerateRequest(BaseModel):
    title: Optional[str] = None
    report_type: str = "Annual Production Report"
    source_document_id: Optional[int] = None
    mine_name: Optional[str] = None
    financial_year: Optional[str] = None
    date_range: Optional[str] = None
    parameters: List[str] = Field(default_factory=lambda: ["production", "geology", "safety", "validation"])
    custom_instructions: Optional[str] = None


class GroqConfigRequest(BaseModel):
    groq_api_key: str
    groq_model: str = "llama-3.3-70b-versatile"


class UserRoleUpdateRequest(BaseModel):
    role_name: str
    is_active: bool = True
