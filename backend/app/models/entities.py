"""ORM 实体，与 db/init.sql 的 16 张表一一对应。

年份、行动状态、风险灯等派生值以只读属性提供，不对应数据库列。
"""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Column, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Table, Text, UniqueConstraint
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.functions import FunctionElement

from app.core.database import Base
from app.core.risk_rules import action_status, risk_level


class local_now(FunctionElement):
    """本地时间默认值。SQLite 的 CURRENT_TIMESTAMP 是 UTC，需要换算。"""

    type = DateTime()
    inherit_cache = True


@compiles(local_now, "sqlite")
def _sqlite_now(_element, _compiler, **_kw) -> str:
    return "(datetime('now', 'localtime'))"


@compiles(local_now)
def _default_now(_element, _compiler, **_kw) -> str:
    return "CURRENT_TIMESTAMP"


def choice(name: str, *values: str) -> Enum:
    return Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


ROLES = ("admin", "diplomat", "analyst")
CONFERENCE_STATUS = ("planned", "ongoing", "concluded")
CONFERENCE_LEVEL = ("summit", "ministerial", "senior_official", "working_group")
PARTICIPANT_ROLE = ("member", "guest", "observer")
ACTIVITY_TYPE = ("plenary", "bilateral", "side_event", "signing", "preparatory")
ACTIVITY_STATUS = ("planned", "confirmed", "completed", "cancelled")
DOMAINS = ("气候能源", "数字AI", "贸易金融", "粮食安全", "和平安全", "发展合作")
PRIORITY = ("high", "medium", "low")
DOC_TYPE = ("declaration", "communique", "action_plan", "treaty", "initiative", "decision")
BINDING_LEVEL = ("legally_binding", "politically_binding", "voluntary")
RELATION_TYPE = ("explicit", "aligned")


mechanism_members = Table(
    "mechanism_members",
    Base.metadata,
    Column("mechanism_id", ForeignKey("mechanisms.id", ondelete="CASCADE"), primary_key=True),
    Column("country_id", ForeignKey("countries.id", ondelete="CASCADE"), primary_key=True),
)

activity_countries = Table(
    "activity_countries",
    Base.metadata,
    Column("activity_id", ForeignKey("conference_activities.id", ondelete="CASCADE"), primary_key=True),
    Column("country_id", ForeignKey("countries.id", ondelete="RESTRICT"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(choice("chk_users_role", *ROLES), default="analyst")
    department: Mapped[str] = mapped_column(String(120), default="多边外交司")
    is_active: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())


class Mechanism(Base):
    __tablename__ = "mechanisms"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    full_name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(64))
    founded_year: Mapped[int | None]
    headquarters: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())

    members: Mapped[list["Country"]] = relationship(secondary=mechanism_members, order_by="Country.id")


