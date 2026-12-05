from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import ActionItem, AuditLog, Conference, ConferenceParticipant, Country, Mechanism, OutcomeDoc, User
from app.schemas.diplomacy import ConferenceCreate, ConferenceOut, ConferenceUpdate, MechanismOut
from app.services.excel_import import generate_conference_excel_template, import_conferences_from_excel

router = APIRouter(prefix="/api/conferences", tags=["国际会议与机制台账"])


def _serialize_conference(c: Conference) -> ConferenceOut:
    actions = c.action_items or []
    avg_pct = round(sum(a.progress_pct for a in actions) / len(actions), 1) if actions else 0.0
    return ConferenceOut(
        id=c.id,
        mechanism_id=c.mechanism_id,
        mechanism_code=c.mechanism.code if c.mechanism else "",
        mechanism_name=c.mechanism.name if c.mechanism else "",
        code=c.code,
        title=c.title,
        theme=c.theme or "",
        host_country_id=c.host_country_id,
        host_country_name=c.host_country.name_zh if c.host_country else "",
        host_city=c.host_city,
        start_date=c.start_date,
        end_date=c.end_date,
        year=c.year,
        status=c.status,
        level=c.level,
        summary=c.summary,
        agenda_count=len(c.agendas or []),
        doc_count=len(c.outcome_docs or []),
        action_count=len(actions),
        avg_progress_pct=avg_pct,
    )


