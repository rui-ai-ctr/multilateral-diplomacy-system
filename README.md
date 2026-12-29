# 多边外交视角下国际会议与外交活动管理系统

《数据库基础》三级项目，题目 3（多边外交 / 全球治理）。

系统管理“国际会议—参与国家—议题—成果文件—后续行动”全要素数据，支撑外交活动的组织协调与成果跟踪。

| 层次 | 技术 |
| :--- | :--- |
| 数据库 | MySQL 8.0 及以上（16 张表、5 个视图、9 个触发器、2 个函数、1 个存储过程、1 个定时事件） |
| 后端 | Python 3.12、FastAPI、SQLAlchemy 2.0 |
| 前端 | Vue 3、Element Plus、ECharts、WebGL 地球仪 |

## 启动（Windows）

1. 双击 `init_mysql.bat`，输入本机 MySQL 的 root 密码。脚本会建库、导入数据，并把连接信息写入 `.env`。
2. 双击 `start.bat`，浏览器自动打开 <http://127.0.0.1:8000>。

跳过第 1 步也能启动，此时使用内置 SQLite 演示库，功能相同，可作为现场备用方案。
要恢复初始数据，重新运行 `init_mysql.bat`（SQLite 则删除 `backend/local_diplomacy_v3.db`）。

也可以用 Navicat 依次运行 `db/init.sql`、`db/seed.sql`，再参照 `.env.example` 填写 `.env`。
Docker 用户执行 `docker compose up -d --build`，访问 <http://localhost:8080>。

### 公网部署

在全新的 Debian 服务器上放行 80、443 端口，以 root 执行 `bash deploy/setup.sh`。脚本会安装 Docker、导入 MySQL 数据、
生成随机密码并申请 HTTPS 证书。账号密码写在服务器的 `deploy/accounts.txt`，下面的演示密码在公网版上无效。

### 演示账号

| 用户名 | 密码 | 权限 |
| :--- | :--- | :--- |
| admin | Admin@2026 | 全部功能，可删除会议 |
| diplomat | Diplomat@2026 | 录入、修改、处置预警 |
| analyst | Analyst@2026 | 只读 |

## 功能

| 页面 | 内容 |
| :--- | :--- |
| 概览 | 会议规模、承诺进度、自转可拖动的主办国地球仪与“一带一路”走向示意、最急的三项 |
| 台账 | 会议增删改查、Excel 批量导入、Word 简报 |
| 溯源 | 会议→议题→成果→行动四级维护，参会国管理，审计时间轴 |
| 公报 | 粘贴公报自动拆解（DeepSeek 或内置规则），人工校对后单事务入库 |
| 机制 | 十个多边机制五维对比 |
| 风险 | 红黄绿灯、巡检存储过程、预警处置、审计日志 |
| 活动 | 外交活动日程，时间地点冲突校验 |
| 中国方案 | 中国理念与全球倡议在多边成果中的落地情况 |
| 查询 | 12 条核心 SQL 现场运行与执行计划，ER 图 |

### 接入 DeepSeek（可选）

用 admin 登录，点“公报解析”页右上角的“引擎设置”，填写 [DeepSeek 密钥](https://platform.deepseek.com/api_keys)，点“验证并连接”。
不填也能解析，此时由内置规则引擎直接生成结果；DeepSeek 调用失败时也会自动改用内置规则，并在页面写明原因。

| 接口 | 作用 | 权限 |
| :--- | :--- | :--- |
| `GET /api/ai-parser/config` | 当前引擎、模型与密钥末 4 位 | 登录用户 |
| `PUT /api/ai-parser/config` | 验证并保存密钥、模型、深度思考 | admin |
| `DELETE /api/ai-parser/config` | 移除密钥，改用内置规则 | admin |
| `POST /api/ai-parser/search` | 联网搜索会议，返回材料正文与来源（需接入 DeepSeek） | 登录用户 |
| `POST /api/ai-parser/parse` | 解析公报 | 登录用户 |
| `POST /api/ai-parser/commit` | 校对后入库 | admin、diplomat |

勾选“记住密钥”会把密钥以未加密文件存到用户目录的 `.multilateral-diplomacy/deepseek.json`，不会进入项目文件夹。

## 目录

```text
db/        init.sql 建库，seed.sql 数据，queries.sql 核心查询
backend/   app/ 接口代码，tests/ 自动测试
frontend/  src/ 页面代码，dist/ 构建结果
docs/      数据库设计说明、验收演示手册、ER 图
scripts/   数据库初始化脚本
```

## 测试

```powershell
cd backend
.venv\Scripts\python -m unittest -v
```

## 数据说明

会议名称、时间、地点与成果文件依据外交部、联合国、各机制官网及新华社公开报道整理。
履约进度、截止日期、牵头机构和活动具体时刻为教学演示设定，不代表官方进展。
