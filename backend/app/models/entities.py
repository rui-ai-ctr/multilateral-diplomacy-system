from datetime import date, datetime
from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="analyst")
    department: Mapped[str] = mapped_column(String(120), default="多边外交司")
    is_active: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Mechanism(Base):
    __tablename__ = "mechanisms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    founded_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    headquarters: Mapped[str | None] = mapped_column(String(120), default="轮值主席国")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    conferences: Mapped[list["Conference"]] = relationship("Conference", back_populates="mechanism")


class Country(Base):
    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    iso_code: Mapped[str] = mapped_column(String(3), unique=True, nullable=False)
    name_zh: Mapped[str] = mapped_column(String(80), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    map_name: Mapped[str] = mapped_column(String(100), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    longitude: Mapped[float] = mapped_column(Numeric(9, 4), nullable=False)
    latitude: Mapped[float] = mapped_column(Numeric(9, 4), nullable=False)
    is_g20: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_brics: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_un_p5: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Conference(Base):
    __tablename__ = "conferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mechanism_id: Mapped[int] = mapped_column(ForeignKey("mechanisms.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    theme: Mapped[str] = mapped_column(String(255), default="")
    host_country_id: Mapped[int] = mapped_column(ForeignKey("countries.id"), nullable=False)
    host_city: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="concluded", nullable=False)
    level: Mapped[str] = mapped_column(String(24), default="summit", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    mechanism: Mapped["Mechanism"] = relationship("Mechanism", back_populates="conferences")
    host_country: Mapped["Country"] = relationship("Country", foreign_keys=[host_country_id])
    participants: Mapped[list["ConferenceParticipant"]] = relationship(
        "ConferenceParticipant", back_populates="conference", cascade="all, delete-orphan"
    )
    agendas: Mapped[list["Agenda"]] = relationship(
        "Agenda", back_populates="conference", cascade="all, delete-orphan"
    )
    outcome_docs: Mapped[list["OutcomeDoc"]] = relationship(
        "OutcomeDoc", back_populates="conference", cascade="all, delete-orphan"
    )
    action_items: Mapped[list["ActionItem"]] = relationship(
        "ActionItem", back_populates="conference", cascade="all, delete-orphan"
    )


class ConferenceParticipant(Base):
    __tablename__ = "conference_participants"
    __table_args__ = (UniqueConstraint("conference_id", "country_id", name="uk_conf_country"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"), nullable=False)
    country_id: Mapped[int] = mapped_column(ForeignKey("countries.id", ondelete="CASCADE"), nullable=False)
    role_type: Mapped[str] = mapped_column(String(24), default="member", nullable=False)
    delegation_level: Mapped[str] = mapped_column(String(64), default="国家元首/政府首脑")

    conference: Mapped["Conference"] = relationship("Conference", back_populates="participants")
    country: Mapped["Country"] = relationship("Country")


class Agenda(Base):
    __tablename__ = "agendas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="high", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    conference: Mapped["Conference"] = relationship("Conference", back_populates="agendas")
    outcome_docs: Mapped[list["OutcomeDoc"]] = relationship("OutcomeDoc", back_populates="agenda")


class OutcomeDoc(Base):
    __tablename__ = "outcome_docs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"), nullable=False)
    agenda_id: Mapped[int | None] = mapped_column(ForeignKey("agendas.id", ondelete="SET NULL"), nullable=True)
    doc_no: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(24), default="declaration", nullable=False)
    adopted_date: Mapped[date] = mapped_column(Date, nullable=False)
    binding_level: Mapped[str] = mapped_column(String(24), default="politically_binding", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    conference: Mapped["Conference"] = relationship("Conference", back_populates="outcome_docs")
    agenda: Mapped["Agenda | None"] = relationship("Agenda", back_populates="outcome_docs")
    action_items: Mapped[list["ActionItem"]] = relationship(
        "ActionItem", back_populates="outcome_doc", cascade="all, delete-orphan"
    )


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conference_id: Mapped[int] = mapped_column(ForeignKey("conferences.id", ondelete="CASCADE"), nullable=False)
    outcome_doc_id: Mapped[int] = mapped_column(ForeignKey("outcome_docs.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    lead_agency: Mapped[str] = mapped_column(String(120), nullable=False)
    target_country_id: Mapped[int | None] = mapped_column(ForeignKey("countries.id", ondelete="SET NULL"), nullable=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="in_progress", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), default="green", nullable=False)
    last_updated_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    conference: Mapped["Conference"] = relationship("Conference", back_populates="action_items")
    outcome_doc: Mapped["OutcomeDoc"] = relationship("OutcomeDoc", back_populates="action_items")
    target_country: Mapped["Country | None"] = relationship("Country")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_username: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    old_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    new_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
