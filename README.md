# 塔罗随读（AI Tarot）

AI 塔罗牌解读与自我反思平台。当前仓库规格定义见 `SPEC.md`，Codex 工作规则见 `AGENTS.md`。

## 状态
Phase 0–5 已实现；Phase 6 的 RAG 工程实现已接入：版本化知识库、幂等导入、结构过滤、全文/可选向量检索、引用快照及前端展示。真实 `deepseek-flash` 已完成 30 条首轮生成和两轮定向复测，30 条均至少有一份成功输出，但不是单次全量 30/30 通过。AI 辅助评阅为 21 条可用、9 条需谨慎，平均分 4.30/5；真人审核和事实臆造量化仍未完成。

各阶段测试记录见 `docs/TESTING.md`，逐条真实生成评阅见 `docs/EVALUATION_REVIEW_ZH.md`。mock 自动化测试与真实生成评估是不同证据。历史列表/删除、多轮追问与生产部署尚未实现；按 AI 自主开发的工程目标可带着已登记的内容风险接续 Phase 7，但 Phase 6 尚不能标记为全面质量验收通过。

## 本地启动
已验证环境：Python 3.11.9、Node.js 24.19.0、npm 11.17.0、PostgreSQL 17.6。后端 Python 依赖使用 `backend/requirements.lock` 锁定，前端使用 `frontend/package-lock.json`。

在 PyCharm 中可用两个终端分别运行后端和前端。只体验牌库、匿名抽牌和详情时，可在下方命令中将 `DATABASE_URL` 改为 `sqlite:///./tarot-local.db`，直接用本地文件数据库（在 backend 目录执行，`.db` 文件不提交）。牌图和中文牌义随前端提供，浏览与抽牌无需模型配置。

PowerShell 后端命令（在仓库根目录）：

```powershell
py -3.11 -m venv backend/.venv
cd backend
.venv/Scripts/python -m pip install -r requirements.lock
$env:DATABASE_URL = "postgresql+psycopg://tarot:change_me@127.0.0.1:5432/ai_tarot"
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.scripts.seed_cards
.venv/Scripts/python -m uvicorn app.main:app --reload
```

运行以上命令前，须自行准备已安装 pgvector 扩展文件的 PostgreSQL 数据库及有迁移权限的账户，按实际值修改示例连接串。0004 在 public 安装 vector 扩展，需相应权限；管理员可预先执行 `CREATE EXTENSION vector WITH SCHEMA public`。不要对含有用户资料的数据库执行 `alembic downgrade base`，它会删除本项目业务表。启动时不会自动建表、迁移或导入种子。

后端健康检查：`http://127.0.0.1:8000/health/live` 不依赖数据库，`http://127.0.0.1:8000/health/ready` 检查连接，失败返回脱敏 503；不验证迁移和种子。后端只读取进程环境变量，不自动读取 `.env`。升级已有安装须重新安装 `requirements.lock`，并运行 `alembic upgrade head` 到 `0004`；保留现有记录。

另开终端启动前端：

```powershell
cd frontend
npm ci
npm run dev
```

打开 Vite 输出的本地地址，默认 `http://127.0.0.1:5173`。若 Windows 保留了该端口导致 EACCES，可使用 `npm run dev -- --port 15173`；本次 Docker 启动后使用 15173 验证成功。

Vite 默认将 `/api` 与 `/health` 代理到 `http://127.0.0.1:8000`。若 8000 端口无法绑定，后端改用 `--port 18000`，并在启动前端前设置 `$env:API_PROXY_TARGET='http://127.0.0.1:18000'`。打开 `/#/new` 即可抽牌，`/#/readings/{id}` 在当前标签页的有效会话内恢复快照与解读。历史列表留待 Phase 7。

## 资料与数据安全

牌库按中文展示 78 张历史插图和 156 段现代中文释义。释义随版本发布，由 AI 辅助编写，以牌面象征和历史资料为参考，可在无模型、无网络的情况下浏览。英文摘录和书目可展开核对。逐牌图源、许可状态、版本和哈希见 `data/tarot_sources.md`。

种子命令可重复执行，仅插入缺失条目，不覆盖已有数据。资料更新需要单独审核和显式迁移。Reading 创建在同一事务保存牌阵、牌义、来源版本、方向、牌位和抽牌算法时间；牌库更新不改变历史快照。未来删除沿用物理删除/子记录级联策略。

