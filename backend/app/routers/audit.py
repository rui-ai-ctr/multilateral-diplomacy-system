from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import ActionItem, AuditLog, Conference, User
from app.schemas.diplomacy import AuditLogOut
from app.services.risk_engine import run_risk_scan

router = APIRouter(prefix="/api/audit", tags=["红黄绿灯风险中心与审计日志"])


@router.get("/logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    action_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(AuditLog)
    if action_type:
        q = q.filter(AuditLog.action_type == action_type)
    return q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()


@router.get("/risks")
def get_risk_center_overview(
    risk_level: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(ActionItem).options(
        joinedload(ActionItem.conference).joinedload(Conference.mechanism),
        joinedload(ActionItem.outcome_doc),
    )
    all_items = q.order_by(ActionItem.due_date.asc()).all()
    today = date.today()

    summary = {
        "total": len(all_items),
        "red": sum(1 for a in all_items if a.risk_level == "red"),
        "yellow": sum(1 for a in all_items if a.risk_level == "yellow"),
        "green": sum(1 for a in all_items if a.risk_level == "green"),
        "completed": sum(1 for a in all_items if a.status == "completed"),
        "delayed": sum(1 for a in all_items if a.status == "delayed"),
    }

    filtered = [a for a in all_items if not risk_level or a.risk_level == risk_level]
    return {
        "summary": summary,
        "items": [
            {
                "id": a.id,
                "code": a.code,
                "title": a.title,
                "lead_agency": a.lead_agency,
                "due_date": str(a.due_date),
                "days_remaining": (a.due_date - today).days,
                "progress_pct": a.progress_pct,
                "status": a.status,
                "risk_level": a.risk_level,
                "last_updated_by": a.last_updated_by,
                "conference_id": a.conference_id,
                "conference_title": a.conference.title if a.conference else "",
                "mechanism_code": a.conference.mechanism.code if a.conference and a.conference.mechanism else "",
                "outcome_doc_title": a.outcome_doc.title if a.outcome_doc else "",
            }
            for a in filtered
        ],
    }


@router.post("/risk-scan")
def trigger_risk_scan(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    """一键触发风险巡检存储过程 (sp_refresh_action_risks)。"""
    return run_risk_scan(db, current_user.username)