@router.get("/mechanisms", response_model=list[MechanismOut])
def list_mechanisms(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(Mechanism).order_by(Mechanism.id.asc()).all()


@router.get("", response_model=list[ConferenceOut])
def list_conferences(
    mechanism_id: int | None = Query(default=None),
    year: int | None = Query(default=None),
    keyword: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = (
        db.query(Conference)
        .options(
            joinedload(Conference.mechanism),
            joinedload(Conference.host_country),
            joinedload(Conference.agendas),
            joinedload(Conference.outcome_docs),
            joinedload(Conference.action_items),
        )
    )
    if mechanism_id:
        q = q.filter(Conference.mechanism_id == mechanism_id)
    if year:
        q = q.filter(Conference.year == year)
    if keyword:
        like = f"%{keyword.strip()}%"
        q = q.filter(
            Conference.title.ilike(like)
            | Conference.code.ilike(like)
            | Conference.host_city.ilike(like)
            | Conference.theme.ilike(like)
        )
    confs = q.order_by(Conference.year.desc(), Conference.start_date.desc()).all()
    return [_serialize_conference(c) for c in confs]


@router.post("", response_model=ConferenceOut, status_code=201)
def create_conference(
    payload: ConferenceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    if db.query(Conference).filter(Conference.code == payload.code).first():
        raise HTTPException(status_code=400, detail=f"会议编号 {payload.code} 已存在。")
    conf = Conference(**payload.model_dump())
    db.add(conf)
    db.flush()
    db.add(
        AuditLog(
            entity_type="conference",
            entity_id=conf.id,
            action_type="CREATE",
            actor_username=current_user.username,
            new_value=conf.code,
            detail=f"新增国际会议：{conf.title} ({conf.code})",
        )
    )
    db.commit()
    db.refresh(conf)
    return _serialize_conference(conf)


@router.get("/{conference_id}/trace")
def get_conference_trace(
    conference_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """四级树状全链路溯源：会议 -> 议题 -> 成果文件 -> 落实行动 + 关联审计时间轴。"""
    conf = (
        db.query(Conference)
        .options(
            joinedload(Conference.mechanism),
            joinedload(Conference.host_country),
            joinedload(Conference.participants).joinedload(ConferenceParticipant.country),
            joinedload(Conference.agendas),
            joinedload(Conference.outcome_docs).joinedload(OutcomeDoc.action_items),
            joinedload(Conference.action_items),
        )
        .filter(Conference.id == conference_id)
        .first()
    )
    if not conf:
        raise HTTPException(status_code=404, detail="会议不存在。")

    docs_by_agenda: dict[int | None, list[OutcomeDoc]] = {}
    for d in conf.outcome_docs:
        docs_by_agenda.setdefault(d.agenda_id, []).append(d)

    agenda_nodes = []
    for ag in conf.agendas:
        doc_nodes = []
        for d in docs_by_agenda.get(ag.id, []):
            doc_nodes.append(
                {
                    "id": d.id,
                    "doc_no": d.doc_no,
                    "title": d.title,
                    "doc_type": d.doc_type,
                    "adopted_date": str(d.adopted_date),
                    "binding_level": d.binding_level,
                    "summary": d.summary,
                    "actions": [
                        {
                            "id": a.id,
                            "code": a.code,
                            "title": a.title,
                            "lead_agency": a.lead_agency,
                            "due_date": str(a.due_date),
                            "progress_pct": a.progress_pct,
                            "status": a.status,
                            "risk_level": a.risk_level,
                            "last_updated_by": a.last_updated_by,
                        }
                        for a in d.action_items
                    ],
                }
            )
        agenda_nodes.append(
            {
                "id": ag.id,
                "code": ag.code,
                "title": ag.title,
                "domain": ag.domain,
                "priority": ag.priority,
                "description": ag.description,
                "outcome_docs": doc_nodes,
            }
        )

    # 未关联特定议题的兜底成果
    orphan_docs = docs_by_agenda.get(None, [])
    if orphan_docs:
        agenda_nodes.append(
            {
                "id": 0,
                "code": "AG-GENERAL",
                "title": "综合成果与通用议程",
                "domain": "综合治理",
                "priority": "medium",
                "description": "未绑定单一议题的综合性宣言或行动计划。",
                "outcome_docs": [
                    {
                        "id": d.id,
                        "doc_no": d.doc_no,
                        "title": d.title,
                        "doc_type": d.doc_type,
                        "adopted_date": str(d.adopted_date),
                        "binding_level": d.binding_level,
                        "summary": d.summary,
                        "actions": [
                            {
                                "id": a.id,
                                "code": a.code,
                                "title": a.title,
                                "lead_agency": a.lead_agency,
                                "due_date": str(a.due_date),
                                "progress_pct": a.progress_pct,
                                "status": a.status,
                                "risk_level": a.risk_level,
                                "last_updated_by": a.last_updated_by,
                            }
                            for a in d.action_items
                        ],
                    }
                    for d in orphan_docs
                ],
            }
        )

    action_ids = [a.id for a in conf.action_items]
    logs_q = db.query(AuditLog).filter(
        ((AuditLog.entity_type == "conference") & (AuditLog.entity_id == conf.id))
        | ((AuditLog.entity_type == "action_item") & (AuditLog.entity_id.in_(action_ids or [-1])))
    )
    audit_logs = logs_q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(30).all()

    return {
        "conference": _serialize_conference(conf),
        "participants": [
            {
                "country_id": p.country_id,
                "name_zh": p.country.name_zh if p.country else "",
                "iso_code": p.country.iso_code if p.country else "",
                "role_type": p.role_type,
                "delegation_level": p.delegation_level,
            }
            for p in conf.participants
        ],
        "agendas": agenda_nodes,
        "audit_timeline": [
            {
                "id": l.id,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "action_type": l.action_type,
                "actor_username": l.actor_username,
                "old_value": l.old_value,
                "new_value": l.new_value,
                "detail": l.detail,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in audit_logs
        ],
    }


@router.put("/{conference_id}", response_model=ConferenceOut)
def update_conference(
    conference_id: int,
    payload: ConferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    conf = db.query(Conference).filter(Conference.id == conference_id).first()
    if not conf:
        raise HTTPException(status_code=404, detail="会议不存在。")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(conf, k, v)
    db.add(
        AuditLog(
            entity_type="conference",
            entity_id=conf.id,
            action_type="UPDATE",
            actor_username=current_user.username,
            new_value=conf.status,
            detail=f"更新会议信息：{conf.title}",
        )
    )
    db.commit()
    db.refresh(conf)
    return _serialize_conference(conf)


@router.delete("/{conference_id}")
def delete_conference(
    conference_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    conf = db.query(Conference).filter(Conference.id == conference_id).first()
    if not conf:
        raise HTTPException(status_code=404, detail="会议不存在。")
    title = conf.title
    db.delete(conf)
    db.add(
        AuditLog(
            entity_type="conference",
            entity_id=conference_id,
            action_type="DELETE",
            actor_username=current_user.username,
            detail=f"删除国际会议：{title}",
        )
    )
    db.commit()
    return {"message": "已删除", "id": conference_id}


@router.get("/import/template")
def download_import_template(_user: User = Depends(get_current_user)):
    buf = generate_conference_excel_template()
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=conference_import_template.xlsx"},
    )


@router.post("/import/excel")
async def import_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件。")
    raw = await file.read()
    return import_conferences_from_excel(db, raw, current_user.username)