## 访客会话和抽牌

首次抽牌前，浏览器会自动向服务端申请匿名会话，无需邮箱、密码或账号。随机凭证只存于当前标签页，数据库保留其哈希，默认 24 小时过期。同标签页刷新可回看，独立标签页或浏览器不能通过分享链接查看。旧账号的记录保留在数据库，现有界面无法通过原账号回看。

创建 Reading 必须带 `Idempotency-Key`（1–128 位字母数字、下划线或连字符）。同用户同键同参数返回原记录；不同参数返回 409；重新抽牌须使用新键创建新记录。服务端使用 `secrets` 无放回抽牌，独立随机正逆位；客户端无法指定牌面、方向或 user_id。详情和 interpret 均按所有者校验，他人记录返回 404。

## 基础 AI 解读

`backend/app/llm.py` 的异步 `ModelAdapter` 可替换。内置适配器通过 HTTPX 调用 OpenAI 兼容的 `/chat/completions`，无自动下载、无内置生产 mock。按实际服务设置 `LLM_PROVIDER=openai_compatible`、`LLM_BASE_URL`（通常含 `/v1`）、`LLM_MODEL` 及可选 `LLM_API_KEY`。Qwen3-0.6B 可由兼容服务提供，但其安装、JSON 格式支持、上下文容量和质量尚未实测。

仅用户点击生成时发送问题、背景、牌面和对应方向的历史摘录，页面事先告知数据处理范围。系统提示词独立于不可信资料。输出经 Pydantic 与牌位/方向/来源一致性校验，历史牌义须逐字保留来源摘录；背景解释标为 AI 生成。没有模型配置时 interpret 返回 503，浏览、抽牌和快照仍可用。

解读经 `load_context → retrieve_knowledge → build_context → generate_interpretation → validate_interpretation → persist_result` 执行；仅输出校验失败时进入一次 `repair_interpretation`，随后重新校验。一次请求最多调用生成模型两次，可能产生相应费用；超时或供应商故障直接失败，不自动重试。检索、初次生成和修复共享 `LLM_TIMEOUT_SECONDS` 的总流程预算，模型适配器仍有单次 HTTP 超时和输出 token 限制。修复使用原上下文与安全错误码，不把模型草稿当作指令。

失败状态允许显式重试原记录；已成功结果直接复用（风格修改不触发重新生成）。所有分支都不重抽牌。运行记录保存模型名、提示版本、节点名、模型调用次数、修复次数、耗时、安全错误码与累计可用 token 计数，不保存提示词、密码、密钥或原始错误。进程崩溃后，超过 `LLM_TIMEOUT_SECONDS + 30` 秒的运行可由原接口恢复；旧响应不能覆盖新运行。

LangGraph 版本锁定为 1.2.19，源码在 `backend/app/agent/`。没有 checkpoint 或共享对话状态，显式禁用外部 tracing；框架不会将问题、背景和模型草稿上传到 LangSmith。Phase 6 新增 0004：知识文档、切片与 readings.interpretation_sources；旧结果仍复用，新的引用随解读保存。

默认每分钟限制为每 IP 签发会话 20 次、每访客新抽牌 10 次、每访客解读运行 5 次（`MODEL_REQUESTS_PER_MINUTE`，每运行最多两次生成模型调用）。同访客同时最多一个解读，每 API worker 全局最多两个解读运行。会话 IP 限流与全局模型并发目前按单 worker 使用，多实例统一限流留在 Phase 8。

## RAG 与知识库

默认 `RAG_ENABLED=false`，仍可使用原快照牌义生成基础解读。启用前在 backend 运行 `.venv/Scripts/python -m app.scripts.ingest_knowledge`：从现有受完整性校验的牌库导入一个历史文档、156 个正逆位切片；重复执行不覆盖已有资料。没有网络抓取或新生成牌义。

设置 `RAG_ENABLED=true` 后，先按原牌 ID、方向、版本和来源哈希过滤，再以 PostgreSQL 英文全文检索排序。未配置 Embedding 时不调用向量服务。当前资料仅有逐牌历史摘录；空索引或未匹配的旧版本继续使用原快照资料，页面区分结构化牌义与已检索切片，不声称有额外证据。`RAG_TOP_K` 限制索引候选（1–20），必要的原牌结构化资料保留；去重后的摘录上限 16000 字符，完整模型提示上限 64000 字符。

