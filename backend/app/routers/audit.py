"""风险预警与审计日志。"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import fetch_all, fetch_one, get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import RiskAlert, User
from app.routers.actions import LIST_SQL
from app.schemas.diplomacy import AlertHandle
from app.services.crud import get_or_404, log
from app.services.risk_engine import run_risk_scan

router = APIRouter(prefix="/api/audit", tags=["风险与审计"])
editor = require_roles("admin", "diplomat")

RISK_SUMMARY_SQL = """
SELECT COUNT(*) AS total,
       COALESCE(SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END), 0)      AS red,
       COALESCE(SUM(CASE WHEN risk_level = 'yellow' THEN 1 ELSE 0 END), 0)   AS yellow,
       COALESCE(SUM(CASE WHEN risk_level = 'green' THEN 1 ELSE 0 END), 0)    AS green,
       COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0)    AS completed,
       COALESCE(SUM(CASE WHEN status = 'delayed' THEN 1 ELSE 0 END), 0)      AS `delayed`
FROM v_action_risk_overview
"""

ALERTS_SQL = """
SELECT r.id, r.action_id, r.risk_level, r.reason, r.created_at, r.handled_at, r.handle_note,
       u.full_name AS handled_by, v.action_title, v.lead_agency, v.due_date, v.progress_pct,
       v.conference_id, v.conference_title, v.mechanism_code
FROM risk_alerts r
JOIN v_action_risk_overview v ON v.action_id = r.action_id
LEFT JOIN users u ON u.id = r.handled_by
ORDER BY CASE WHEN r.handled_at IS NULL THEN 0 ELSE 1 END, CASE r.risk_level WHEN 'red' THEN 0 ELSE 1 END, v.due_date, r.id
"""


@router.get("/logs", dependencies=[Depends(get_current_user)])
def list_audit_logs(limit: int = Query(default=50, ge=1, le=200), action_type: str | None = None, db: Session = Depends(get_db)):
    return fetch_all(db, """
        SELECT id, entity_type, entity_id, action_type, actor_username, old_value, new_value, detail, created_at
        FROM audit_logs WHERE (:action_type IS NULL OR action_type = :action_type)
        ORDER BY id DESC LIMIT :limit""", action_type=action_type, limit=limit)


@router.get("/risks", dependencies=[Depends(get_current_user)])
def get_risk_overview(risk_level: str | None = None, db: Session = Depends(get_db)):
    return {
        "summary": fetch_one(db, RISK_SUMMARY_SQL),
        "items": fetch_all(db, LIST_SQL, conference_id=None, risk_level=risk_level, status=None),
    }


@router.post("/risk-scan")
def trigger_risk_scan(db: Session = Depends(get_db), user: User = Depends(editor)):
    return run_risk_scan(db, user.username)


@router.get("/alerts", dependencies=[Depends(get_current_user)])
def list_alerts(db: Session = Depends(get_db)):
    return fetch_all(db, ALERTS_SQL)


@router.post("/alerts/{alert_id}/handle")
def handle_alert(alert_id: int, payload: AlertHandle, db: Session = Depends(get_db), user: User = Depends(editor)):
    alert = get_or_404(db, RiskAlert, alert_id, "预警")
    if alert.handled_at:
        raise HTTPException(status_code=409, detail="该预警已处置")
    alert.handled_at = datetime.now()
    alert.handled_by = user.id
    alert.handle_note = payload.note
    log(db, user, "action_item", alert.action_id, "HANDLE_ALERT", f"处置预警：{payload.note}", old=alert.reason)
    db.commit()
    return {"id": alert.id}
