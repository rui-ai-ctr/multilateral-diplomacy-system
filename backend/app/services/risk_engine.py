"""风险巡检：MySQL 调用存储过程，SQLite 演示库执行等价步骤。"""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import fetch_one

COUNTS_SQL = """
SELECT COUNT(*) AS total_scanned,
       COALESCE(SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END), 0)    AS red_count,
       COALESCE(SUM(CASE WHEN risk_level = 'yellow' THEN 1 ELSE 0 END), 0) AS yellow_count,
       COALESCE(SUM(CASE WHEN risk_level = 'green' THEN 1 ELSE 0 END), 0)  AS green_count
FROM v_action_risk_overview
"""


def run_risk_scan(db: Session, actor: str) -> dict:
    if get_settings().is_sqlite:
        result = {"engine": "SQLite 等价实现", **scan_sqlite(db, actor)}
    else:
        row = fetch_one(db, "CALL sp_refresh_action_risks(:actor)", actor=actor)
        result = {"engine": "MySQL 存储过程 sp_refresh_action_risks", **row}
    db.commit()
    return result


def scan_sqlite(db: Session, actor: str) -> dict:
    closed = db.execute(text("""
        UPDATE risk_alerts SET handled_at = NOW(), handle_note = '巡检时风险级别已变化，系统自动解除'
        WHERE handled_at IS NULL
          AND risk_level <> (SELECT v.risk_level FROM v_action_risk_overview v WHERE v.action_id = risk_alerts.action_id)
    """)).rowcount
    created = db.execute(text("""
        INSERT INTO risk_alerts (action_id, risk_level, reason)
        SELECT v.action_id, v.risk_level,
               CASE WHEN v.days_remaining < 0
                    THEN CONCAT('已逾期 ', -v.days_remaining, ' 天，进度 ', v.progress_pct, '%')
                    ELSE CONCAT('距截止 ', v.days_remaining, ' 天，进度仅 ', v.progress_pct, '%') END
        FROM v_action_risk_overview v
        WHERE v.risk_level IN ('red', 'yellow')
          AND NOT EXISTS (SELECT 1 FROM risk_alerts r
                          WHERE r.action_id = v.action_id
                            AND (r.handled_at IS NULL
                                 OR (r.risk_level = v.risk_level AND r.handled_by IS NOT NULL
                                     AND r.handled_at > datetime('now', 'localtime', '-7 days'))))
    """)).rowcount
    counts = fetch_one(db, COUNTS_SQL)
    db.execute(
        text("INSERT INTO audit_logs (entity_type, action_type, actor_username, new_value, detail) "
             "VALUES ('risk_scan', 'RISK_SCAN', :actor, :summary, :detail)"),
        {
            "actor": actor,
            "summary": f"red={counts['red_count']}, yellow={counts['yellow_count']}, green={counts['green_count']}",
            "detail": f"风险巡检：共 {counts['total_scanned']} 项行动，新增预警 {created} 条，自动解除 {closed} 条",
        },
    )
    return {**counts, "new_alerts": created, "closed_alerts": closed}
