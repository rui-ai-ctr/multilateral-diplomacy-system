from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import Conference, ConferenceActivity, Country, User
from app.schemas.diplomacy import ActivityIn
from app.services.crud import get_or_404, log

router = APIRouter(prefix="/api/activities", tags=["外交活动"])
editor = require_roles("admin", "diplomat")


def _serialize(item: ConferenceActivity) -> dict:
    return {
        "id": item.id,
        "conference_id": item.conference_id,
        "conference_title": item.conference.title,
        "conference_status": item.conference.status,
        "mechanism_code": item.conference.mechanism.code,
        "title": item.title,
        "activity_type": item.activity_type,
        "venue": item.venue,
        "start_time": item.start_time.isoformat(sep=" ", timespec="minutes"),
        "end_time": item.end_time.isoformat(sep=" ", timespec="minutes"),
        "status": item.status,
        "owner": item.owner.full_name if item.owner else None,
        "remark": item.remark,
        "countries": [{"id": c.id, "name_zh": c.name_zh} for c in item.countries],
    }


def _save(db: Session, item: ConferenceActivity, payload: ActivityIn) -> None:
    """时间与地点冲突、参与国资格由数据库触发器校验。"""
    for key, value in payload.model_dump(exclude={"country_ids"}).items():
        setattr(item, key, value.replace(tzinfo=None) if key.endswith("_time") else value)
    item.countries = list(db.scalars(select(Country).where(Country.id.in_(payload.country_ids))))
    db.add(item)
    db.flush()


@router.get("", dependencies=[Depends(get_current_user)])
def list_activities(conference_id: int | None = None, db: Session = Depends(get_db)):
    query = (
        select(ConferenceActivity)
        .options(
            joinedload(ConferenceActivity.conference).joinedload(Conference.mechanism),
            joinedload(ConferenceActivity.owner),
            selectinload(ConferenceActivity.countries),
        )
        .order_by(ConferenceActivity.start_time.desc(), ConferenceActivity.id)
    )
    if conference_id:
        query = query.where(ConferenceActivity.conference_id == conference_id)
    return [_serialize(item) for item in db.scalars(query)]


@router.post("", status_code=201)
def create_activity(payload: ActivityIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    get_or_404(db, Conference, payload.conference_id, "会议")
    item = ConferenceActivity(owner_id=user.id)
    _save(db, item, payload)
    log(db, user, "conference", item.conference_id, "CREATE_ACTIVITY", f"安排活动：{item.title}（{item.venue}）", new=item.status)
    db.commit()
    return _serialize(item)


@router.put("/{activity_id}")
def update_activity(activity_id: int, payload: ActivityIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    item = get_or_404(db, ConferenceActivity, activity_id, "活动")
    old_status = item.status
    _save(db, item, payload)
    log(db, user, "conference", item.conference_id, "UPDATE_ACTIVITY", f"调整活动：{item.title}（{item.venue}）", old=old_status, new=item.status)
    db.commit()
    return _serialize(item)


@router.delete("/{activity_id}")
def delete_activity(activity_id: int, db: Session = Depends(get_db), user: User = Depends(editor)):
    item = get_or_404(db, ConferenceActivity, activity_id, "活动")
    log(db, user, "conference", item.conference_id, "DELETE_ACTIVITY", f"删除活动：{item.title}")
    db.delete(item)
    db.commit()
    return {"id": activity_id}
