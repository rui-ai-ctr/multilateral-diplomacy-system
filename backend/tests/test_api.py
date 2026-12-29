"""接口与数据库规则测试。

在 backend 目录运行：python -m unittest -v
默认使用临时 SQLite 库；设置环境变量 TEST_DATABASE_URL 后可对 MySQL 测试库运行（会写入数据）。
"""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
from unittest import mock

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(_tmp.name, 'test.db').as_posix()}"
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_CONFIG_FILE"] = str(Path(_tmp.name, "deepseek.json"))

from docx import Document  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services import llm_client  # noqa: E402

COMMUNIQUE = """上海合作组织成员国元首理事会会议（比什凯克）
2026年9月1日，上海合作组织成员国元首理事会会议在比什凯克举行，发表《上海合作组织二十五周年比什凯克宣言》。
成员国将加强气候变化与生物多样性领域合作，落实2026至2031年联合行动计划。
各方支持扩大贸易投资便利化，深化中小企业与供应链合作。"""


class FakeDeepSeek:
    """本机模拟的 DeepSeek 服务，测试不访问外网。"""

    REPLY = {
        "mechanism_code": "SCO", "title": "上合组织比什凯克峰会", "host_country_iso": "KGZ", "host_city": "比什凯克",
        "start_date": "2026-09-01", "end_date": None, "level": "未知", "summary": "摘要",
        "agendas": [{"title": "气候合作", "domain": "气候能源", "description": "要点", "outcome_docs": [
            {"doc_no": "DOC-01", "title": "比什凯克宣言", "doc_type": "declaration", "summary": "承诺",
             "actions": [{"title": "落实联合行动计划", "lead_agency": None, "due_date": None}]}]}],
    }

    def __init__(self):
        self.finish, self.status, self.last = "stop", 200, None
        self.found, self.cited = COMMUNIQUE, True
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                ok = "wrong" not in self.headers["Authorization"]
                self.reply(200 if ok else 401, {"is_available": True, "balance_infos": [{"currency": "CNY", "total_balance": "9.90"}]})

            def do_POST(self):
                fake.last = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                message = {"content": json.dumps(fake.REPLY, ensure_ascii=False)}
                if "tools" in fake.last:
                    cite = {"type": "url_citation", "url_citation": {"url": "https://example.org/a", "title": "官网"}}
                    message = {"content": fake.found, "annotations": [cite, cite] if fake.cited else None}
                self.reply(fake.status, {"choices": [{"finish_reason": fake.finish, "message": message}]})

            def log_message(self, *_args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = TestClient(app)
        cls.api = cls.context.__enter__()
        cls.auth = {}
        for name, password in (("admin", "Admin@2026"), ("diplomat", "Diplomat@2026"), ("analyst", "Analyst@2026")):
            token = cls.api.post("/api/auth/login", json={"username": name, "password": password}).json()["access_token"]
            cls.auth[name] = {"Authorization": f"Bearer {token}"}

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)

    def call(self, method, path, expect=200, user="admin", **kwargs):
        response = self.api.request(method, f"/api{path}", headers=self.auth[user], **kwargs)
        self.assertEqual(response.status_code, expect, f"{method} {path}: {response.text[:300]}")
        return response

    # ---------- 权限 ----------
    def test_login_and_roles(self):
        self.assertEqual(self.api.get("/api/conferences").status_code, 401)
        self.assertEqual(self.api.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code, 401)
        self.call("PATCH", "/actions/1/progress", 403, "analyst", json={"progress_pct": 50})
        self.call("DELETE", "/conferences/1", 403, "diplomat")

    # ---------- 查询与统计 ----------
    def test_ledger_filters(self):
        self.assertEqual(len(self.call("GET", "/conferences", params={"year": 2024}).json()), 8)
        rows = self.call("GET", "/conferences", params={"keyword": "深圳"}).json()
        self.assertEqual([r["code"] for r in rows], ["APEC-2026-CHN"])
        self.assertEqual({r["status"] for r in self.call("GET", "/conferences").json()}, {"planned", "ongoing", "concluded"})

    def test_views_match_raw_rows(self):
        """视图统计必须等于由明细逐条计算的结果，防止多表连接放大行数。"""
        actions = self.call("GET", "/actions").json()
        by_mechanism = {}
        for a in actions:
            by_mechanism.setdefault(a["mechanism_code"], []).append(a["progress_pct"])
        for m in self.call("GET", "/analytics/mechanism-radar").json()["mechanisms"]:
            values = by_mechanism.get(m["code"], [])
            self.assertEqual(m["action_count"], len(values))
            if values:
                self.assertAlmostEqual(m["scores"]["action_fulfillment"], sum(values) / len(values), delta=0.051)
        risks = self.call("GET", "/audit/risks", params={"risk_level": "red"}).json()
        self.assertEqual(risks["summary"]["red"], len(risks["items"]))
        self.assertEqual(risks["summary"]["total"], len(actions))
        kpi = self.call("GET", "/analytics/dashboard").json()["kpi"]
        self.assertEqual(kpi["action_count"], len(actions))
        self.assertEqual(kpi["red_risk_count"], sum(a["risk_level"] == "red" for a in actions))

    def test_all_catalog_queries_return_rows(self):
        queries = self.call("GET", "/queries").json()
        self.assertEqual(len(queries), 12)
        for q in queries:
            with self.subTest(q["title"]):
                result = self.call("GET", f"/queries/{q['id']}/run").json()
                self.assertTrue(result["rows"])
                self.assertEqual(list(result["rows"][0]), result["columns"])
                self.assertTrue(self.call("GET", f"/queries/{q['id']}/explain").json()["rows"])
        self.assertEqual(len(self.call("GET", "/queries/database").json()["tables"]), 16)

    def test_read_only_pages(self):
        """逐一打开各页面用到的只读接口，确认两种数据库下都不报错。"""
        for path in ("/auth/me", "/conferences/mechanisms", "/countries", "/agendas", "/docs", "/activities", "/audit/logs",
                     "/audit/risks", "/audit/alerts", "/china/initiatives", "/analytics/dashboard"):
            with self.subTest(path):
                self.assertTrue(self.call("GET", path, user="analyst").json())
        for conference in self.call("GET", "/conferences").json():
            self.call("GET", f"/conferences/{conference['id']}/trace", user="analyst")

    def test_china_overview(self):
        data = self.call("GET", "/china/overview").json()
        self.assertEqual(len(data["initiatives"]), 7)
        self.assertEqual(data["summary"]["hosted_count"], len(data["hosted"]))
        for item in data["initiatives"]:
            self.assertEqual(item["doc_count"], len(item["docs"]))

    # ---------- 五要素维护 ----------
    def _create_chain(self, code):
        conference = self.call("POST", "/conferences", 201, json={
            "mechanism_id": 1, "code": code, "title": "测试会议", "host_country_id": 1, "host_city": "北京",
            "start_date": "2027-03-01", "end_date": "2027-03-02"}).json()
        agenda = self.call("POST", "/agendas", 201, json={
            "conference_id": conference["id"], "code": "AG-1", "title": "测试议题", "domain": "数字AI"}).json()
        doc = self.call("POST", "/docs", 201, json={
            "agenda_id": agenda["id"], "doc_no": f"{code}-D1", "title": "测试成果", "adopted_date": "2027-03-02",
            "initiative_ids": [1, 7]}).json()
        action = self.call("POST", "/actions", 201, json={
            "outcome_doc_id": doc["id"], "code": "ACT-1", "title": "测试行动", "lead_agency": "测试机构",
            "due_date": "2020-01-01", "progress_pct": 10}).json()
        return conference, agenda, doc, action

    def test_full_chain_and_cascade(self):
        conference, agenda, doc, action = self._create_chain("T-CHAIN")
        self.assertEqual((action["status"], action["risk_level"]), ("delayed", "red"))
        tree = self.call("GET", f"/conferences/{conference['id']}/trace").json()
        self.assertEqual(tree["participants"][0]["role_type"], "host")
        self.assertEqual(len(tree["agendas"][0]["outcome_docs"][0]["initiatives"]), 2)

        self.call("PUT", f"/agendas/{agenda['id']}", json={"code": "AG-1", "title": "改名议题", "domain": "贸易金融"})
        self.call("PUT", f"/docs/{doc['id']}", json={"doc_no": "T-CHAIN-D1", "title": "改名成果", "adopted_date": "2027-03-02", "initiative_ids": [1]})
        self.call("PUT", f"/actions/{action['id']}", json={"code": "ACT-1", "title": "改名行动", "lead_agency": "另一机构", "due_date": "2099-01-01", "progress_pct": 10})
        tree = self.call("GET", f"/conferences/{conference['id']}/trace").json()
        node = tree["agendas"][0]["outcome_docs"][0]
        self.assertEqual((tree["agendas"][0]["title"], node["title"], len(node["initiatives"])), ("改名议题", "改名成果", 1))
        self.assertEqual((node["actions"][0]["lead_agency"], node["actions"][0]["risk_level"]), ("另一机构", "green"))

        self.call("DELETE", f"/conferences/{conference['id']}")
        self.call("GET", f"/conferences/{conference['id']}/trace", 404)
        self.assertNotIn(action["id"], [a["id"] for a in self.call("GET", "/actions").json()])

    def test_constraints_return_readable_messages(self):
        base = {"mechanism_id": 1, "code": "G20-2022-IDN", "title": "重复", "host_country_id": 1, "host_city": "北京",
                "start_date": "2027-01-01", "end_date": "2027-01-02"}
        self.assertIn("编号已存在", self.call("POST", "/conferences", 409, json=base).json()["detail"])
        self.call("POST", "/conferences", 422, json={**base, "code": "T-X", "end_date": "2026-01-01"})
        self.call("POST", "/conferences", 409, json={**base, "code": "T-X", "mechanism_id": 999})
        early = {"agenda_id": 1, "doc_no": "T-EARLY", "title": "过早的文件", "adopted_date": "2000-01-01"}
        self.assertIn("不能早于会议开始", self.call("POST", "/docs", 409, json=early).json()["detail"])
        self.call("POST", "/agendas", 422, json={"conference_id": 1, "code": "A", "title": "领域错误", "domain": "不存在"})

    # ---------- 参会国与活动 ----------
    def test_participants(self):
        self.call("POST", "/conferences/28/participants", 201, json={"country_id": 40, "role_type": "observer"})
        self.assertIn("已在参会名单", self.call("POST", "/conferences/28/participants", 409, json={"country_id": 40}).json()["detail"])
        self.call("DELETE", "/conferences/28/participants/40")
        self.assertIn("东道国", self.call("DELETE", "/conferences/28/participants/2", 409).json()["detail"])

    def test_activity_conflict_and_membership(self):
        item = {"conference_id": 30, "title": "测试活动", "activity_type": "side_event", "venue": "测试厅",
                "start_time": "2027-11-27T09:00:00", "end_time": "2027-11-27T10:00:00", "country_ids": [1, 5]}
        created = self.call("POST", "/activities", 201, json=item).json()
        self.assertEqual(len(created["countries"]), 2)
        overlap = {**item, "start_time": "2027-11-27T09:30:00", "end_time": "2027-11-27T11:00:00"}
        self.assertIn("已有其他活动", self.call("POST", "/activities", 409, json=overlap).json()["detail"])
        self.call("POST", "/activities", 201, json={**overlap, "start_time": "2027-11-27T10:00:00"})
        self.assertIn("必须是该会议的参会国", self.call(
            "POST", "/activities", 409, json={**item, "venue": "另一厅", "country_ids": [40]}).json()["detail"])
        self.call("PUT", f"/activities/{created['id']}", json={**item, "status": "confirmed"})
        self.call("DELETE", f"/activities/{created['id']}")

    # ---------- 进度、预警、审计 ----------
    def test_progress_trigger_and_alert_loop(self):
        conference, _, _, action = self._create_chain("T-ALERT")
        scan = self.call("POST", "/audit/risk-scan").json()
        self.assertGreaterEqual(scan["new_alerts"], 1)
        self.assertEqual(self.call("POST", "/audit/risk-scan").json()["new_alerts"], 0)
        mine = [a for a in self.call("GET", "/audit/alerts").json() if a["action_id"] == action["id"]]
        self.assertEqual((len(mine), mine[0]["handled_at"]), (1, None))

        updated = self.call("PATCH", f"/actions/{action['id']}/progress", user="diplomat", json={"progress_pct": 100, "note": "全部完成"}).json()
        self.assertEqual((updated["status"], updated["risk_level"], updated["last_updated_by"]), ("completed", "green", "diplomat"))
        latest = self.call("GET", f"/conferences/{conference['id']}/trace").json()["audit_timeline"][0]
        self.assertEqual((latest["action_type"], latest["actor_username"]), ("UPDATE_PROGRESS", "diplomat"))
        self.assertIn("全部完成", latest["detail"])
        mine = [a for a in self.call("GET", "/audit/alerts").json() if a["action_id"] == action["id"]]
        self.assertIsNotNone(mine[0]["handled_at"])

    def test_handle_alert_once(self):
        self.call("POST", "/audit/risk-scan")
        alert = next(a for a in self.call("GET", "/audit/alerts").json() if a["handled_at"] is None)
        self.call("POST", f"/audit/alerts/{alert['id']}/handle", json={"note": "已督办"})
        self.call("POST", f"/audit/alerts/{alert['id']}/handle", 409, json={"note": "重复处置"})

    # ---------- 导入、解析、导出 ----------
    def test_excel_import(self):
        content = self.call("GET", "/conferences/import/template").content
        workbook = load_workbook(BytesIO(content))
        workbook.active.append(["T-BAD", "NOPE", "机制错误", "", "CHN", "北京", "2026-01-01", "2026-01-02"])
        workbook.active.append(["T-BAD2", "G20", "日期错误", "", "CHN", "北京", "abc", "2026-01-02"])
        buffer = BytesIO()
        workbook.save(buffer)
        upload = lambda: self.call("POST", "/conferences/import/excel", files={"file": ("a.xlsx", buffer.getvalue())}).json()  # noqa: E731
        first = upload()
        self.assertEqual((first["created"], len(first["errors"])), (1, 2))
        self.assertEqual(upload()["skipped"], 1)
        self.call("POST", "/conferences/import/excel", 400, files={"file": ("a.xlsx", b"not excel")})

    def test_communique_parse_and_commit(self):
        parsed = self.call("POST", "/ai-parser/parse", json={"raw_text": COMMUNIQUE}).json()["parsed"]
        self.assertEqual((parsed["mechanism_code"], parsed["host_country_iso"], parsed["start_date"]), ("SCO", "KGZ", "2026-09-01"))
        result = self.call("POST", "/ai-parser/commit", json=parsed).json()
        self.assertGreater(result["action_count"], 0)
        self.call("POST", "/ai-parser/commit", 409, json=parsed)
        self.call("POST", "/ai-parser/commit", 422, json={**parsed, "code": "T-Y", "host_country_iso": "XXX"})
        self.assertFalse([c for c in self.call("GET", "/conferences").json() if c["code"] == "T-Y"])

    def test_rule_engine_keeps_every_clause(self):
        text = COMMUNIQUE + "\n各方将加强粮食安全合作。\n各方将深化反恐情报交流与安全合作。\n各方将扩大人工智能能力建设合作。"
        parsed = self.call("POST", "/ai-parser/parse", json={"raw_text": text}).json()["parsed"]
        titles = [a["title"] for g in parsed["agendas"] for d in g["outcome_docs"] for a in d["actions"]]
        self.assertEqual(len(titles), 5)
        self.assertEqual(len(set(titles)), 5)

    def test_deepseek(self):
        fake = FakeDeepSeek()
        self.addCleanup(fake.close)
        settings = get_settings()
        original = settings.DEEPSEEK_BASE_URL
        settings.DEEPSEEK_BASE_URL = fake.url
        self.addCleanup(setattr, settings, "DEEPSEEK_BASE_URL", original)
        self.addCleanup(llm_client.clear)
        good = "sk-test-0123456789abcd"

        # 权限、错误密钥不保存、密钥不回显
        self.call("PUT", "/ai-parser/config", 403, "diplomat", json={"api_key": good})
        self.assertIn("不接受", self.call("PUT", "/ai-parser/config", 422, json={"api_key": "sk-wrong-0123456789"}).json()["detail"])
        self.assertFalse(self.call("GET", "/ai-parser/config").json()["configured"])
        saved = self.call("PUT", "/ai-parser/config", json={"api_key": good, "remember": True})
        self.assertNotIn(good, saved.text)
        self.assertEqual((saved.json()["masked_key"], saved.json()["balance"]), ("sk-••••abcd", "9.90 CNY"))
        self.assertTrue(Path(os.environ["LLM_CONFIG_FILE"]).exists())
        self.call("PUT", "/ai-parser/config", json={"model": "deepseek-v4-pro"})  # 只换模型，不重填密钥
        self.assertFalse(Path(os.environ["LLM_CONFIG_FILE"]).exists())

        # 模型结果补齐占位后可以入库，两份不同公报的文号不冲突
        for extra in ("甲", "乙"):
            result = self.call("POST", "/ai-parser/parse", json={"raw_text": COMMUNIQUE + extra}).json()
            self.assertEqual(result["engine"], "DeepSeek deepseek-v4-pro")
            self.assertIn("牵头机构", result["notice"])
            self.assertEqual(self.call("POST", "/ai-parser/commit", json=result["parsed"]).json()["action_count"], 1)
        self.assertEqual(fake.last["thinking"], {"type": "disabled"})

        # 系统代理不通时自动改为直连
        dead = {"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": "", "no_proxy": ""}
        with mock.patch.dict(os.environ, dead), mock.patch.object(llm_client, "_use_proxy", True):
            result = self.call("POST", "/ai-parser/parse", json={"raw_text": COMMUNIQUE}).json()
            self.assertEqual(result["engine"], "DeepSeek deepseek-v4-pro")
            self.assertFalse(llm_client._use_proxy)

        # 联网生成：返回正文与去重后的来源；没搜到或没有来源时报错
        found = self.call("POST", "/ai-parser/search", json={"query": "上合组织比什凯克峰会"}).json()
        self.assertEqual((found["text"], len(found["sources"])), (COMMUNIQUE, 1))
        self.assertNotIn("response_format", fake.last)
        fake.cited = False
        self.assertIn("来源", self.call("POST", "/ai-parser/search", 422, json={"query": "某会议"}).json()["detail"])
        fake.found = "未找到"
        self.assertIn("没有搜到", self.call("POST", "/ai-parser/search", 422, json={"query": "某会议"}).json()["detail"])

        # 输出被截断或服务出错时改用内置规则，并说明原因
        for finish, status, reason in (("length", 200, "不完整"), ("stop", 402, "余额不足")):
            fake.finish, fake.status = finish, status
            result = self.call("POST", "/ai-parser/parse", json={"raw_text": COMMUNIQUE}).json()
            self.assertEqual(result["engine"], "内置规则引擎")
            self.assertIn(reason, result["notice"])

        self.assertFalse(self.call("DELETE", "/ai-parser/config").json()["configured"])
        self.call("POST", "/ai-parser/search", 422, json={"query": "上合组织比什凯克峰会"})

    def test_word_briefing_for_every_conference(self):
        for conference in self.call("GET", "/conferences").json():
            document = Document(BytesIO(self.call("GET", f"/export/briefing/{conference['id']}").content))
            self.assertIn("中国方案与多边合作", "\n".join(p.text for p in document.paragraphs))


if __name__ == "__main__":
    unittest.main()
