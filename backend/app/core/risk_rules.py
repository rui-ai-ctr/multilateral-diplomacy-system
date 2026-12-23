"""风险判定规则，与 db/init.sql 中的 fn_action_status、fn_risk_level 保持一致。"""
from datetime import date


def action_status(progress: int, due: date, today: date | None = None) -> str:
    today = today or date.today()
    if progress >= 100:
        return "completed"
    if due < today:
        return "delayed"
    return "not_started" if progress == 0 else "in_progress"


def risk_level(progress: int, due: date, today: date | None = None) -> str:
    """红灯：已逾期，或 30 天内到期且进度不足 60%；黄灯：90 天内到期且进度不足 80%。"""
    if progress >= 100:
        return "green"
    days = (due - (today or date.today())).days
    if days < 0 or (days <= 30 and progress < 60):
        return "red"
    if days <= 90 and progress < 80:
        return "yellow"
    return "green"