向量检索可选：独立配置 `EMBEDDING_PROVIDER=openai_compatible`、`EMBEDDING_BASE_URL`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSIONS`（1–2000）和可选密钥；不完整配置会明确报错。运行 `.venv/Scripts/python -m app.scripts.ingest_knowledge --embed` 建立向量。改变服务、模型或维度时，显式执行 `--rebuild-embeddings`；生成全部向量后才原子写入，不混用不同配置的向量。检索只向该服务发送问题，不发送背景；生成模型与向量服务可能分别处理资料，页面会告知。HTTP 不自动重试、无重定向、禁用系统代理，向量长度/有限值与响应大小受限。配置后服务故障使解读失败，可保留原牌重试。

运行 `.venv/Scripts/python -m app.scripts.evaluate_rag` 评估 `data/evaluation_cases.jsonl`。30 条固定问题覆盖爱情、人际、事业、学习、成长，保存预期来源 ID 和摘录哈希；目前全部标为待人工审核。报告仅测结构检索，模型引用有效率、事实臆造与人工质量分数保持空值；不能将该召回结果当作生成质量或中文语义检索质量。

### 生成质量评估（Phase 6 待验收）

固定用例生成评估脚本包含输入来源预检、原牌快照核对、报告防覆盖与中文离线阅读。首次 `deepseek-flash` 全量报告为 24/30 成功；六条失败经两轮定向复测均获得成功样本，三轮共 40 次请求、30 次成功，不能合并声称为单次全量通过。30 条 AI 辅助评阅平均 4.30/5，其中 21 条可用、9 条需谨慎，尚无真人评分；不代表 Phase 6 全面质量验收通过。中文结果见 [首次生成评估报告](data/evaluation_generation_report.zh.md)，复测证据保留在 `data/evaluation_generation_retry_20261114.json` 和 `data/evaluation_generation_retry_diagnostic_20261114.json`，逐条评级与来源边界见 [中文评阅](docs/EVALUATION_REVIEW_ZH.md)。

在 backend 目录可离线转换已有报告，无需模型配置，不产生调用费用：

```powershell
.venv/Scripts/python -m app.scripts.evaluate_generation --render-report ../data/evaluation_generation_report.json --output ../data/evaluation_generation_review.zh.md
```

如需新一轮生成，在进程环境中设置实际服务的 `LLM_BASE_URL`、`LLM_MODEL`、可选 `LLM_API_KEY` 与 `RAG_ENABLED=true`，再执行 `.venv/Scripts/python -m app.scripts.evaluate_generation --limit 1`。脚本不自动加载 `.env`；会调用配置的真实服务并可能收费，每条最多两次调用。使用临时 SQLite，不访问应用数据库；该脚本不支持配置向量服务。省略 `--limit` 运行全部 30 条，也可重复传入 `--case-id rag-02` 选择条目，两种选择方式不能混用。默认生成带 UTC 时间戳的新报告，已有输出文件一律拒绝覆盖。

新报告保存输入快照、用例文件与系统提示哈希；旧报告缺少这些证据，中文转换按当前用例补充问题。`model_schema_rate`、`model_citation_rate` 和 `position_consistency_rate` 均沿用端到端校验成功数/总尝试数，不能作为三个独立质量测量。真人评分与事实臆造评分须另行评阅。

## 检查命令

```powershell
cd backend
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m pytest

cd ../frontend
npm run lint
npm run typecheck
npm test
npm run build
```

默认数据库测试使用临时 SQLite。真实 PostgreSQL 测试须设置专用 `TEST_DATABASE_URL`，测试自动创建/删除随机 schema，完整命令与结果见 `docs/TESTING.md`。在仓库根目录另可运行 `backend/.venv/Scripts/python -m ruff check backend scripts` 检查资料构建脚本。

## 开发流程
1. 阅读 `AGENTS.md` 和 `SPEC.md`。
2. 从 Phase 0 开始，完成一个阶段后运行测试。
3. 更新 API 文档、部署说明和阶段状态。
4. 不要把未实现功能标记为完成。

## 文档
- `SPEC.md`：完整产品和工程规格。
- `docs/IMPLEMENTATION_PLAN.md`：实施顺序和阶段验收。
- `docs/API.md`：API 契约摘要。
- `docs/AI_WORKFLOW.md`：LangGraph 与 RAG。
- `docs/TESTING.md`：测试规格。
- `docs/DEPLOYMENT.md`：部署与恢复。
