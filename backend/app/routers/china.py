"""中国方案：中国理念与全球倡议在多边成果中的落地情况（思政主题页）。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import fetch_all, fetch_one, get_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/china", tags=["中国方案"], dependencies=[Depends(get_current_user)])

SUMMARY_SQL = """
SELECT COUNT(*)                                                                      AS joined_count,
       SUM(CASE WHEN s.host_country_id = cn.id THEN 1 ELSE 0 END)                    AS hosted_count,
       COUNT(DISTINCT s.mechanism_id)                                                AS mechanism_count,
       (SELECT COUNT(DISTINCT outcome_doc_id) FROM outcome_initiatives)              AS linked_doc_count,
       (SELECT COUNT(*) FROM outcome_docs)                                           AS doc_count,
       (SELECT ROUND(AVG(progress_pct), 1) FROM action_items
         WHERE outcome_doc_id IN (SELECT outcome_doc_id FROM outcome_initiatives))   AS linked_progress
FROM v_conference_summary s
JOIN countries cn               ON cn.iso_code = 'CHN'
JOIN conference_participants cp ON cp.conference_id = s.conference_id AND cp.country_id = cn.id
"""

LINKS_SQL = """
SELECT i.code AS initiative_code, oi.relation_type, od.id AS doc_id, od.title AS doc_title, od.adopted_date,
       c.id AS conference_id, c.title AS conference_title, m.code AS mechanism_code,
       COUNT(ai.id) AS action_count, ROUND(COALESCE(AVG(ai.progress_pct), 0), 0) AS avg_progress_pct
FROM outcome_initiatives oi
JOIN initiatives i    ON i.id = oi.initiative_id
JOIN outcome_docs od  ON od.id = oi.outcome_doc_id
JOIN agendas ag       ON ag.id = od.agenda_id
JOIN conferences c    ON c.id = ag.conference_id
JOIN mechanisms m     ON m.id = c.mechanism_id
LEFT JOIN action_items ai ON ai.outcome_doc_id = od.id
GROUP BY i.code, oi.relation_type, od.id, od.title, od.adopted_date, c.id, c.title, m.code
ORDER BY od.adopted_date DESC, od.id
"""

HOSTED_SQL = """
SELECT c.id, c.title, c.host_city, c.start_date, c.end_date, m.code AS mechanism_code,
       s.participant_count, s.doc_count, s.action_count, s.avg_progress_pct, c.summary
FROM conferences c
JOIN mechanisms m           ON m.id = c.mechanism_id
JOIN countries co           ON co.id = c.host_country_id
JOIN v_conference_summary s ON s.conference_id = c.id
WHERE co.iso_code = 'CHN'
ORDER BY c.start_date
"""

PARTNERS_SQL = """
SELECT co.name_zh, co.region, COUNT(*) AS meeting_count
FROM conference_participants cp
JOIN countries co               ON co.id = cp.country_id
JOIN conference_participants cn ON cn.conference_id = cp.conference_id
JOIN countries china            ON china.id = cn.country_id AND china.iso_code = 'CHN'
WHERE cp.country_id <> cn.country_id
GROUP BY co.id, co.name_zh, co.region
ORDER BY meeting_count DESC, co.id
LIMIT 12
"""


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    links: dict[str, list[dict]] = {}
    for row in fetch_all(db, LINKS_SQL):
        links.setdefault(row.pop("initiative_code"), []).append(row)
    initiatives = fetch_all(db, "SELECT * FROM v_initiative_progress ORDER BY proposed_date")
    return {
        "summary": fetch_one(db, SUMMARY_SQL),
        "initiatives": [{**item, "docs": links.get(item["code"], [])} for item in initiatives],
        "hosted": fetch_all(db, HOSTED_SQL),
        "partners": fetch_all(db, PARTNERS_SQL),
    }


@router.get("/initiatives")
def list_initiatives(db: Session = Depends(get_db)):
    return fetch_all(db, "SELECT id, code, name FROM initiatives ORDER BY proposed_date")
