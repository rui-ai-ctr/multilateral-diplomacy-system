"""核心查询演示：执行 db/queries.sql 中登记的查询，并展示耗时与执行计划。"""
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, fetch_all, get_db
from app.core.security import get_current_user
from app.services.query_catalog import CatalogQuery, load_catalog

router = APIRouter(prefix="/api/queries", tags=["核心查询"], dependencies=[Depends(get_current_user)])


def _find(query_id: str) -> CatalogQuery:
    query = load_catalog().get(query_id)
    if query is None:
        raise HTTPException(status_code=404, detail="查询不存在")
    return query


@router.get("")
def list_queries():
    return [vars(q) for q in load_catalog().values()]


@router.get("/database")
def describe_database(db: Session = Depends(get_db)):
    """当前数据库的版本、各表行数与对象数量。"""
    tables = [{"name": t.name, "rows": db.scalar(text(f"SELECT COUNT(*) FROM {t.name}"))} for t in Base.metadata.sorted_tables]
    if get_settings().is_sqlite:
        counts = dict(db.execute(text("SELECT type, COUNT(*) FROM sqlite_master GROUP BY type")).all())
        return {
            "version": f"SQLite {db.scalar(text('SELECT sqlite_version()'))}（演示库）",
            "tables": tables,
            "objects": {"视图": counts.get("view", 0), "触发器": counts.get("trigger", 0)},
        }
    objects = fetch_all(db, """
        SELECT '视图' AS label, COUNT(*) AS n FROM information_schema.views WHERE table_schema = DATABASE()
        UNION ALL SELECT '触发器', COUNT(*) FROM information_schema.triggers WHERE trigger_schema = DATABASE()
        UNION ALL SELECT '存储过程', COUNT(*) FROM information_schema.routines WHERE routine_schema = DATABASE() AND routine_type = 'PROCEDURE'
        UNION ALL SELECT '函数', COUNT(*) FROM information_schema.routines WHERE routine_schema = DATABASE() AND routine_type = 'FUNCTION'
        UNION ALL SELECT '定时事件', COUNT(*) FROM information_schema.events WHERE event_schema = DATABASE()
        UNION ALL SELECT '外键', COUNT(*) FROM information_schema.referential_constraints WHERE constraint_schema = DATABASE()
        UNION ALL SELECT '检查约束', COUNT(*) FROM information_schema.check_constraints WHERE constraint_schema = DATABASE()""")
    return {
        "version": f"MySQL {db.scalar(text('SELECT VERSION()'))}",
        "tables": tables,
        "objects": {o["label"]: o["n"] for o in objects},
    }


@router.get("/{query_id}/run")
def run_query(query_id: str, db: Session = Depends(get_db)):
    query = _find(query_id)
    started = perf_counter()
    result = db.execute(text(query.sql))
    columns = list(result.keys())
    result.close()
    rows = fetch_all(db, query.sql)
    return {"columns": columns, "rows": rows, "elapsed_ms": round((perf_counter() - started) * 1000, 1)}


@router.get("/{query_id}/explain")
def explain_query(query_id: str, db: Session = Depends(get_db)):
    query = _find(query_id)
    prefix = "EXPLAIN QUERY PLAN " if get_settings().is_sqlite else "EXPLAIN "
    rows = fetch_all(db, prefix + query.sql)
    return {"columns": list(rows[0]) if rows else [], "rows": rows}
