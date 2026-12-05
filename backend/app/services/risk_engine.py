from datetime import date, datetime
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import ActionItem, AuditLog

settings = get_settings()


def evaluate_action_state(progress_pct: int, due_date: date, today: date | None = None) -> tuple[int, str, str]:
    """与 MySQL trg_action_before_update / sp_refresh_action_risks 保持完全一致的判定规则。"""
    today = today or date.today()
    pct = max(0, min(100, int(progress_pct)))
    days_left = (due_date - today).days

    if pct >= 100:
        return 100, "completed", "green"
    if days_left < 0:
        return pct, "delayed", "red"
    if days_left <= 30 and pct < 60:
        return pct, ("not_started" if pct == 0 else "in_progress"), "red"
    if days_left <= 90 and pct < 80:
        return pct, ("not_started" if pct == 0 else "in_progress"), "yellow"
    return pct, ("not_started" if pct == 0 else "in_progress"), "green"


def update_action_progress(
    db: Session,
    action: ActionItem,
    new_progress: int,
    actor_username: str,
    note: str | None = None,
) -> ActionItem:
    old_pct = action.progress_pct
    old_status = action.status
    old_risk = action.risk_level

    pct, new_status, new_risk = evaluate_action_state(new_progress, action.due_date)
    action.progress_pct = pct
    action.status = new_status
    action.risk_level = new_risk
    action.last_updated_by = actor_username
    action.updated_at = datetime.now()
    db.add(action)

    # MySQL 环境下由 AFTER UPDATE 触发器自动写入审计日志；SQLite 环境下由服务层等效写入
    if settings.is_sqlite and (old_pct != pct or old_status != new_status or old_risk != new_risk):
        extra = f"（备注：{note}）" if note else ""
        db.add(
            AuditLog(
                entity_type="action_item",
                entity_id=action.id,
                action_type="UPDATE_PROGRESS",
                actor_username=actor_username,
                old_value=f"progress={old_pct}%, status={old_status}, risk={old_risk}",
                new_value=f"progress={pct}%, status={new_status}, risk={new_risk}",
                detail=(
                    f"行动项 [{action.code}] {action.title} 履约进度由 {old_pct}% 更新为 {pct}%，"
                    f"状态={new_status}，风险灯={new_risk}{extra}"
                ),
            )
        )

    db.commit()
    db.refresh(action)
    return action


def run_risk_scan(db: Session, actor_username: str) -> dict:
    """触发全量风险巡检：MySQL 直接执行存储过程 sp_refresh_action_risks，SQLite 等效重算并记录审计日志。"""
    if not settings.is_sqlite:
        result = db.execute(text("CALL sp_refresh_action_risks(:actor)"), {"actor": actor_username})
        row = result.mappings().first()
        db.commit()
        if row:
            return {
                "engine": "mysql_stored_procedure (sp_refresh_action_risks)",
                "total_scanned": int(row["total_scanned"]),
                "red_count": int(row["red_count"]),
                "yellow_count": int(row["yellow_count"]),
                "green_count": int(row["green_count"]),
            }

    actions = db.query(ActionItem).all()
    red = yellow = green = 0
    for act in actions:
        pct, status, risk = evaluate_action_state(act.progress_pct, act.due_date)
        act.progress_pct = pct
        act.status = status
        act.risk_level = risk
        act.last_updated_by = actor_username
        if risk == "red":
            red += 1
        elif risk == "yellow":
            yellow += 1
        else:
            green += 1

    total = len(actions)
    db.add(
        AuditLog(
            entity_type="risk_scan",
            entity_id=None,
            action_type="RISK_SCAN",
            actor_username=actor_username,
            old_value=None,
            new_value=f"red={red}, yellow={yellow}, green={green}",
            detail=(
                f"风险巡检执行完成（等效 sp_refresh_action_risks）：共扫描 {total} 项行动，"
                f"红灯 {red} 项、黄灯 {yellow} 项、绿灯 {green} 项。"
            ),
        )
    )
    db.commit()
    return {
        "engine": "sqlite_compatible_procedure (sp_refresh_action_risks)",
        "total_scanned": total,
        "red_count": red,
        "yellow_count": yellow,
        "green_count": green,
    }
