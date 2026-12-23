"""把数据库约束错误翻译成用户能看懂的提示，避免页面出现 500。"""
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

# 约束名或 SQLite 报错中的列 -> 提示。顺序即匹配优先级
CONSTRAINT_MESSAGES = [
    ("uk_conferences_code|conferences.code", "会议编号已存在"),
    ("uk_agendas_conference_code|agendas.code", "该会议下已有相同编号的议题"),
    ("uk_outcome_docs_no|outcome_docs.doc_no", "成果文件文号已存在"),
    ("uk_action_items_doc_code|action_items.code", "该成果文件下已有相同编号的行动"),
    ("conference_participants", "该国已在参会名单中"),
    ("chk_conferences_dates", "结束日期不能早于开始日期"),
    ("chk_activities_time", "活动结束时间必须晚于开始时间"),
    ("chk_action_items_progress", "进度必须在 0 到 100 之间"),
]


def describe(exc: DBAPIError) -> tuple[int, str]:
    message = str(exc.orig)
    # 触发器主动抛出的业务提示：MySQL 1644 / SQLite RAISE(ABORT)
    if exc.orig.args and exc.orig.args[0] == 1644:
        return 409, exc.orig.args[1]
    if re.fullmatch(r"[\u4e00-\u9fff].*", message):
        return 409, message
    for pattern, text in CONSTRAINT_MESSAGES:
        if re.search(pattern, message):
            return 409, text
    if re.search(r"foreign key constraint", message, re.I):
        return 409, "关联的数据不存在，或仍被其他记录引用"
    if re.search(r"constraint|cannot be null|Data too long|truncated", message, re.I):
        return 422, "提交的数据不符合数据库约束，请检查后重试"
    return 503, "数据库暂时不可用，请检查数据库服务与连接配置"


def install(app: FastAPI) -> None:
    @app.exception_handler(DBAPIError)
    async def _handle(_request: Request, exc: DBAPIError) -> JSONResponse:
        status, detail = describe(exc)
        return JSONResponse(status_code=status, content={"detail": detail})
