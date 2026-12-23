from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, and_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import fetch_all, fetch_one, get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import (
    ActionItem, Agenda, AuditLog, Conference, ConferenceParticipant, Country, Mechanism, OutcomeDoc, OutcomeInitiative, User,
)
from app.schemas.diplomacy import ConferenceCreate, ConferenceUpdate, MechanismOut, ParticipantIn
from app.services.crud import get_or_404, log
from app.services.excel_import import generate_conference_excel_template, import_conferences_from_excel

router = APIRouter(prefix="/api/conferences", tags=["国际会议"])
editor = require_roles("admin", "diplomat")

LEDGER_SQL = """
SELECT c.id, c.mechanism_id, m.code AS mechanism_code, m.name AS mechanism_name, c.code, c.title, c.theme,
       c.host_country_id, co.name_zh AS host_country_name, c.host_city, c.start_date, c.end_date,
       s.conference_year AS year, c.status, c.level, c.summary,
       s.participant_count, s.agenda_count, s.doc_count, s.action_count, s.avg_progress_pct
FROM conferences c
JOIN mechanisms m           ON m.id = c.mechanism_id
JOIN countries co           ON co.id = c.host_country_id
JOIN v_conference_summary s ON s.conference_id = c.id
"""


def ledger_row(db: Session, conference_id: int) -> dict:
    return fetch_one(db, LEDGER_SQL + " WHERE c.id = :id", id=conference_id)


@router.get("/mechanisms", response_model=list[MechanismOut], dependencies=[Depends(get_current_user)])
def list_mechanisms(db: Session = Depends(get_db)):
    return db.scalars(select(Mechanism).order_by(Mechanism.id)).all()


@router.get("", dependencies=[Depends(get_current_user)])
def list_conferences(mechanism_id: int | None = None, year: int | None = None, keyword: str | None = None,
                     db: Session = Depends(get_db)):
    """按机制、年份、关键词查询台账。年份用日期范围比较，可以利用 start_date 索引。"""
    conditions, params = [], {}
    if mechanism_id:
        conditions.append("c.mechanism_id = :mechanism_id")
        params["mechanism_id"] = mechanism_id
    if year:
        conditions.append("c.start_date BETWEEN :year_start AND :year_end")
        params |= {"year_start": date(year, 1, 1).isoformat(), "year_end": date(year, 12, 31).isoformat()}
    if keyword and keyword.strip():
        conditions.append("(c.title LIKE :kw OR c.code LIKE :kw OR c.host_city LIKE :kw OR c.theme LIKE :kw OR co.name_zh LIKE :kw)")
        params["kw"] = f"%{keyword.strip()}%"
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    return fetch_all(db, f"{LEDGER_SQL}{where} ORDER BY c.start_date DESC, c.id DESC", **params)


@router.post("", status_code=201)
def create_conference(payload: ConferenceCreate, db: Session = Depends(get_db), user: User = Depends(editor)):
    conference = Conference(**payload.model_dump())
    # 东道国同时登记为参会国，两步在同一事务内完成
    conference.participants = [ConferenceParticipant(country_id=payload.host_country_id)]
    db.add(conference)
    db.flush()
    log(db, user, "conference", conference.id, "CREATE", f"新增会议：{conference.title}", new=conference.code)
    db.commit()
    return ledger_row(db, conference.id)


@router.get("/import/template", dependencies=[Depends(get_current_user)])
def download_import_template():
    return StreamingResponse(
        generate_conference_excel_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=conference_import_template.xlsx"},
    )


@router.post("/import/excel")
async def import_excel(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(editor)):
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")
    return import_conferences_from_excel(db, await file.read(), user)


@router.put("/{conference_id}")
def update_conference(conference_id: int, payload: ConferenceUpdate, db: Session = Depends(get_db), user: User = Depends(editor)):
    conference = get_or_404(db, Conference, conference_id, "会议")
    old_status = conference.status
    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(conference, key, value)
    if conference.end_date < conference.start_date:
        raise HTTPException(status_code=422, detail="结束日期不能早于开始日期")
    log(db, user, "conference", conference.id, "UPDATE", f"更新会议信息：{conference.title}", old=old_status, new=conference.status)
    db.commit()
    return ledger_row(db, conference_id)


@router.delete("/{conference_id}")
def delete_conference(conference_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("admin"))):
    """删除会议，下级议题、成果、行动、活动由外键级联删除。"""
    conference = get_or_404(db, Conference, conference_id, "会议")
    log(db, user, "conference", conference_id, "DELETE", f"删除会议：{conference.title}", old=conference.code)
    db.delete(conference)
    db.commit()
    return {"id": conference_id}


