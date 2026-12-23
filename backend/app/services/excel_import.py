"""会议台账 Excel 模板与批量导入。逐行校验，单行出错不影响其他行。"""
from datetime import date, datetime
from io import BytesIO
from zipfile import BadZipFile

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Conference, ConferenceParticipant, Country, Mechanism, User
from app.schemas.diplomacy import ConferenceCreate
from app.services.crud import log

HEADERS = [
    "会议编号", "机制代码", "会议全称", "会议主题", "东道国代码(三位)", "举办城市",
    "开始日期", "结束日期", "状态(planned/ongoing/concluded)", "级别(summit/ministerial/senior_official/working_group)", "会议摘要",
]
SAMPLE = [
    "SCO-2026-KGZ", "SCO", "上海合作组织成员国元首理事会会议（比什凯克）", "上合组织成立25周年", "KGZ", "比什凯克",
    "2026-09-01", "2026-09-01", "concluded", "summit", "发表《上海合作组织二十五周年比什凯克宣言》。",
]


def generate_conference_excel_template() -> BytesIO:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "会议台账"
    sheet.append(HEADERS)
    sheet.append(SAMPLE)
    for index in range(1, len(HEADERS) + 1):
        sheet.cell(1, index).font = Font(bold=True)
        sheet.column_dimensions[get_column_letter(index)].width = 24
    sheet.freeze_panes = "A2"
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer


def _cell(value) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value).strip()


def import_conferences_from_excel(db: Session, content: bytes, user: User) -> dict:
    try:
        sheet = load_workbook(BytesIO(content), data_only=True).active
    except (BadZipFile, InvalidFileException, KeyError, OSError) as exc:
        raise HTTPException(status_code=400, detail="文件无法读取，请使用下载的模板填写后上传") from exc

    mechanisms = dict(db.execute(select(Mechanism.code, Mechanism.id)).all())
    countries = dict(db.execute(select(Country.iso_code, Country.id)).all())
    known_codes = set(db.scalars(select(Conference.code)))
    created, skipped, errors = 0, 0, []

    for number, row in enumerate(sheet.iter_rows(min_row=2, max_col=len(HEADERS), values_only=True), start=2):
        cells = [_cell(v) for v in row] + [""] * (len(HEADERS) - len(row))
        if not any(cells):
            continue
        code, mechanism, title, theme, iso, city, start, end, status, level, summary = cells
        if code in known_codes:
            skipped += 1
            continue
        if mechanism.upper() not in mechanisms:
            errors.append(f"第 {number} 行：未知机制代码 {mechanism or '（空）'}")
            continue
        if iso.upper() not in countries:
            errors.append(f"第 {number} 行：未知国家代码 {iso or '（空）'}")
            continue
        try:
            payload = ConferenceCreate(
                mechanism_id=mechanisms[mechanism.upper()], host_country_id=countries[iso.upper()], code=code, title=title,
                theme=theme, host_city=city, start_date=start, end_date=end, status=status or "concluded",
                level=level or "summit", summary=summary or None,
            )
        except ValidationError as exc:
            field = ".".join(map(str, exc.errors()[0]["loc"])) or "日期"
            errors.append(f"第 {number} 行：{field} 填写不正确")
            continue
        conference = Conference(**payload.model_dump())
        conference.participants = [ConferenceParticipant(country_id=payload.host_country_id)]
        db.add(conference)
        known_codes.add(code)
        created += 1

    if created:
        log(db, user, "conference", None, "IMPORT", f"Excel 导入会议 {created} 场，跳过重复 {skipped} 场，出错 {len(errors)} 行", new=f"created={created}")
    db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}
