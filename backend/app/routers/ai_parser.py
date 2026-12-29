from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import ActionItem, Agenda, Conference, ConferenceParticipant, Country, Mechanism, OutcomeDoc, User
from app.schemas.diplomacy import AiParsedConference, AiParseRequest, AiParseResponse, AiSearchRequest, AiSearchResponse, LlmConfigUpdate
from app.services import llm_client
from app.services.ai_service import parse_communique, search_communique
from app.services.crud import log, organization_id

router = APIRouter(prefix="/api/ai-parser", tags=["公报解析"])


@router.get("/config", dependencies=[Depends(get_current_user)])
def read_config():
    return llm_client.public_view()


@router.put("/config", dependencies=[Depends(require_roles("admin"))])
async def update_config(payload: LlmConfigUpdate):
    try:
        return await llm_client.save(payload.api_key, payload.model, payload.thinking, payload.remember)
    except llm_client.LlmError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.delete("/config", dependencies=[Depends(require_roles("admin"))])
def delete_config():
    return llm_client.clear()


@router.post("/search", response_model=AiSearchResponse, dependencies=[Depends(get_current_user)])
async def search(payload: AiSearchRequest):
    try:
        return await search_communique(payload.query)
    except llm_client.LlmError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.post("/parse", response_model=AiParseResponse, dependencies=[Depends(get_current_user)])
async def parse(payload: AiParseRequest):
    return await parse_communique(payload.raw_text, payload.mechanism_code)


@router.post("/commit")
def commit_parsed_conference(payload: AiParsedConference, db: Session = Depends(get_db),
                             user: User = Depends(require_roles("admin", "diplomat"))):
    """会议、议题、成果、行动在一个事务内写入；任何一步违反约束都会整体回滚。"""
    mechanism = db.scalar(select(Mechanism).where(Mechanism.code == payload.mechanism_code.upper()))
    if mechanism is None:
        raise HTTPException(status_code=422, detail=f"未知的多边机制 {payload.mechanism_code}，请在校对区重新选择")
    host = db.scalar(select(Country).where(Country.iso_code == payload.host_country_iso.upper()))
    if host is None:
        raise HTTPException(status_code=422, detail=f"未知的东道国代码 {payload.host_country_iso}，请在校对区重新选择")

    conference = Conference(
        mechanism_id=mechanism.id, host_country_id=host.id, status="concluded",
        **payload.model_dump(include={"code", "title", "theme", "host_city", "start_date", "end_date", "level", "summary"}),
        participants=[ConferenceParticipant(country_id=host.id)],
        agendas=[
            Agenda(
                **agenda.model_dump(exclude={"outcome_docs"}),
                outcome_docs=[
                    OutcomeDoc(
                        **doc.model_dump(exclude={"actions"}),
                        action_items=[
                            ActionItem(**action.model_dump(exclude={"lead_agency"}), updated_by=user.id,
                                       lead_org_id=organization_id(db, action.lead_agency))
                            for action in doc.actions
                        ],
                    )
                    for doc in agenda.outcome_docs
                ],
            )
            for agenda in payload.agendas
        ],
    )
    db.add(conference)
    db.flush()
    counts = {
        "agenda_count": len(conference.agendas),
        "doc_count": len(conference.outcome_docs),
        "action_count": len(conference.action_items),
    }
    log(db, user, "conference", conference.id, "AI_INGEST",
        "公报解析入库：{agenda_count} 个议题、{doc_count} 份成果、{action_count} 项行动".format(**counts), new=conference.code)
    db.commit()
    return {"conference_id": conference.id, "code": conference.code, "title": conference.title, **counts}
