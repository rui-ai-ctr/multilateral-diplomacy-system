from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import fetch_all, get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import ActionItem, OutcomeDoc, User
from app.schemas.diplomacy import ActionItemCreate, ActionItemOut, ActionItemUpdate, ActionProgressUpdate
from app.services.crud import get_or_404, log, organization_id

router = APIRouter(prefix="/api/actions", tags=["落实行动"])
editor = require_roles("admin", "diplomat")

# 行动清单统一来自视图 v_action_risk_overview，状态与风险灯按当天日期实时计算
LIST_SQL = """
SELECT action_id AS id, action_code AS code, action_title AS title, lead_agency, due_date, days_remaining, progress_pct,
       status, risk_level, last_updated_by, updated_at, conference_id, conference_title, mechanism_code,
       outcome_doc_title, domain
FROM v_action_risk_overview
WHERE (:conference_id IS NULL OR conference_id = :conference_id)
  AND (:risk_level IS NULL OR risk_level = :risk_level)
  AND (:status IS NULL OR status = :status)
ORDER BY due_date, id
"""


@router.get("", dependencies=[Depends(get_current_user)])
def list_actions(conference_id: int | None = None, risk_level: str | None = None, status: str | None = None,
                 db: Session = Depends(get_db)):
    return fetch_all(db, LIST_SQL, conference_id=conference_id, risk_level=risk_level, status=status)


@router.post("", response_model=ActionItemOut, status_code=201)
def create_action(payload: ActionItemCreate, db: Session = Depends(get_db), user: User = Depends(editor)):
    get_or_404(db, OutcomeDoc, payload.outcome_doc_id, "成果文件")
    action = ActionItem(
        **payload.model_dump(exclude={"lead_agency"}), lead_org_id=organization_id(db, payload.lead_agency), updated_by=user.id
    )
    db.add(action)  # 审计日志由触发器 trg_action_after_insert 写入
    db.commit()
    return action


@router.put("/{action_id}", response_model=ActionItemOut)
def update_action(action_id: int, payload: ActionItemUpdate, db: Session = Depends(get_db), user: User = Depends(editor)):
    action = get_or_404(db, ActionItem, action_id, "落实行动")
    for key, value in payload.model_dump(exclude={"lead_agency"}).items():
        setattr(action, key, value)
    action.lead_org_id = organization_id(db, payload.lead_agency)
    action.progress_note = None
    action.updated_by = user.id
    db.commit()
    db.refresh(action)
    return action


@router.patch("/{action_id}/progress", response_model=ActionItemOut)
def update_progress(action_id: int, payload: ActionProgressUpdate, db: Session = Depends(get_db), user: User = Depends(editor)):
    """只更新进度；留痕与预警解除由触发器 trg_action_after_update 完成。"""
    action = get_or_404(db, ActionItem, action_id, "落实行动")
    action.progress_pct = payload.progress_pct
    action.progress_note = payload.note
    action.updated_by = user.id
    db.commit()
    db.refresh(action)
    return action


@router.delete("/{action_id}")
def delete_action(action_id: int, db: Session = Depends(get_db), user: User = Depends(editor)):
    action = get_or_404(db, ActionItem, action_id, "落实行动")
    conference_id = action.outcome_doc.agenda.conference_id
    log(db, user, "conference", conference_id, "DELETE_ACTION", f"删除落实行动：{action.title}", old=action.code)
    db.delete(action)
    db.commit()
    return {"id": action_id}
