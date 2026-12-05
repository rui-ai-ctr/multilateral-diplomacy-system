from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import (
    ActionItem,
    Agenda,
    AuditLog,
    Conference,
    ConferenceParticipant,
    Country,
    Mechanism,
    OutcomeDoc,
    User,
)
from app.schemas.diplomacy import AiParsedConference, AiParseRequest, AiParseResponse
from app.services.ai_service import parse_communique
from app.services.risk_engine import evaluate_action_state

router = APIRouter(prefix="/api/ai-parser", tags=["AI 公报智能拆解与单事务入库"])


@router.post("/parse", response_model=AiParseResponse)
async def ai_parse_communique(
    payload: AiParseRequest,
    _user: User = Depends(get_current_user),
):
    return await parse_communique(payload.raw_text, payload.mechanism_code)


@router.post("/commit")
def commit_parsed_conference(
    payload: AiParsedConference,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "diplomat")),
):
    """单事务将 AI 拆解后的会议 + 议题 + 成果文件 + 落实行动原子性写入数据库。"""
    mech = db.query(Mechanism).filter(Mechanism.code == payload.mechanism_code.upper()).first()
    if not mech:
        mech = db.query(Mechanism).first()
    if not mech:
        raise HTTPException(status_code=400, detail="系统中不存在可用的多边机制。")

    host_country = db.query(Country).filter(Country.iso_code == payload.host_country_iso.upper()).first()
    if not host_country:
        host_country = db.query(Country).filter(Country.iso_code == "CHN").first() or db.query(Country).first()

    if db.query(Conference).filter(Conference.code == payload.code).first():
        raise HTTPException(status_code=400, detail=f"会议编号 {payload.code} 已存在，请修改后再入库。")

    try:
        conf = Conference(
            mechanism_id=mech.id,
            code=payload.code,
            title=payload.title,
            theme=payload.theme,
            host_country_id=host_country.id,
            host_city=payload.host_city,
            start_date=payload.start_date,
            end_date=payload.end_date,
            year=payload.year,
            status="concluded",
            level=payload.level,
            summary=payload.summary,
        )
        db.add(conf)
        db.flush()

        db.add(
            ConferenceParticipant(
                conference_id=conf.id,
                country_id=host_country.id,
                role_type="host",
                delegation_level="国家元首/政府首脑",
            )
        )

        agenda_cnt = doc_cnt = action_cnt = 0
        for ag_in in payload.agendas:
            ag = Agenda(
                conference_id=conf.id,
                code=ag_in.code,
                title=ag_in.title,
                domain=ag_in.domain,
                priority=ag_in.priority,
                description=ag_in.description,
            )
            db.add(ag)
            db.flush()
            agenda_cnt += 1

            for doc_in in ag_in.outcome_docs:
                doc = OutcomeDoc(
                    conference_id=conf.id,
                    agenda_id=ag.id,
                    doc_no=doc_in.doc_no,
                    title=doc_in.title,
                    doc_type=doc_in.doc_type,
                    adopted_date=doc_in.adopted_date,
                    binding_level=doc_in.binding_level,
                    summary=doc_in.summary,
                )
                db.add(doc)
                db.flush()
                doc_cnt += 1

                for act_in in doc_in.actions:
                    pct, st, risk = evaluate_action_state(act_in.progress_pct, act_in.due_date)
                    act = ActionItem(
                        conference_id=conf.id,
                        outcome_doc_id=doc.id,
                        code=act_in.code,
                        title=act_in.title,
                        lead_agency=act_in.lead_agency,
                        target_country_id=host_country.id,
                        due_date=act_in.due_date,
                        progress_pct=pct,
                        status=st,
                        risk_level=risk,
                        last_updated_by=current_user.username,
                    )
                    db.add(act)
                    action_cnt += 1

        db.add(
            AuditLog(
                entity_type="conference",
                entity_id=conf.id,
                action_type="AI_INGEST",
                actor_username=current_user.username,
                new_value=f"{conf.code} (agendas={agenda_cnt}, docs={doc_cnt}, actions={action_cnt})",
                detail=f"AI 公报拆解单事务入库成功：{conf.title}，写入 {agenda_cnt} 议题、{doc_cnt} 成果、{action_cnt} 行动项。",
            )
        )
        db.commit()
        return {
            "conference_id": conf.id,
            "code": conf.code,
            "title": conf.title,
            "agenda_count": agenda_cnt,
            "doc_count": doc_cnt,
            "action_count": action_cnt,
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"单事务入库失败并已回滚：{exc}")
