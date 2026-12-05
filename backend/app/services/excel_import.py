from datetime import date, datetime
from io import BytesIO
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, Conference, Country, Mechanism


TEMPLATE_HEADERS = [
    "会议编号(code)",
    "所属机制代码(mechanism_code)",
    "会议全称(title)",
    "会议主题(theme)",
    "东道国ISO代码(host_iso)",
    "举办城市(host_city)",
    "开始日期(YYYY-MM-DD)",
    "结束日期(YYYY-MM-DD)",
    "状态(planned/ongoing/concluded)",
    "级别(summit/ministerial/senior_official)",
    "会议摘要(summary)",
]


def generate_conference_excel_template() -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "会议台账导入模板"
    ws.append(TEMPLATE_HEADERS)
    ws.append([
        "SCO-2025-CHN",
        "SCO",
        "上海合作组织成员国元首理事会第二十五次会议（天津）",
        "弘扬上海精神：上合组织在行动",
        "CHN",
        "天津",
        "2025-09-01",
        "2025-09-02",
        "concluded",
        "summit",
        "中国作为轮值主席国主办，聚焦安全协作、数字丝路与可持续发展。",
    ])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _parse_date(val) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val).strip()[:10])


def import_conferences_from_excel(db: Session, file_bytes: bytes, actor_username: str) -> dict:
    wb = load_workbook(filename=BytesIO(file_bytes), data_only=True)
    ws = wb.active

    mech_by_code = {m.code.upper(): m.id for m in db.query(Mechanism).all()}
    country_by_iso = {c.iso_code.upper(): c.id for c in db.query(Country).all()}

    created = 0
    skipped = 0
    errors: list[str] = []

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not row or not any(row):
            continue
        try:
            code = str(row[0]).strip()
            mech_code = str(row[1]).strip().upper()
            title = str(row[2]).strip()
            theme = str(row[3] or "").strip()
            host_iso = str(row[4]).strip().upper()
            host_city = str(row[5]).strip()
            start_d = _parse_date(row[6])
            end_d = _parse_date(row[7])
            status = str(row[8] or "concluded").strip()
            level = str(row[9] or "summit").strip()
            summary = str(row[10] or "").strip()

            if db.query(Conference).filter(Conference.code == code).first():
                skipped += 1
                continue
            if mech_code not in mech_by_code:
                errors.append(f"第{row_idx}行：未知机制代码 {mech_code}")
                continue
            if host_iso not in country_by_iso:
                errors.append(f"第{row_idx}行：未知国家ISO代码 {host_iso}")
                continue

            conf = Conference(
                mechanism_id=mech_by_code[mech_code],
                code=code,
                title=title,
                theme=theme,
                host_country_id=country_by_iso[host_iso],
                host_city=host_city,
                start_date=start_d,
                end_date=end_d,
                year=start_d.year,
                status=status if status in {"planned", "ongoing", "concluded"} else "concluded",
                level=level if level in {"summit", "ministerial", "senior_official", "working_group"} else "summit",
                summary=summary,
            )
            db.add(conf)
            created += 1
        except Exception as exc:
            errors.append(f"第{row_idx}行解析失败：{exc}")

    if created > 0:
        db.add(
            AuditLog(
                entity_type="conference",
                entity_id=None,
                action_type="IMPORT",
                actor_username=actor_username,
                old_value=None,
                new_value=f"created={created}, skipped={skipped}",
                detail=f"Excel 批量导入会议台账：成功新增 {created} 场，跳过重复 {skipped} 场。",
            )
        )
    db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}