class Country(Base):
    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(primary_key=True)
    iso_code: Mapped[str] = mapped_column(String(3), unique=True)
    name_zh: Mapped[str] = mapped_column(String(80), unique=True)
    name_en: Mapped[str] = mapped_column(String(100))
    map_name: Mapped[str] = mapped_column(String(100))
    region: Mapped[str] = mapped_column(String(64))
    longitude: Mapped[float] = mapped_column(Numeric(9, 4, asdecimal=False))
    latitude: Mapped[float] = mapped_column(Numeric(9, 4, asdecimal=False))


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class Conference(Base):
    __tablename__ = "conferences"
    __table_args__ = (CheckConstraint("end_date >= start_date", name="chk_conferences_dates"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    mechanism_id: Mapped[int] = mapped_column(ForeignKey("mechanisms.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    theme: Mapped[str] = mapped_column(String(255), default="", server_default="")
    host_country_id: Mapped[int] = mapped_column(ForeignKey("countries.id", ondelete="RESTRICT"))
    host_city: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(choice("chk_conferences_status", *CONFERENCE_STATUS), default="planned")
    level: Mapped[str] = mapped_column(choice("chk_conferences_level", *CONFERENCE_LEVEL), default="summit")
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())

    mechanism: Mapped[Mechanism] = relationship()
    host_country: Mapped[Country] = relationship()
    participants: Mapped[list["ConferenceParticipant"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    agendas: Mapped[list["Agenda"]] = relationship(
        back_populates="conference", cascade="all, delete-orphan", passive_deletes=True, order_by="Agenda.id"
    )

    @property
    def year(self) -> int:
        return self.start_date.year

    @property
    def outcome_docs(self) -> list["OutcomeDoc"]:
        return [doc for agenda in self.agendas for doc in agenda.outcome_docs]

    @property
    def action_items(self) -> list["ActionItem"]:
        return [action for doc in self.outcome_docs for action in doc.action_items]


class ConferenceParticipant(Base):
    __tablename__ = "conference_participants"

    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"), primary_key=True)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id", ondelete="RESTRICT"), primary_key=True)
    role_type: Mapped[str] = mapped_column(choice("chk_participants_role", *PARTICIPANT_ROLE), default="member")
    delegation_level: Mapped[str] = mapped_column(String(64), default="代表团")

    country: Mapped[Country] = relationship()


class ConferenceActivity(Base):
    __tablename__ = "conference_activities"
    __table_args__ = (CheckConstraint("end_time > start_time", name="chk_activities_time"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    activity_type: Mapped[str] = mapped_column(choice("chk_activities_type", *ACTIVITY_TYPE), default="plenary")
    venue: Mapped[str] = mapped_column(String(120))
    start_time: Mapped[datetime]
    end_time: Mapped[datetime]
    status: Mapped[str] = mapped_column(choice("chk_activities_status", *ACTIVITY_STATUS), default="planned")
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())

    conference: Mapped[Conference] = relationship()
    owner: Mapped[User | None] = relationship()
    countries: Mapped[list[Country]] = relationship(secondary=activity_countries, order_by="Country.id")


class Agenda(Base):
    __tablename__ = "agendas"
    __table_args__ = (UniqueConstraint("conference_id", "code", name="uk_agendas_conference_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    domain: Mapped[str] = mapped_column(choice("chk_agendas_domain", *DOMAINS))
    priority: Mapped[str] = mapped_column(choice("chk_agendas_priority", *PRIORITY), default="high")
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())

    conference: Mapped[Conference] = relationship(back_populates="agendas")
    outcome_docs: Mapped[list["OutcomeDoc"]] = relationship(
        back_populates="agenda", cascade="all, delete-orphan", passive_deletes=True, order_by="OutcomeDoc.id"
    )


class OutcomeDoc(Base):
    __tablename__ = "outcome_docs"

    id: Mapped[int] = mapped_column(primary_key=True)
    agenda_id: Mapped[int] = mapped_column(ForeignKey("agendas.id", ondelete="CASCADE"))
    doc_no: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(240))
    doc_type: Mapped[str] = mapped_column(choice("chk_docs_type", *DOC_TYPE), default="declaration")
    adopted_date: Mapped[date] = mapped_column(Date)
    binding_level: Mapped[str] = mapped_column(choice("chk_docs_binding", *BINDING_LEVEL), default="politically_binding")
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())

    agenda: Mapped[Agenda] = relationship(back_populates="outcome_docs")
    action_items: Mapped[list["ActionItem"]] = relationship(
        back_populates="outcome_doc", cascade="all, delete-orphan", passive_deletes=True, order_by="ActionItem.id"
    )
    initiative_links: Mapped[list["OutcomeInitiative"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class ActionItem(Base):
    __tablename__ = "action_items"
    __table_args__ = (
        UniqueConstraint("outcome_doc_id", "code", name="uk_action_items_doc_code"),
        CheckConstraint("progress_pct BETWEEN 0 AND 100", name="chk_action_items_progress"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    outcome_doc_id: Mapped[int] = mapped_column(ForeignKey("outcome_docs.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(240))
    lead_org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="RESTRICT"))
    target_country_id: Mapped[int | None] = mapped_column(ForeignKey("countries.id", ondelete="SET NULL"))
    due_date: Mapped[date] = mapped_column(Date)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    progress_note: Mapped[str | None] = mapped_column(String(255))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(server_default=local_now(), onupdate=datetime.now)

    outcome_doc: Mapped[OutcomeDoc] = relationship(back_populates="action_items")
    lead_org: Mapped[Organization] = relationship()
    updater: Mapped[User | None] = relationship()

    @property
    def lead_agency(self) -> str:
        return self.lead_org.name

    @property
    def last_updated_by(self) -> str:
        return self.updater.username if self.updater else "system"

    @property
    def status(self) -> str:
        return action_status(self.progress_pct, self.due_date)

    @property
    def risk_level(self) -> str:
        return risk_level(self.progress_pct, self.due_date)


class RiskAlert(Base):
    __tablename__ = "risk_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    action_id: Mapped[int] = mapped_column(ForeignKey("action_items.id", ondelete="CASCADE"))
    risk_level: Mapped[str] = mapped_column(choice("chk_alerts_level", "yellow", "red"))
    reason: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())
    handled_at: Mapped[datetime | None]
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    handle_note: Mapped[str | None] = mapped_column(String(255))


class Initiative(Base):
    __tablename__ = "initiatives"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    proposed_date: Mapped[date] = mapped_column(Date)
    occasion: Mapped[str] = mapped_column(String(160))
    core_idea: Mapped[str] = mapped_column(String(255))


class OutcomeInitiative(Base):
    __tablename__ = "outcome_initiatives"

    outcome_doc_id: Mapped[int] = mapped_column(ForeignKey("outcome_docs.id", ondelete="CASCADE"), primary_key=True)
    initiative_id: Mapped[int] = mapped_column(ForeignKey("initiatives.id", ondelete="CASCADE"), primary_key=True)
    relation_type: Mapped[str] = mapped_column(choice("chk_links_relation", *RELATION_TYPE), default="aligned")

    initiative: Mapped[Initiative] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None]
    action_type: Mapped[str] = mapped_column(String(40))
    actor_username: Mapped[str] = mapped_column(String(64), default="system", server_default="system")
    old_value: Mapped[str | None] = mapped_column(String(255))
    new_value: Mapped[str | None] = mapped_column(String(255))
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=local_now())
