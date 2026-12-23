"""数据库连接。SQLite 演示库会补齐 MySQL 同名函数，使两种数据库共用同一套视图与查询。"""
from collections.abc import Generator
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings
from app.core.risk_rules import action_status, risk_level

settings = get_settings()

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.is_sqlite else {},
    pool_pre_ping=True,
)


def _to_date(value: Any) -> date:
    return date.fromisoformat(str(value)[:10])


if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _prepare_sqlite(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys = ON")
        functions = {
            ("CURDATE", 0): lambda: date.today().isoformat(),
            ("NOW", 0): lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ("YEAR", 1): lambda d: None if d is None else _to_date(d).year,
            ("DATEDIFF", 2): lambda a, b: (_to_date(a) - _to_date(b)).days,
            ("LEAST", 2): lambda a, b: None if a is None or b is None else min(a, b),
            ("CONCAT", -1): lambda *parts: None if None in parts else "".join(map(str, parts)),
            ("fn_action_status", 3): lambda p, due, today: action_status(p, _to_date(due), _to_date(today)),
            ("fn_risk_level", 3): lambda p, due, today: risk_level(p, _to_date(due), _to_date(today)),
        }
        for (name, argc), func in functions.items():
            connection.create_function(name, argc, func)


SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() and value.as_tuple().exponent >= 0 else float(value)
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return value


def fetch_all(db: Session, sql: str, **params: Any) -> list[dict[str, Any]]:
    """执行 SQL 并返回可直接序列化的字典列表。参数一律走绑定变量。"""
    return [{k: _plain(v) for k, v in row.items()} for row in db.execute(text(sql), params).mappings()]


def fetch_one(db: Session, sql: str, **params: Any) -> dict[str, Any] | None:
    rows = fetch_all(db, sql, **params)
    return rows[0] if rows else None
