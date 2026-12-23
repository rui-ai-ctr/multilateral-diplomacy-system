"""未配置 MySQL 时，用 db/ 目录下的同一套脚本生成 SQLite 演示库。

表结构来自 ORM，视图直接取自 init.sql，数据来自 seed.sql；触发器语法不同，在此给出等价写法。
"""
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import PROJECT_DIR
from app.core.database import Base, SessionLocal, engine
from app.models import entities  # noqa: F401  注册全部实体
from app.services.risk_engine import scan_sqlite

DB_DIR = PROJECT_DIR / "db"

VENUE_CONFLICT = """
SELECT RAISE(ABORT, '该地点在此时段已有其他活动，请调整时间或地点')
WHERE NEW.status <> 'cancelled' AND EXISTS (
    SELECT 1 FROM conference_activities x
    WHERE x.id <> COALESCE(NEW.id, -1) AND x.conference_id = NEW.conference_id AND x.venue = NEW.venue
      AND x.status <> 'cancelled' AND x.start_time < NEW.end_time AND NEW.start_time < x.end_time);
"""
DOC_DATE = """
SELECT RAISE(ABORT, '成果文件通过日期不能早于会议开始日期')
WHERE NEW.adopted_date < (SELECT c.start_date FROM agendas a JOIN conferences c ON c.id = a.conference_id WHERE a.id = NEW.agenda_id);
"""
TRIGGERS = {
    "trg_action_after_insert AFTER INSERT ON action_items": """
        INSERT INTO audit_logs (entity_type, entity_id, action_type, actor_username, new_value, detail)
        VALUES ('action_item', NEW.id, 'CREATE',
                COALESCE((SELECT username FROM users WHERE id = NEW.updated_by), 'system'),
                NEW.code, '新增落实行动：' || NEW.title);""",
    "trg_action_after_update AFTER UPDATE ON action_items "
    "WHEN OLD.progress_pct <> NEW.progress_pct OR OLD.due_date <> NEW.due_date": """
        INSERT INTO audit_logs (entity_type, entity_id, action_type, actor_username, old_value, new_value, detail)
        VALUES ('action_item', NEW.id, 'UPDATE_PROGRESS',
                COALESCE((SELECT username FROM users WHERE id = NEW.updated_by), 'system'),
                'progress=' || OLD.progress_pct || '%, due=' || OLD.due_date || ', risk=' || fn_risk_level(OLD.progress_pct, OLD.due_date, CURDATE()),
                'progress=' || NEW.progress_pct || '%, due=' || NEW.due_date || ', risk=' || fn_risk_level(NEW.progress_pct, NEW.due_date, CURDATE()),
                '行动 [' || NEW.code || '] ' || NEW.title || '：进度 ' || OLD.progress_pct || '% → ' || NEW.progress_pct || '%'
                || CASE WHEN COALESCE(NEW.progress_note, '') = '' THEN '' ELSE '；' || NEW.progress_note END);
        UPDATE risk_alerts SET handled_at = NOW(), handle_note = '风险已转绿灯，系统自动解除'
        WHERE action_id = NEW.id AND handled_at IS NULL
          AND fn_risk_level(NEW.progress_pct, NEW.due_date, CURDATE()) = 'green';""",
    "trg_activity_before_insert BEFORE INSERT ON conference_activities": VENUE_CONFLICT,
    "trg_activity_before_update BEFORE UPDATE ON conference_activities": VENUE_CONFLICT,
    "trg_activity_country_before_insert BEFORE INSERT ON activity_countries": """
        SELECT RAISE(ABORT, '活动参与国必须是该会议的参会国')
        WHERE NOT EXISTS (
            SELECT 1 FROM conference_activities x JOIN conference_participants p ON p.conference_id = x.conference_id
            WHERE x.id = NEW.activity_id AND p.country_id = NEW.country_id);""",
    "trg_doc_before_insert BEFORE INSERT ON outcome_docs": DOC_DATE,
    "trg_doc_before_update BEFORE UPDATE ON outcome_docs": DOC_DATE,
    "trg_audit_before_update BEFORE UPDATE ON audit_logs": "SELECT RAISE(ABORT, '审计日志不允许修改');",
    "trg_audit_before_delete BEFORE DELETE ON audit_logs": "SELECT RAISE(ABORT, '审计日志不允许删除');",
}


def _strip_comments(sql: str) -> str:
    return "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))


def _views() -> list[str]:
    sql = _strip_comments((DB_DIR / "init.sql").read_text(encoding="utf-8"))
    found = re.findall(r"CREATE OR REPLACE (VIEW .*?);\n", sql, re.S)
    return ["CREATE " + view.replace(" COLLATE utf8mb4_unicode_ci", "") for view in found]


def _load_seed(db: Session) -> None:
    sql = _strip_comments((DB_DIR / "seed.sql").read_text(encoding="utf-8"))
    connection = db.connection()
    for statement in re.split(r";\s*\n", sql):
        statement = statement.strip().rstrip(";")
        if not statement or statement.startswith(("SET NAMES", "USE ")):
            continue
        if statement.startswith("CALL sp_refresh_action_risks"):
            scan_sqlite(db, "system")
        else:
            connection.exec_driver_sql(statement.replace("CURRENT_TIMESTAMP", "NOW()"))


def ensure_sqlite_ready() -> None:
    """库为空时一次性建表、建视图、建触发器并导入数据；已有数据则直接使用。"""
    with engine.begin() as connection:
        if connection.scalar(text("SELECT COUNT(*) FROM sqlite_master WHERE name = 'v_initiative_progress'")):
            return
        Base.metadata.create_all(connection)
        for head, body in TRIGGERS.items():
            connection.exec_driver_sql(f"CREATE TRIGGER {head} BEGIN {body} END")
        for view in _views():
            connection.exec_driver_sql(view)
    with SessionLocal() as db:
        _load_seed(db)
        db.commit()