# ---------- 参会国 ----------
@router.post("/{conference_id}/participants", status_code=201)
def add_participant(conference_id: int, payload: ParticipantIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    conference = get_or_404(db, Conference, conference_id, "会议")
    country = get_or_404(db, Country, payload.country_id, "国家")
    db.add(ConferenceParticipant(conference_id=conference.id, **payload.model_dump()))
    log(db, user, "conference", conference.id, "ADD_PARTICIPANT", f"新增参会国：{country.name_zh}（{payload.delegation_level}）", new=country.iso_code)
    db.commit()
    return {"country_id": country.id}


@router.delete("/{conference_id}/participants/{country_id}")
def remove_participant(conference_id: int, country_id: int, db: Session = Depends(get_db), user: User = Depends(editor)):
    conference = get_or_404(db, Conference, conference_id, "会议")
    if conference.host_country_id == country_id:
        raise HTTPException(status_code=409, detail="东道国不能移出参会名单")
    participant = get_or_404(db, ConferenceParticipant, (conference_id, country_id), "参会国")
    busy = fetch_one(db, """
        SELECT a.title FROM conference_activities a JOIN activity_countries x ON x.activity_id = a.id
        WHERE a.conference_id = :conference_id AND x.country_id = :country_id LIMIT 1""",
        conference_id=conference_id, country_id=country_id)
    if busy:
        raise HTTPException(status_code=409, detail=f"该国仍参加活动“{busy['title']}”，请先调整活动")
    log(db, user, "conference", conference_id, "REMOVE_PARTICIPANT", f"移出参会国：{participant.country.name_zh}", old=participant.country.iso_code)
    db.delete(participant)
    db.commit()
    return {"country_id": country_id}


# ---------- 四级溯源 ----------
def _action_node(a: ActionItem) -> dict:
    return {
        "id": a.id, "code": a.code, "title": a.title, "lead_agency": a.lead_agency, "due_date": a.due_date.isoformat(),
        "target_country_id": a.target_country_id, "progress_pct": a.progress_pct, "status": a.status,
        "risk_level": a.risk_level, "last_updated_by": a.last_updated_by,
    }


def _doc_node(d: OutcomeDoc) -> dict:
    return {
        "id": d.id, "doc_no": d.doc_no, "title": d.title, "doc_type": d.doc_type, "adopted_date": d.adopted_date.isoformat(),
        "binding_level": d.binding_level, "summary": d.summary,
        "initiatives": [
            {"id": link.initiative_id, "name": link.initiative.name, "relation_type": link.relation_type}
            for link in d.initiative_links
        ],
        "actions": [_action_node(a) for a in d.action_items],
    }


def load_conference_tree(db: Session, conference_id: int) -> Conference:
    docs = selectinload(Conference.agendas).selectinload(Agenda.outcome_docs)
    conference = db.scalar(
        select(Conference)
        .options(
            joinedload(Conference.mechanism),
            joinedload(Conference.host_country),
            selectinload(Conference.participants).joinedload(ConferenceParticipant.country),
            docs.selectinload(OutcomeDoc.initiative_links).joinedload(OutcomeInitiative.initiative),
            docs.selectinload(OutcomeDoc.action_items).options(joinedload(ActionItem.lead_org), joinedload(ActionItem.updater)),
        )
        .where(Conference.id == conference_id)
    )
    if conference is None:
        raise HTTPException(status_code=404, detail="会议不存在或已被删除")
    return conference


def conference_logs(db: Session, conference: Conference, limit: int) -> list[AuditLog]:
    action_ids = [a.id for a in conference.action_items]
    return list(db.scalars(
        select(AuditLog)
        .where(or_(
            and_(AuditLog.entity_type == "conference", AuditLog.entity_id == conference.id),
            and_(AuditLog.entity_type == "action_item", AuditLog.entity_id.in_(action_ids)),
        ))
        .order_by(AuditLog.id.desc())
        .limit(limit)
    ))


@router.get("/{conference_id}/trace", dependencies=[Depends(get_current_user)])
def get_conference_trace(conference_id: int, db: Session = Depends(get_db)):
    """会议 -> 议题 -> 成果文件 -> 落实行动，附参会国与审计时间轴。"""
    conference = load_conference_tree(db, conference_id)
    host_id = conference.host_country_id
    participants = sorted(conference.participants, key=lambda p: (p.country_id != host_id, p.role_type != "member", p.country_id))
    return {
        "conference": ledger_row(db, conference_id),
        "participants": [
            {
                "country_id": p.country_id, "name_zh": p.country.name_zh, "iso_code": p.country.iso_code,
                "role_type": "host" if p.country_id == host_id else p.role_type, "delegation_level": p.delegation_level,
            }
            for p in participants
        ],
        "agendas": [
            {
                "id": ag.id, "code": ag.code, "title": ag.title, "domain": ag.domain, "priority": ag.priority,
                "description": ag.description, "outcome_docs": [_doc_node(d) for d in ag.outcome_docs],
            }
            for ag in conference.agendas
        ],
        "audit_timeline": [
            {
                "id": entry.id, "entity_type": entry.entity_type, "entity_id": entry.entity_id, "action_type": entry.action_type,
                "actor_username": entry.actor_username, "old_value": entry.old_value, "new_value": entry.new_value,
                "detail": entry.detail, "created_at": entry.created_at.isoformat(sep=" ", timespec="seconds"),
            }
            for entry in conference_logs(db, conference, 30)
        ],
    }
