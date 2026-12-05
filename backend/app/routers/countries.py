from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Country, User
from app.schemas.diplomacy import CountryOut

router = APIRouter(prefix="/api/countries", tags=["国家库与地理映射"])


@router.get("", response_model=list[CountryOut])
def list_countries(
    region: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Country)
    if region:
        q = q.filter(Country.region == region)
    return q.order_by(Country.id.asc()).all()
