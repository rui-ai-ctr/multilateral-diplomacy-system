# 多边外交视角下国际会议与外交活动管理系统（V2.0 单兵高分升级版）

> **技术栈**：Vue 3 + Vite + Pinia + Element Plus + ECharts 5（离线世界地图） + Python FastAPI + SQLAlchemy 2.0 + MySQL 8 + python-docx + OpenAI 兼容 LLM 拆解引擎 + Docker Compose

---

## 一、项目简介

本系统面向**多边外交与全球治理**场景，围绕国际组织、多边峰会与外交活动的全生命周期管理需求，构建了“**多边机制 → 国际会议 → 核心议题 → 成果文件 → 落实行动**”五要素全链路闭环。系统同时支持：
- **全球治理可视化大屏**：全屏深色外交蓝风格，离线内置世界地图 GeoJSON，展示全球会议主办热力、机制分布、议题热度与履约率 KPI。
- **四级树状全链路溯源**：从会议下钻至议题、成果文件与落实行动，支持滑块实时调节落实进度、联动触发审计日志、查看审计时间轴，并一键导出标准化 **Word 外交简报**（`.docx`）。
- **AI 公报智能拆解台**：粘贴会议公报/联合声明文本，调用 OpenAI 兼容大模型（未配置 Key 时自动降级为内置外交公报语义规则引擎）生成结构化 JSON 预览，并支持**单事务一键入库**。
- **多边机制五维量化雷达对比**：从议题覆盖度、成果产出率、行动履约率、参与广度、风险可控度五个维度量化对比 G20、BRICS、APEC、SCO、UN 等多边机制。
- **红黄绿灯风险中心与审计闭环**：基于 MySQL 8 双触发器、3 个业务视图与存储过程 `sp_refresh_action_risks`，实现行动逾期/滞后自动预警与全链路操作留痕。

---

## 二、系统架构

```mermaid
flowchart LR
    U[浏览器 / 答辩大屏] --> N[Nginx / Vue 3 + ECharts 5]
    N -->|/api/*| B[FastAPI + SQLAlchemy 2.0 + RBAC]
    B --> DB[(MySQL 8: 表/索引/双触发器/3视图/存储过程)]
    B --> AI[AI 公报拆解服务<br/>OpenAI 兼容 API / 内置规则引擎]
    B --> DOC[python-docx 简报生成 & openpyxl 导入]
```

---

## 三、五要素业务闭环

```text
[1. 多边机制 Mechanisms]  (G20 / BRICS / APEC / SCO / COP / UNGA / ASEAN / FOCAC)
        │
        ▼
[2. 国际会议 Conferences] ──(多对多)──► [国家库 Countries]
        │
        ▼
[3. 核心议题 Agendas]     (气候治理 / 数字经济 / 粮食安全 / 金融改革 / 互联互通 ...)
        │
        ▼
[4. 成果文件 OutcomeDocs] (领导人宣言 / 联合公报 / 行动计划 / 倡议协议)
        │
        ▼
[5. 落实行动 ActionItems] ──(双触发器 & 存储过程)──► [审计日志 AuditLogs & 红黄绿灯风险预警]
```

---

## 四、一键启动与本地运行

### 1. Docker 一键启动（生产/答辩推荐）
```bash
cp .env.example .env
docker compose up -d --build
```
启动完成后访问：
- 前端可视化大屏与管理台：`http://localhost:8080`
- 后端 Swagger API 文档：`http://localhost:8000/docs`

### 2. 无 Docker 本地开发/演示启动（SQLite 自动建库并导入 16 场真实会议）
```powershell
# 1) 启动后端
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2) 启动前端
cd frontend
npm run dev
```

---

## 五、默认测试账号（RBAC 权限分级）

| 角色 | 用户名 | 密码 | 权限范围 |
| :--- | :--- | :--- | :--- |
| 系统管理员 (`admin`) | `admin` | `Admin@2026` | 全模块读写、AI 入库、风险巡检存储过程触发、审计日志查看、Excel 批量导入 |
| 外交官 (`diplomat`) | `diplomat` | `Diplomat@2026` | 会议/议题/成果/行动维护、进度更新、AI 拆解入库、Word 简报导出 |
| 研究分析员 (`analyst`) | `analyst` | `Analyst@2026` | 全局大屏、全链路溯源、机制雷达对比、简报导出、风险看板只读 |

---

## 六、答辩演示路径（建议 5 分钟高分动线）

1. **登录与大屏首秀**（`/login` → `/dashboard`）：以 `admin` 登录，展示全屏外交蓝全球治理大屏、离线世界地图热力与 KPI 指标。
2. **会议台账与批量导入**（`/conferences`）：按机制/年份筛选 16 场真实国际会议，演示下载模板与 Excel 批量导入。
3. **四级树状全链路溯源 + 实时联动 + Word 导出**（`/trace`）：展开“峰会 → 议题 → 成果文件 → 落实行动”，拖动进度滑块观察状态实时变化与右侧审计时间轴自动追加记录，点击“导出外交简报（Word）”下载 `.docx` 文件。
4. **AI 公报智能拆解与单事务入库**（`/ai-parser`）：粘贴一段真实峰会公报（支持一键填入示例），点击“智能拆解”预览结构化 JSON，点击“确认单事务入库”后立即在会议台账与溯源树中可见。
5. **多边机制五维雷达对比**（`/radar`）：勾选 2–4 个多边机制实时叠加对比五维治理能力。
6. **红黄绿灯风险中心与存储过程巡检**（`/audit-risk`）：点击“一键触发风险巡检（存储过程）”，实时刷新红/黄/绿灯分布与操作审计日志。
