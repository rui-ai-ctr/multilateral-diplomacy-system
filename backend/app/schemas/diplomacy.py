from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, Field


# --- Auth ---
class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    email: str
    role: str
    department: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Mechanism & Country ---
class MechanismOut(BaseModel):
    id: int
    code: str
    name: str
    full_name: str
    category: str
    founded_year: int | None = None
    headquarters: str | None = None
    description: str | None = None

    model_config = {"from_attributes": True}


class CountryOut(BaseModel):
    id: int
    iso_code: str
    name_zh: str
    name_en: str
    map_name: str
    region: str
    longitude: float
    latitude: float
    is_g20: int
    is_brics: int
    is_un_p5: int

    model_config = {"from_attributes": True}


# --- Conference ---
class ConferenceCreate(BaseModel):
    mechanism_id: int
    code: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=200)
    theme: str = ""
    host_country_id: int
    host_city: str
    start_date: date
    end_date: date
    year: int
    status: Literal["planned", "ongoing", "concluded"] = "concluded"
    level: Literal["summit", "ministerial", "senior_official", "working_group"] = "summit"
    summary: str | None = None


class ConferenceUpdate(BaseModel):
    title: str | None = None
    theme: str | None = None
    host_city: str | None = None
    status: Literal["planned", "ongoing", "concluded"] | None = None
    summary: str | None = None


class ConferenceOut(BaseModel):
    id: int
    mechanism_id: int
    mechanism_code: str = ""
    mechanism_name: str = ""
    code: str
    title: str
    theme: str
    host_country_id: int
    host_country_name: str = ""
    host_city: str
    start_date: date
    end_date: date
    year: int
    status: str
    level: str
    summary: str | None = None
    agenda_count: int = 0
    doc_count: int = 0
    action_count: int = 0
    avg_progress_pct: float = 0.0


# --- Agenda ---
class AgendaCreate(BaseModel):
    conference_id: int
    code: str
    title: str
    domain: str
    priority: Literal["high", "medium", "low"] = "high"
    description: str | None = None


class AgendaOut(BaseModel):
    id: int
    conference_id: int
    code: str
    title: str
    domain: str
    priority: str
    description: str | None = None

    model_config = {"from_attributes": True}


# --- OutcomeDoc ---
class OutcomeDocCreate(BaseModel):
    conference_id: int
    agenda_id: int | None = None
    doc_no: str
    title: str
    doc_type: Literal["declaration", "communique", "action_plan", "treaty", "initiative"] = "declaration"
    adopted_date: date
    binding_level: Literal["legally_binding", "politically_binding", "voluntary"] = "politically_binding"
    summary: str | None = None


class OutcomeDocOut(BaseModel):
    id: int
    conference_id: int
    agenda_id: int | None = None
    doc_no: str
    title: str
    doc_type: str
    adopted_date: date
    binding_level: str
    summary: str | None = None

    model_config = {"from_attributes": True}


# --- ActionItem ---
class ActionItemCreate(BaseModel):
    conference_id: int
    outcome_doc_id: int
    code: str
    title: str
    lead_agency: str
    target_country_id: int | None = None
    due_date: date
    progress_pct: int = Field(default=0, ge=0, le=100)


class ActionProgressUpdate(BaseModel):
    progress_pct: int = Field(..., ge=0, le=100)
    note: str | None = None


class ActionItemOut(BaseModel):
    id: int
    conference_id: int
    outcome_doc_id: int
    code: str
    title: str
    lead_agency: str
    target_country_id: int | None = None
    due_date: date
    progress_pct: int
    status: str
    risk_level: str
    last_updated_by: str
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


# --- AuditLog ---
class AuditLogOut(BaseModel):
    id: int
    entity_type: str
    entity_id: int | None = None
    action_type: str
    actor_username: str
    old_value: str | None = None
    new_value: str | None = None
    detail: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- AI Communique Parser Schemas ---
class AiParseRequest(BaseModel):
    raw_text: str = Field(..., min_length=20, description="粘贴的会议公报/联合声明文本")
    mechanism_code: str | None = Field(default=None, description="可选提示机制代码，如 G20/BRICS")


class AiParsedAction(BaseModel):
    code: str
    title: str
    lead_agency: str
    due_date: date
    progress_pct: int = Field(default=15, ge=0, le=100)


class AiParsedDoc(BaseModel):
    doc_no: str
    title: str
    doc_type: Literal["declaration", "communique", "action_plan", "treaty", "initiative"] = "communique"
    adopted_date: date
    binding_level: Literal["legally_binding", "politically_binding", "voluntary"] = "politically_binding"
    summary: str
    actions: list[AiParsedAction] = Field(default_factory=list)


class AiParsedAgenda(BaseModel):
    code: str
    title: str
    domain: str
    priority: Literal["high", "medium", "low"] = "high"
    description: str
    outcome_docs: list[AiParsedDoc] = Field(default_factory=list)


class AiParsedConference(BaseModel):
    mechanism_code: str
    code: str
    title: str
    theme: str
    host_country_iso: str = "CHN"
    host_city: str
    start_date: date
    end_date: date
    year: int
    level: Literal["summit", "ministerial", "senior_official", "working_group"] = "summit"
    summary: str
    agendas: list[AiParsedAgenda] = Field(default_factory=list)


class AiParseResponse(BaseModel):
    engine: str
    parsed: AiParsedConference
