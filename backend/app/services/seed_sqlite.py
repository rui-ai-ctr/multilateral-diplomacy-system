"""无 Docker 本地演示模式下，从 db/seed.sql 自动初始化 SQLite 数据。"""
import re
from pathlib import Path
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import Base, engine
from app.models.entities import Conference


def bootstrap_sqlite_if_empty(db: Session) -> None:
    Base.metadata.create_all(bind=engine)
    if db.query(Conference).count() > 0:
        return

    seed_path = Path(__file__).resolve().parents[3] / "db" / "seed.sql"
    if not seed_path.exists():
        return

    raw_sql = seed_path.read_text(encoding="utf-8")
    # 剥离注释与 MySQL 专有 SET / USE 语句，逐条执行 INSERT
    cleaned_lines = []
    for line in raw_sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        if stripped.upper().startswith(("SET ", "USE ")):
            continue
        cleaned_lines.append(line)

    sql_body = "\n".join(cleaned_lines)
    statements = [s.strip() for s in sql_body.split(";\n") if s.strip()]
    conn = db.connection()
    for stmt in statements:
        stmt_clean = stmt.rstrip(";").strip()
        if not stmt_clean:
            continue
        # 仅执行 INSERT 语句
        if re.match(r"^INSERT\s+INTO", stmt_clean, re.IGNORECASE):
            conn.execute(text(stmt_clean))
    db.commit()
