from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Country
from app.schemas.diplomacy import CountryOut

router = APIRouter(prefix="/api/countries", tags=["国家"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[CountryOut])
def list_countries(region: str | None = None, db: Session = Depends(get_db)):
    query = select(Country).order_by(Country.id)
    if region:
        query = query.where(Country.region == region)
    return db.scalars(query).all()
