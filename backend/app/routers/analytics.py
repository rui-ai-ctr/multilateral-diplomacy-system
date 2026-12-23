"""概览与机制对比。统计全部由数据库视图完成，这里只负责组织返回结构。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import fetch_all, fetch_one, get_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["统计分析"], dependencies=[Depends(get_current_user)])

KPI_SQL = """
SELECT (SELECT COUNT(*) FROM mechanisms)            AS mechanism_count,
       (SELECT COUNT(*) FROM conferences)           AS conference_count,
       (SELECT COUNT(*) FROM agendas)               AS agenda_count,
       (SELECT COUNT(*) FROM outcome_docs)          AS doc_count,
       (SELECT COUNT(*) FROM conference_activities) AS activity_count,
       COUNT(*)                                     AS action_count,
       ROUND(COALESCE(AVG(progress_pct), 0), 1)     AS avg_progress_pct,
       COALESCE(SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END), 0)    AS red_risk_count,
       COALESCE(SUM(CASE WHEN risk_level = 'yellow' THEN 1 ELSE 0 END), 0) AS yellow_risk_count,
       COALESCE(SUM(CASE WHEN risk_level = 'green' THEN 1 ELSE 0 END), 0)  AS green_risk_count
FROM v_action_risk_overview
"""

DIMENSIONS = [
    ("agenda_coverage", "议题覆盖度"),
    ("outcome_output", "成果产出率"),
    ("action_fulfillment", "行动履约率"),
    ("participation_breadth", "参与广度"),
    ("risk_control", "风险可控度"),
]


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    heatmap = fetch_all(db, "SELECT * FROM v_global_conference_heatmap ORDER BY conference_count DESC, country_id")
    by_year = fetch_all(db, """
        SELECT conference_year AS year, COUNT(*) AS conferences, SUM(doc_count) AS docs, SUM(action_count) AS actions
        FROM v_conference_summary GROUP BY conference_year ORDER BY conference_year""")
    return {
        "kpi": fetch_one(db, KPI_SQL),
        "world_heatmap": [
            {
                "name": h["map_name"],
                "name_zh": h["name_zh"],
                "iso_code": h["iso_code"],
                "value": h["conference_count"],
                "coords": [h["longitude"], h["latitude"], h["conference_count"]],
                "outcome_doc_count": h["outcome_doc_count"],
                "action_count": h["action_count"],
                "avg_progress_pct": h["avg_progress_pct"],
            }
            for h in heatmap
        ],
        "by_mechanism": fetch_all(db, """
            SELECT m.code, m.name, COUNT(c.id) AS count
            FROM mechanisms m LEFT JOIN conferences c ON c.mechanism_id = m.id
            GROUP BY m.id, m.code, m.name ORDER BY m.id"""),
        "by_domain": fetch_all(db, "SELECT domain AS name, COUNT(*) AS value FROM agendas GROUP BY domain ORDER BY value DESC"),
        "by_year": by_year,
    }


@router.get("/mechanism-radar")
def get_mechanism_radar(db: Session = Depends(get_db)):
    rows = fetch_all(db, "SELECT * FROM v_mechanism_radar_metrics ORDER BY mechanism_id")
    return {
        "dimensions": [{"key": key, "name": name, "max": 100} for key, name in DIMENSIONS],
        "mechanisms": [
            {
                "mechanism_id": r["mechanism_id"],
                "code": r["mechanism_code"],
                "name": r["mechanism_name"],
                "category": r["category"],
                **{k: r[k] for k in ("conference_count", "agenda_count", "doc_count", "action_count", "participant_country_count")},
                "scores": {key: r[f"score_{key}"] for key, _ in DIMENSIONS},
                "radar_vector": [r[f"score_{key}"] for key, _ in DIMENSIONS],
            }
            for r in rows
        ],
    }
