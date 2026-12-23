"""各业务模块共用的数据操作。"""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, Organization, User


def get_or_404(db: Session, model, key, label: str):
    record = db.get(model, key)
    if record is None:
        raise HTTPException(status_code=404, detail=f"{label}不存在或已被删除")
    return record


def organization_id(db: Session, name: str) -> int:
    """按名称取得牵头机构编号，没有则新建。"""
    org = db.scalar(select(Organization).where(Organization.name == name))
    if org is None:
        org = Organization(name=name)
        db.add(org)
        db.flush()
    return org.id


def log(db: Session, user: User, entity_type: str, entity_id: int | None, action: str, detail: str,
        *, old: str | None = None, new: str | None = None) -> None:
    db.add(AuditLog(entity_type=entity_type, entity_id=entity_id, action_type=action,
                    actor_username=user.username, old_value=old, new_value=new, detail=detail))
