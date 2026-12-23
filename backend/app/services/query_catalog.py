"""读取 db/queries.sql，供“查询”页展示和执行。页面只能运行这里列出的查询，不接受自由输入。"""
import re
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import PROJECT_DIR


@dataclass(frozen=True)
class CatalogQuery:
    id: str
    title: str
    tags: list[str]
    desc: str
    sql: str


@lru_cache
def load_catalog() -> dict[str, CatalogQuery]:
    source = (PROJECT_DIR / "db" / "queries.sql").read_text(encoding="utf-8")
    catalog: dict[str, CatalogQuery] = {}
    for block in re.split(r"^-- @id ", source, flags=re.M)[1:]:
        query_id, body = block.split("\n", 1)
        meta = dict(re.findall(r"^-- @(\w+) (.+)$", body, flags=re.M))
        sql = re.sub(r"^--.*\n?", "", body, flags=re.M).strip().rstrip(";")
        catalog[query_id.strip()] = CatalogQuery(
            id=query_id.strip(), title=meta["title"], tags=meta["tags"].split(","), desc=meta["desc"], sql=sql
        )
    return catalog
