from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import (
    ActionItem,
    Agenda,
    Conference,
    Country,
    Mechanism,
    OutcomeDoc,
    User,
)

router = APIRouter(prefix="/api/analytics", tags=["全球治理大屏与多维分析"])


@router.get("/dashboard")
def get_dashboard_analytics(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    conferences = (
        db.query(Conference)
        .options(
            joinedload(Conference.mechanism),
            joinedload(Conference.host_country),
            joinedload(Conference.outcome_docs),
            joinedload(Conference.action_items),
        )
        .all()
    )
    agendas = db.query(Agenda).all()
    docs = db.query(OutcomeDoc).all()
    actions = db.query(ActionItem).all()
    mechanisms = db.query(Mechanism).all()

    avg_progress = round(sum(a.progress_pct for a in actions) / len(actions), 1) if actions else 0.0
    risk_counts = Counter(a.risk_level for a in actions)

    # 1. 世界地图热力数据（按东道国聚合）
    country_stats: dict[int, dict] = {}
    for c in conferences:
        co = c.host_country
        if not co:
            continue
        item = country_stats.setdefault(
            co.id,
            {
                "country_id": co.id,
                "iso_code": co.iso_code,
                "name_zh": co.name_zh,
                "name_en": co.name_en,
                "map_name": co.map_name,
                "region": co.region,
                "longitude": float(co.longitude),
                "latitude": float(co.latitude),
                "conference_count": 0,
                "outcome_doc_count": 0,
                "action_count": 0,
                "progress_sum": 0,
                "conferences": [],
            },
        )
        item["conference_count"] += 1
        item["outcome_doc_count"] += len(c.outcome_docs or [])
        item["action_count"] += len(c.action_items or [])
        item["progress_sum"] += sum(a.progress_pct for a in (c.action_items or []))
        item["conferences"].append(c.title)

    world_heatmap = []
    for item in country_stats.values():
        avg_p = round(item["progress_sum"] / item["action_count"], 1) if item["action_count"] else 0.0
        world_heatmap.append(
            {
                "name": item["map_name"],
                "name_zh": item["name_zh"],
                "iso_code": item["iso_code"],
                "value": item["conference_count"],
                "coords": [item["longitude"], item["latitude"], item["conference_count"]],
                "outcome_doc_count": item["outcome_doc_count"],
                "action_count": item["action_count"],
                "avg_progress_pct": avg_p,
                "conferences": item["conferences"],
            }
        )

    # 2. 按多边机制统计
    mech_counts = Counter(c.mechanism.code for c in conferences if c.mechanism)
    by_mechanism = [
        {"code": m.code, "name": m.name, "count": mech_counts.get(m.code, 0)}
        for m in mechanisms
    ]

    # 3. 按治理议题领域统计
    domain_counts = Counter(a.domain for a in agendas)
    by_domain = [{"name": k, "value": v} for k, v in domain_counts.most_common()]

    # 4. 按年份趋势统计
    year_map: dict[int, dict] = {}
    for c in conferences:
        ym = year_map.setdefault(c.year, {"year": c.year, "conferences": 0, "docs": 0, "actions": 0})
        ym["conferences"] += 1
        ym["docs"] += len(c.outcome_docs or [])
        ym["actions"] += len(c.action_items or [])
    by_year = [year_map[y] for y in sorted(year_map.keys())]

    return {
        "kpi": {
            "mechanism_count": len(mechanisms),
            "conference_count": len(conferences),
            "agenda_count": len(agendas),
            "doc_count": len(docs),
            "action_count": len(actions),
            "avg_progress_pct": avg_progress,
            "red_risk_count": risk_counts.get("red", 0),
            "yellow_risk_count": risk_counts.get("yellow", 0),
            "green_risk_count": risk_counts.get("green", 0),
        },
        "world_heatmap": world_heatmap,
        "by_mechanism": by_mechanism,
        "by_domain": by_domain,
        "by_year": by_year,
    }


@router.get("/mechanism-radar")
def get_mechanism_radar(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """多边机制五维量化雷达指标（与 MySQL v_mechanism_radar_metrics 视图口径完全一致）。"""
    mechanisms = (
        db.query(Mechanism)
        .options(
            joinedload(Mechanism.conferences).joinedload(Conference.agendas),
            joinedload(Mechanism.conferences).joinedload(Conference.outcome_docs),
            joinedload(Mechanism.conferences).joinedload(Conference.action_items),
            joinedload(Mechanism.conferences).joinedload(Conference.participants),
        )
        .order_by(Mechanism.id.asc())
        .all()
    )

    items = []
    for m in mechanisms:
        confs = m.conferences or []
        agendas = [a for c in confs for a in (c.agendas or [])]
        docs = [d for c in confs for d in (c.outcome_docs or [])]
        actions = [act for c in confs for act in (c.action_items or [])]
        part_countries = {p.country_id for c in confs for p in (c.participants or [])}
        domains = {a.domain for a in agendas}

        score_agenda = min(100.0, round(len(domains) * 18 + len(agendas) * 4, 1))
        score_outcome = min(100.0, round((len(docs) / len(confs) if confs else 0) * 38 + 20, 1))
        score_fulfillment = round(sum(a.progress_pct for a in actions) / len(actions), 1) if actions else 0.0
        score_breadth = min(100.0, round(len(part_countries) * 6.5 + 15, 1))
        red_cnt = sum(1 for a in actions if a.risk_level == "red")
        score_risk = round(100.0 - (red_cnt * 100.0 / len(actions)), 1) if actions else 100.0

        items.append(
            {
                "mechanism_id": m.id,
                "code": m.code,
                "name": m.name,
                "category": m.category,
                "conference_count": len(confs),
                "agenda_count": len(agendas),
                "doc_count": len(docs),
                "action_count": len(actions),
                "participant_country_count": len(part_countries),
                "scores": {
                    "agenda_coverage": score_agenda,
                    "outcome_output": score_outcome,
                    "action_fulfillment": score_fulfillment,
                    "participation_breadth": score_breadth,
                    "risk_control": score_risk,
                },
                "radar_vector": [
                    score_agenda,
                    score_outcome,
                    score_fulfillment,
                    score_breadth,
                    score_risk,
                ],
            }
        )

    return {
        "dimensions": [
            {"key": "agenda_coverage", "name": "议题覆盖度", "max": 100},
            {"key": "outcome_output", "name": "成果产出率", "max": 100},
            {"key": "action_fulfillment", "name": "行动履约率", "max": 100},
            {"key": "participation_breadth", "name": "参与广度", "max": 100},
            {"key": "risk_control", "name": "风险可控度", "max": 100},
        ],
        "mechanisms": items,
    }
