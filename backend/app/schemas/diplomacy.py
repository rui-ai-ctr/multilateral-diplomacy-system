"""接口的请求与响应模型。枚举取值与数据库 ENUM 一致。"""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ConferenceStatus = Literal["planned", "ongoing", "concluded"]
ConferenceLevel = Literal["summit", "ministerial", "senior_official", "working_group"]
Domain = Literal["气候能源", "数字AI", "贸易金融", "粮食安全", "和平安全", "发展合作"]
Priority = Literal["high", "medium", "low"]
DocType = Literal["declaration", "communique", "action_plan", "treaty", "initiative", "decision"]
BindingLevel = Literal["legally_binding", "politically_binding", "voluntary"]
ActivityType = Literal["plenary", "bilateral", "side_event", "signing", "preparatory"]
ActivityStatus = Literal["planned", "confirmed", "completed", "cancelled"]


class Payload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- 登录 ----------
class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(Record):
    id: int
    username: str
    full_name: str
    email: str
    role: str
    department: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- 基础资料 ----------
class MechanismOut(Record):
    id: int
    code: str
    name: str
    full_name: str
    category: str
    founded_year: int | None = None
    headquarters: str | None = None
    description: str | None = None


class CountryOut(Record):
    id: int
    iso_code: str
    name_zh: str
    name_en: str
    map_name: str
    region: str
    longitude: float
    latitude: float


# ---------- 会议 ----------
class ConferenceCreate(Payload):
    mechanism_id: int
    code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    theme: str = Field(default="", max_length=255)
    host_country_id: int
    host_city: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date
    status: ConferenceStatus = "planned"
    level: ConferenceLevel = "summit"
    summary: str | None = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class ConferenceUpdate(Payload):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    theme: str | None = Field(default=None, max_length=255)
    host_city: str | None = Field(default=None, min_length=1, max_length=100)
    start_date: date | None = None
    end_date: date | None = None
    status: ConferenceStatus | None = None
    level: ConferenceLevel | None = None
    summary: str | None = None


class ParticipantIn(Payload):
    country_id: int
    role_type: Literal["member", "guest", "observer"] = "member"
    delegation_level: str = Field(default="代表团", min_length=1, max_length=64)


# ---------- 外交活动 ----------
class ActivityIn(Payload):
    conference_id: int
    title: str = Field(min_length=2, max_length=200)
    activity_type: ActivityType = "plenary"
    venue: str = Field(min_length=1, max_length=120)
    start_time: datetime
    end_time: datetime
    status: ActivityStatus = "planned"
    remark: str | None = Field(default=None, max_length=255)
    country_ids: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_time(self):
        if self.end_time <= self.start_time:
            raise ValueError("活动结束时间必须晚于开始时间")
        return self


# ---------- 议题 / 成果 / 行动 ----------
class AgendaUpdate(Payload):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    domain: Domain
    priority: Priority = "high"
    description: str | None = None


class AgendaCreate(AgendaUpdate):
    conference_id: int


class AgendaOut(Record):
    id: int
    conference_id: int
    code: str
    title: str
    domain: str
    priority: str
    description: str | None = None


class OutcomeDocUpdate(Payload):
    doc_no: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=240)
    doc_type: DocType = "declaration"
    adopted_date: date
    binding_level: BindingLevel = "politically_binding"
    summary: str | None = None
    initiative_ids: list[int] | None = Field(default=None, description="关联的中国方案；不传则保持不变")


class OutcomeDocCreate(OutcomeDocUpdate):
    agenda_id: int


class OutcomeDocOut(Record):
    id: int
    agenda_id: int
    doc_no: str
    title: str
    doc_type: str
    adopted_date: date
    binding_level: str
    summary: str | None = None


class ActionItemUpdate(Payload):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=240)
    lead_agency: str = Field(min_length=2, max_length=120)
    target_country_id: int | None = None
    due_date: date
    progress_pct: int = Field(default=0, ge=0, le=100)


class ActionItemCreate(ActionItemUpdate):
    outcome_doc_id: int


class ActionProgressUpdate(Payload):
    progress_pct: int = Field(ge=0, le=100)
    note: str | None = Field(default=None, max_length=255)


class ActionItemOut(Record):
    id: int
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


class AlertHandle(Payload):
    note: str = Field(min_length=2, max_length=255)


# ---------- 公报解析 ----------
class AiParseRequest(Payload):
    raw_text: str = Field(min_length=20, max_length=60000)
    mechanism_code: str | None = None


class AiParsedAction(Payload):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=240)
    lead_agency: str = Field(min_length=2, max_length=120)
    due_date: date
    progress_pct: int = Field(default=0, ge=0, le=100)


class AiParsedDoc(Payload):
    doc_no: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=240)
    doc_type: DocType = "communique"
    adopted_date: date
    binding_level: BindingLevel = "politically_binding"
    summary: str
    actions: list[AiParsedAction] = Field(default_factory=list)


class AiParsedAgenda(Payload):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    domain: Domain
    priority: Priority = "high"
    description: str
    outcome_docs: list[AiParsedDoc] = Field(default_factory=list)


class AiParsedConference(Payload):
    mechanism_code: str
    code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    theme: str = Field(default="", max_length=255)
    host_country_iso: str
    host_city: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date
    level: ConferenceLevel = "summit"
    summary: str
    agendas: list[AiParsedAgenda] = Field(default_factory=list)


class AiSearchRequest(Payload):
    query: str = Field(min_length=2, max_length=300)


class AiSearchSource(BaseModel):
    title: str
    url: str


class AiSearchResponse(BaseModel):
    text: str
    sources: list[AiSearchSource]


class LlmConfigUpdate(Payload):
    api_key: str = Field(default="", max_length=256)
    model: Literal["deepseek-flash", "deepseek-v4-pro"] = "deepseek-flash"
    thinking: bool = False
    remember: bool = False


class AiParseResponse(BaseModel):
    engine: str
    notice: str = ""  # 需要用户知道的情况，如模型失败后改用内置规则
    parsed: AiParsedConference
