from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.routers import (
    actions,
    agendas,
    ai_parser,
    analytics,
    audit,
    auth,
    conferences,
    countries,
    docs,
    export,
)
from app.services.seed_sqlite import bootstrap_sqlite_if_empty

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.is_sqlite:
        db = SessionLocal()
        try:
            bootstrap_sqlite_if_empty(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="多边外交视角下国际会议与外交活动管理系统（V2.0 单兵高分升级版）API 服务",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(conferences.router)
app.include_router(countries.router)
app.include_router(agendas.router)
app.include_router(docs.router)
app.include_router(actions.router)
app.include_router(analytics.router)
app.include_router(ai_parser.router)
app.include_router(export.router)
app.include_router(audit.router)


@app.get("/api/health", tags=["系统健康检查"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "db_mode": "sqlite" if settings.is_sqlite else "mysql8",
    }
