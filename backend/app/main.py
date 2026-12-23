"""应用入口：注册接口，并在前端已构建时一并提供页面，答辩时只需启动这一个进程。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core import errors
from app.core.config import PROJECT_DIR, get_settings
from app.routers import (
    actions, activities, agendas, ai_parser, analytics, audit, auth, china, conferences, countries, docs, export, queries,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.is_sqlite:
        from app.services.sqlite_bootstrap import ensure_sqlite_ready

        ensure_sqlite_ready()
    yield


app = FastAPI(title=settings.APP_NAME, version="3.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
errors.install(app)

for module in (auth, conferences, countries, activities, agendas, docs, actions, analytics, china, audit, ai_parser, export, queries):
    app.include_router(module.router)


@app.get("/api/health", tags=["系统"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "db_mode": "sqlite" if settings.is_sqlite else "mysql"}


DIST = PROJECT_DIR / "frontend" / "dist"
if (DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        """静态文件直接返回，其余路径交给前端路由。"""
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="接口不存在")
        target = (DIST / path).resolve()
        if path and target.is_file() and target.is_relative_to(DIST.resolve()):
            return FileResponse(target)
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
