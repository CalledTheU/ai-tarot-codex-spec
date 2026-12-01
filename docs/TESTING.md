# 测试规格

## 抽牌结果页

前端 `npm run lint`、`npm test`（16 项）和 `npm run build` 通过。桌面 Edge 与 Playwright 联调验证五张牌面实际加载、逆位旋转 180 度、牌义展开及刷新恢复。联调使用临时 SQLite。

## 中文牌库与免登录体验（2026-12-01）

全量回归使用 `python -m pytest -q --tb=short`。临时 PostgreSQL 17.8 加 pgvector 0.8.1 共 **155 passed**，默认临时 SQLite 共 **153 passed、2 skipped**，跳过 PostgreSQL 行锁测试。覆盖访客发证、凭证哈希及过期、不同访客隔离、旧端点及旧凭证失效、抽牌幂等、解读重试沿用原牌。后端 Ruff format/check 和 pip check 通过。

前端 `npm run lint`、`npm test` 和 `npm run build` 通过，**16 passed**。核对 78 张牌图与历史 HTML 卡名、清单哈希及构建产物逐一对应，78 张牌都有两段中文释义。Edge 和 Playwright 实际联调验证牌图加载、默认中文及展开原文、390px 宽无横向溢出、首次免登录抽牌、同标签页刷新恢复、第二访客 404，以及旧注册和登录端点返回 404。同次联调使用独立临时 SQLite，无真实模型调用。

以下带日期的旧测试记录包含当时的账号流程，用于追溯。

## Phase 6 真实生成复测与 AI 辅助评阅（2026-11-14）

在保留首次全量 `data/evaluation_generation_report.json` 不变的前提下，使用真实 `deepseek-flash` 仅复测原失败六条。`evaluation_generation_retry_20261114.json` 记录 rag-12、rag-29 成功，rag-02、rag-16、rag-23、rag-30 仍为 `MODEL_UNAVAILABLE`；`evaluation_generation_retry_diagnostic_20261114.json` 记录剩余四条全部成功。两份报告均有对应 `.zh.md` 离线中文阅读版。首次全量与两轮定向复测共 40 次评估请求，30 次成功、10 次失败；30 条均至少有一份成功输出，**不能表述为单次全量 30/30 通过**。

对 rag-02 的独立原始 HTTP 诊断曾返回 200、`finish_reason=stop`，说明该用例并非确定性失败。旧报告没有原始 HTTP 状态、结束原因或响应正文元数据，无法判断历史失败究竟是暂时性供应商故障、截断或其他适配错误。图工作流现仅对白名单 `MODEL_UNAVAILABLE`、`MODEL_NOT_CONFIGURED`、`MODEL_RESPONSE_TOO_LARGE`、`MODEL_INCOMPLETE` 保留具体安全错误码，未知异常仍统一为 `MODEL_UNAVAILABLE`；新增对应 mock 测试。诊断增强后的四条复测全部成功，因此没有捕获到新的失败原因，不能声称故障已修复。

六条复测成功输出均离线重新通过 Pydantic Schema、牌位、方向、来源 ID 与原文校验。逐方向 `expected_excerpt_sha256` 和正逆位联合 `reference.excerpt_sha256` 分别核对通过；两者不是同一口径。30 条最新成功输出的 AI 辅助评阅为 **21 条可用、9 条需谨慎、平均分 4.30/5**，详见 `docs/EVALUATION_REVIEW_ZH.md`。主要风险为现代解释超出短摘录的语义支持，尤其 rag-20 缺少必要正位上下文。AI 评分没有写入 `human_quality_score`，人工审核数仍为 0，事实臆造没有量化分数。

真实复测命令在 backend 目录、已从根目录 `.env` 显式加载进程环境且设置 `RAG_ENABLED=true` 后执行；脚本本身不读取 `.env`，每个输出均必须是不存在的新文件：

```powershell
.venv/Scripts/python -m app.scripts.evaluate_generation --case-id rag-02 --case-id rag-12 --case-id rag-16 --case-id rag-23 --case-id rag-29 --case-id rag-30 --output ../data/evaluation_generation_retry_20261114.json
.venv/Scripts/python -m app.scripts.evaluate_generation --case-id rag-02 --case-id rag-16 --case-id rag-23 --case-id rag-30 --output ../data/evaluation_generation_retry_diagnostic_20261114.json
.venv/Scripts/python -m app.scripts.evaluate_generation --render-report ../data/evaluation_generation_retry_20261114.json --output ../data/evaluation_generation_retry_20261114.zh.md
.venv/Scripts/python -m app.scripts.evaluate_generation --render-report ../data/evaluation_generation_retry_diagnostic_20261114.json --output ../data/evaluation_generation_retry_diagnostic_20261114.zh.md
```

本次实际回归：图工作流与生成评估相关测试 **26 passed**；默认 SQLite 全量 **154 passed, 2 skipped**，仅两项 PostgreSQL 行锁测试跳过；前端 **15 passed**，lint/typecheck/build 通过；后端 Ruff format/check、`git diff --check` 通过。既有 Starlette/AnyIO 弃用警告仍存在。本轮没有重跑 PostgreSQL；2026-11-13 的 **155 passed** 保留为前次真实 PostgreSQL 记录。

本轮初次 `pip check` 实际报告 SQLAlchemy 的 `greenlet` 未安装，不能沿用此前通过结论。已在虚拟环境安装并在 `requirements.lock` 锁定 `greenlet==3.2.4`，最终 `pip check` 输出 `No broken requirements found.`。

未运行：真实 Embedding、浏览器联调、部署恢复和新的单次 30 条全量生成。未进行真人内容评分，未把 AI 辅助评阅标记为人工验收。按 AI 自主开发的工程目标可接续 Phase 7，但 Phase 6 仍不标记为全面质量验收通过。

## Phase 6 评估工具接续（2026-11-13）

保留 CodeBuddy 的两个原始生成报告；本次没有调用外部生成模型或向量服务。完整报告元数据记载 deepseek-flash、30 条、24 成功、6 条 MODEL_UNAVAILABLE、两次修复、32 次调用。失败条目为 rag-02、rag-12、rag-16、rag-23、rag-29、rag-30。原报告未保存完整输入/请求配置，不能仅凭错误码确认失败根因或重现远程运行。本次将 24 份成功输出与当前固定用例重新做 Schema、牌位/方向、来源 ID 与摘录校验，全部通过；这是离线输出复核，不是新的模型测试，也不是内容质量验收。

本次补齐生成评估工具：调用模型前检查完整评估集与牌库来源；记录输入快照、用例/系统提示哈希与超时/输出设置；核对生成和修复后原牌快照；用合成用户与临时数据库隔离；原子发布报告且拒绝覆盖旧证据；离线输出中文 Markdown，并使用安全围栏展示不可信模型文字。输入用例审核计数与生成结果人工审核分开，未评分项保持空值。旧报告字段沿用兼容名称，但 schema/citation/position 三项比例都表示全部自动校验后的端到端成功率，不是独立能力评分。

新增评估测试共 **11 passed**，覆盖真实业务流水线配 mock、单次修复失败、来源篡改预检、非法输入/选择、报告防覆盖、中文转换保留失败和不可信文字、输入审核不冒充答案审核。全量默认 SQLite **153 passed, 2 skipped**（PostgreSQL 行锁测试）；前端 `npm run lint`、`npm test`、`npm run build` 通过，**15 passed**，lint 和 build 均包含 TypeScript 检查。后端 Ruff format/check、pip check 通过。既有 Starlette/AnyIO 弃用警告仍存在。

命令在 backend 执行：

```powershell
.venv/Scripts/python -m pytest tests/test_generation_evaluation.py -q --tb=short
.venv/Scripts/python -m pytest -q --tb=short
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m pip check
.venv/Scripts/python -m app.scripts.evaluate_generation --render-report ../data/evaluation_generation_report.json
```

最后一条已生成 `data/evaluation_generation_report.zh.md`，再次转换须传新的 `--output`。真实生成所需环境配置见 README，脚本不会加载 `.env`。下一次可显式选择上述失败 ID，保留原报告和完整分母，不得把部分复测当成 30 条全量通过。

PostgreSQL 首轮全量为 **154 passed, 1 failed**：图工作流测试使用普通词 secret 识别草稿泄露，随机合法牌义中的 “secret service” 触发误报。已改为仅注入模型草稿的专用 canary，并对修复提示和诊断检查该标记；保留原上下文完全相等的断言。

修正后全量 PostgreSQL **155 passed**；SQLite 图工作流与生成评估复跑 **25 passed**。数据库使用本次新建的 `tarot-phase6-review-20261113` 临时容器，镜像 `pgvector/pgvector:0.8.1-pg17`，实际 PostgreSQL 17.8 / vector 0.8.1；只绑定 127.0.0.1:13400，无用户数据或挂载卷。设置 `TEST_DATABASE_URL=postgresql+psycopg://tarot_test@127.0.0.1:13400/tarot_test` 后执行同一全量 pytest；测试仍按随机 schema 隔离。验收后停止并自动删除该容器。最终后端 Ruff format/check 和 `git diff --check` 通过。

未验证：真实 Qwen、Embedding 服务、30 条生成人工质量/事实臆造评分、浏览器联调及部署恢复。未自动将任何用例改为已人工审核，也未进入 Phase 7。

## Phase 6 工程验收（2026-11-05）

最终全量结果：真实 PostgreSQL **144 passed**；SQLite **142 passed, 2 skipped**（两项 PostgreSQL 行锁测试）；前端 **15 passed**。锁文件依赖安装与 pip check、后端 Ruff format/check、前端 lint/typecheck/build、git diff --check 通过。测试仍有一项既有 Starlette/AnyIO 弃用警告。本阶段工程与自动化验收完成，30 条用例人工审核和真实模型质量验收未完成，不能宣称 Phase 6 全面验收或 V1.1 已完成。

新增覆盖：0004 迁移往返/模型一致性/旧数据保留；知识库首次导入一个文档和 156 个切片、重复导入零写入、不覆盖已有资料、级联删除；所有 78 张牌的双方向检索、来源版本/哈希/摘录匹配、空索引退回原快照、空过滤不全库检索、top_k、上下文上限、伪造/错方向引用拒绝、篡改片段拒绝；Embedding HTTP 合约、维度/非有限值/零向量/布尔值拒绝、供应商故障、密钥 repr 隐藏、配置完整性、重建指纹隔离、向量批次失败不部分写入；真实 pgvector 余弦查询；检索故障跳过生成、引用随结果保存、删除知识库后缓存与刷新仍恢复同一来源。既有认证、所有权、失败修复与不重抽牌测试继续通过。

命令（backend 目录，复用本地 Python 3.11.9 虚拟环境）：

```powershell
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip check
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m ruff check .
.venv/Scripts/python -m pytest -q --tb=short
$env:TEST_DATABASE_URL='postgresql+psycopg://tarot_test@127.0.0.1:13400/tarot_test'
.venv/Scripts/python -m pytest -q --tb=short
Remove-Item Env:TEST_DATABASE_URL
```

真实实例为本次新建、无用户数据和已有卷的 `pgvector/pgvector:0.8.1-pg17` 临时容器，实际 PostgreSQL **17.8**、vector 扩展 **0.8.1**；镜像摘要见 DEPLOYMENT.md。只绑定本机 13400，trust 仅用于隔离测试。测试使用随机 schema；为访问 vector，search_path 加入 public，同时显式指定各测试 schema 的 Alembic 版本表并按 schema 检查表。

首次将随机 schema 测试与 public 内的临时 CLI 验证并行时，发现 Alembic 会读取可见的 public 版本表，导致错误跳过迁移及后续表不存在；随后修复版本表绑定和表枚举隔离，在重建的同一专用容器重新运行全部测试通过。受影响数据仅存在于本次临时容器，未访问用户数据库。另修正评估集的 Fortitude/The Last Judgment slug，初次失败未计为通过。

CLI 在该临时实例的 public schema 实际执行：

```powershell
$env:DATABASE_URL='postgresql+psycopg://tarot_test@127.0.0.1:13400/tarot_test'
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.scripts.seed_cards
.venv/Scripts/python -m app.scripts.ingest_knowledge
.venv/Scripts/python -m app.scripts.ingest_knowledge
.venv/Scripts/python -m app.scripts.evaluate_rag
```

迁移成功，牌库首次 78/4；知识库首次 documents=1/chunks=156、第二次 0/0。最终全量测试后再次运行导入仍为 0/0，固定评估仍为 cases=30、indexed_recall=1.0、orientation_errors=0（该次 elapsed_ms=155）。这是按固定原牌与方向的结构召回；未测语义相关性提升。human_reviewed=0，model_schema_rate/model_citation_rate/hallucination_score/human_quality_score 均为 null。期望来源 ID 与摘录哈希固定在 JSONL，不能由测试结果冒充人工审核。

frontend 目录实际运行 `npm run lint`、`npm run typecheck`、`npm test`、`npm run build`。组件测试验证恢复后引用显示实际保存的来源、版本、许可和检索标记，不显示未引用来源；没有因此调用模型。根目录执行 `git diff --check`。

未运行：真实 Qwen 生成、真实 Embedding 服务、人工来源/质量/事实臆造评分、本阶段浏览器联调、性能/负载与部署恢复。向量适配器用 HTTP mock 测试，向量数据库查询在真实 pgvector 执行；不是实际向量模型质量验收。当前仅 156 段历史英文资料，全文使用 english，不宣称中文语义效果。原 scripts/build_catalog.py 未改，Phase 5 已记录的脚本格式问题不在本阶段修复。

## Phase 5 验收（2026-11-03）

真实 PostgreSQL 17.6 全量后端 **120 passed**；默认临时 SQLite **118 passed, 2 skipped**，跳过的两项为 PostgreSQL 行锁并发测试。前端代码未改，回归 **15 passed**。后端目录 Ruff format/check、依赖安装与 pip check，以及前端 lint/typecheck/build 均通过。最终扩大格式检查至 `../scripts` 时，未修改的 `scripts/build_catalog.py` 被报告需要格式化，此项未通过，未在本阶段修改该脚本；扩大范围的 lint 通过。仍有一项既有 Starlette/AnyIO 弃用警告。

新增图工作流测试覆盖：成功路径；JSON、来源或方向错误后的单次修复；修复仍无效、供应商错误和超时；两次调用共享总超时；取消后释放并发槽；节点异常；保存失败；旧 Phase 4 完成结果复用；请求上下文隔离；并发完成后直接复用。检查递归上限、无 checkpointer/store、禁用外部 tracing。模型入口断言无数据库事务；失败、修复和显式重试后，原 ReadingCards 与牌面/牌阵快照保持一致。修复提示不包含原始错误草稿，诊断仅保留脱敏错误码和允许的用量字段。

实际运行命令（后端 cwd 为 backend）：

```powershell
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip check
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m ruff format --check . ../scripts
.venv/Scripts/python -m ruff check . ../scripts
.venv/Scripts/python -m pytest -q
$env:TEST_DATABASE_URL='postgresql+psycopg://tarot_test@127.0.0.1:13400/tarot_test'
.venv/Scripts/python -m pytest -q
Remove-Item Env:TEST_DATABASE_URL
```

PostgreSQL 使用本次创建的临时 `postgres:17.6` 容器，仅绑定本机 13400；trust 认证仅用于隔离验证。测试各自创建并清理随机 schema，未访问用户数据库。本阶段不修改数据库结构，沿用 0003，无新增迁移。

前端 cwd 为 frontend：`npm run lint`、`npm run typecheck`、`npm test`、`npm run build`。项目根目录执行 `git diff --check`。初次检查发现旧提示词版本断言和 fixture 导入的 lint 问题，修正后重新运行并得到上述最终结果。

未运行：本阶段浏览器联调、真实 Qwen3-0.6B 连通性/结构输出/质量评估、人工安全语义评分、多实例部署。RAG、完整历史列表/删除/追问及生产恢复仍属于后续阶段。mock 测试验证工作流控制与结构规则，不证明真实模型生成质量。

## Phase 3–4 验收（2026-10-30）

Phase 3 实施完毕后独立运行：真实 PostgreSQL 后端 **63 passed**，前端 **13 passed**；lint/typecheck/build 通过，随后才进入 Phase 4。Phase 4 最终 PostgreSQL 全量 **106 passed**，前端 **15 passed**。SQLite 辅助验证 **104 passed, 2 skipped**，两个依赖 PostgreSQL 行锁的并发测试明确 skip，不将其计为通过。

新增自动化覆盖：注册/规范化邮箱/Argon2id/密码空白保留、登录通用错误、过期/撤销/停用账户；四牌阵无放回抽牌与合法方向、强制幂等键、同键不同正文 409、并发幂等、更新牌库后原快照不变、越权访问和越权解读拒绝、请求限流；mock 成功、真实 wait_for 超时边界、供应商失败、意外异常、无效 JSON、缺字段、额外字段、重复/缺失牌位、伪造 ID/牌位名称/方向/来源/历史摘录、超大响应、完成结果复用、失败重试不重抽牌、并发解读互斥、过期运行恢复与迟到响应拦截。模型调用入口断言无数据库事务。迁移验证包含旧用户和旧 Reading 升级后保留数据、ORM 比对和往返。

实际运行命令（后端 cwd 为 backend）：

```powershell
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m pip check
.venv/Scripts/python -m ruff format --check . ../scripts
.venv/Scripts/python -m ruff check . ../scripts
.venv/Scripts/python -m pytest -q
$env:TEST_DATABASE_URL='postgresql+psycopg://tarot_test@127.0.0.1:9826/tarot_test'
.venv/Scripts/python -m pytest -q
```

测试数据库使用临时 `postgres:17.6` 容器，端口只绑定本机，容器内 trust 认证仅用于本次隔离验证，不是部署配置。测试用随机 schema，结束后删除 schema；未连接用户数据库。CLI 的 `alembic upgrade head` 与 `python -m app.scripts.seed_cards` 亦在隔离实例实际成功。

前端 cwd 为 frontend：`npm run lint`、`npm run typecheck`、`npm test`、`npm run build` 均通过。组件测试覆盖注册/登录状态、Bearer 请求、退出撤销、抽牌网络重试复用键、防重复提交、恢复快照、AI 失败原牌重试、模型处理告知、结构化解读各部分及完成后不重复请求模型。

真实 Edge（playwright-cli）联调：注册并登录 → 五张反思牌阵抽牌 → 测试 mock 首次失败 → 原牌重试成功 → 刷新恢复 → 比较完整牌面/牌阵快照及抽牌时间 → 390px 页面无横向溢出 → 退出后不能读取私有记录。脚本通过，零 pageerror；控制台有预期的未登录 401 与刻意触发的模型 503。最终来源展示调整后重新运行通过。测试专用 mock 只在忽略的临时联调服务通过依赖替换启用，生产模型工厂不支持 mock 配置。

Windows 保留 8000 端口导致最初服务启动 EACCES，改用 Uvicorn 18000 与 Vite 15173；Vite 使用 `API_PROXY_TARGET=http://127.0.0.1:18000`。前端旧文案断言及新 fixture 的 TS/SQLite UUID 类型问题在测试中发现并修正，没有把这些失败计为通过。仍有 Starlette/AnyIO 的既有弃用警告。

未测试：真实 Qwen3-0.6B 的连通性/JSON 支持/生成质量、人工安全语义评分、多实例部署与统一限流、LangGraph/RAG、完整历史列表/删除/追问与生产恢复。结构校验通过不等于模型内容事实或安全质量达标。

## Phase 2 验收与联调

API 测试覆盖分页/越界页、UUID 与 slug 详情、分类/花色、中英文搜索、字面通配符与 SQL 输入、非法参数、404、停用牌阵隐藏、公共字段裁剪及无模型配置访问。组件测试使用 React Testing Library、user-event 与 jsdom，覆盖首页入口、筛选分页、加载/错误/重试/空结果、正逆位和实际来源链接、牌阵选择及配置牌位、详情直达、过期请求取消、网络失败及空牌阵。

真实联调使用 Uvicorn → PostgreSQL 17.6，Vite `/api` 代理，以及 Edge（playwright-cli 0.1.21）。检查首页至牌库、20 项分页、中文搜索、正逆位详情与来源、详情刷新恢复、五张牌阵选择、五个配置牌位、牌阵详情刷新、花色过滤、空搜索和 390px 窄屏无页面横向溢出；联调脚本全部通过，未捕获 JavaScript pageerror。牌阵在窄屏内部横向滚动，完整牌位说明仍可阅读。

Windows 在 Docker 启动后拒绝绑定 5173（EACCES），因此实际前端联调使用 `npm run dev -- --port 15173 --strictPort`；不是将启动失败计为通过。最初 PostgreSQL 种子统计使用 rowcount 返回 -1 导致一项失败，修复为 RETURNING 后独立 Phase 1 测试全数通过。

以下为本次阶段验收命令（backend 内的 Python 命令使用 `.venv/Scripts/python`）：

| 阶段 | 命令 / 检查 | 结果 |
|---|---|---|
| Phase 1 | `pytest tests/test_config.py tests/test_health.py tests/test_database.py -q`，设置专用 TEST_DATABASE_URL | PostgreSQL 17.6：22 passed |
| Phase 1 | 同范围默认临时 SQLite | 22 passed |
| Phase 1 CLI | `alembic upgrade head`、`python -m app.scripts.seed_cards` 连续两次 | 迁移成功；首次 78/4，第二次 0/0 |
| Phase 2 | `pytest -q`，设置专用 TEST_DATABASE_URL | PostgreSQL 17.6：48 passed；默认临时 SQLite：48 passed |
| Phase 2 前端 | `npm test`、`npm run lint`、`npm run typecheck`、`npm run build` | 10 passed；lint、typecheck、build 全部通过 |
| 依赖与格式 | `pip install -r requirements.lock`、`pip check`、`npm ci`、Ruff format/check | 安装、依赖一致性及格式/lint 全部通过 |
| Phase 2 浏览器 | playwright-cli 驱动真实 Edge 与前后端 | 上述只读浏览流程通过 |

测试镜像为 `postgres:17.6`，获取摘要 `sha256:00bc86618629af00d2937fdc5a5d63db3ff8450acf52f0636ec813c7f4902929`。实例仅绑定本机临时端口，不使用已有数据库/卷；各测试使用随机 schema 隔离。联调用的 public schema 也仅存在于本次临时容器。验证后关闭临时服务和容器，不保留测试数据库。

仍未实现或未验证：注册/登录、抽牌、真实模型、RAG、私有 Reading API、完整业务 E2E、生产 Compose、备份恢复、其他浏览器与 Python 3.14。历史英文摘录已进行程序化来源比对，尚无人工审核的中文释义。既有 Starlette/AnyIO 弃用警告不影响本次测试通过；npm 仍提示 esbuild 安装脚本授权及 jsdom 的间接依赖弃用，未更改用户全局脚本授权设置。第一次最终 npm ci 因本次 Vite 验证进程占用 esbuild 而发生 EPERM；停止该进程后 npm ci 与全部前端检查重新运行并通过。

## Phase 1 验收范围

- 使用实际 Alembic 迁移创建七张业务表，重复 upgrade、downgrade/upgrade 往返及 ORM 元数据一致性测试。
- 78 张唯一牌、22/56 分类、每花色 14 个完整等级；四种牌阵的 1/3/3/5 连续牌位。全量数据与保存的历史来源快照重建结果比对，包括圣杯二的补充章节逆位定位。
- 重复 seed 返回零插入，保留数据库中修改过的牌名、牌阵启用状态与用户；无效牌库、摘录哈希或牌位在任何数据库写入前拒绝。
- 外键、重复牌与重复牌位、合法正逆位、规范化邮箱约束及 Reading 子记录级联删除。
- ready 检查数据库，故障返回脱敏 503；live 保持独立。

默认 `.venv/Scripts/python -m pytest` 使用临时 SQLite 文件验证通用逻辑，不代表 PostgreSQL 验收。提供独立测试数据库连接串后，可对真实 PostgreSQL 运行同一套测试：

```powershell
# 在 backend 目录，使用专用测试实例；账户必须可创建 schema。
$env:TEST_DATABASE_URL = "postgresql+psycopg://test_user:test_password@127.0.0.1:5432/test_tarot"
.venv/Scripts/python -m pytest
Remove-Item Env:TEST_DATABASE_URL
```

每项数据库测试创建随机独立 schema 并在结束时删除，不清理或修改 public schema。不要使用生产账户或生产实例进行测试。PostgreSQL 离线 SQL 编译测试仅验证 DDL 生成，不能替代真实实例的迁移、约束与幂等验证。

## Phase 0 历史验收记录（后续结果见本文开头）
- 后端：live/ready 返回、404/422/429/500/503 错误结构、request_id 一致性、错误信息脱敏及 Retry-After 保留；模型环境配置、可选模型配置、密钥 repr 隐藏、超时与输出上限校验。
- 前端：启动页静态渲染。
- 后续阶段再添加数据库、业务规则、AI 与端到端测试。

### 2026-10-29 实际验证

环境：Python 3.11.9、Node.js 24.19.0、npm 11.17.0。下列命令分别在 `backend`、`frontend` 目录执行：

| 范围 | 命令 | 结果 |
|---|---|---|
| 后端依赖 | `.venv/Scripts/python -m pip install -r requirements.lock` | 成功（复用已有虚拟环境，非全新环境验证） |
| 依赖一致性 | `.venv/Scripts/python -m pip check` | 无依赖冲突 |
| 后端格式 | `.venv/Scripts/python -m ruff format --check .` | 通过 |
| 后端 lint | `.venv/Scripts/python -m ruff check .` | 通过 |
| 后端测试 | `.venv/Scripts/python -m pytest` | 13 passed，1 项第三方弃用警告 |
| 前端依赖 | `npm ci` | 成功 |
| 前端格式和类型 | `npm run lint`、`npm run typecheck` | 通过 |
| 前端测试 | `npm test` | 1 passed |
| 前端构建 | `npm run build` | 通过 |
| HTTP 启动检查 | 临时端口启动真实 Uvicorn 和 Vite，检查 live/ready、首页与转换后的 React 模块 | 全部 200；完成后停止验证进程 |

已知警告：Starlette TestClient 使用 AnyIO 即将弃用的 `BlockingPortal` 别名。npm ci 提示 esbuild 安装脚本尚未授权；本机安装、Vite 启动和构建均成功，未更改用户 npm 脚本授权设置。

未运行：浏览器交互/视觉验收、Python 3.14 兼容性、数据库、真实模型、完整 E2E、Docker 和备份恢复。前端现有测试为服务端静态渲染，不能证明浏览器交互行为。Phase 0 ready 不检查数据库或模型，不能作为后续生产环境的完整就绪判断。

## 后端
- 单元：78 张牌完整性、抽牌数量、无重复、正逆位合法、牌阵配置校验。
- 数据库：唯一约束、外键、事务、迁移、幂等种子。
- API：参数边界、认证、权限、分页、统一错误格式。
- Agent：成功、超时、无效 JSON、缺字段、伪造牌面、伪造来源、修复失败。
- RAG：正逆位过滤、来源可追溯、重复内容去重、空结果处理。

## 前端
- 表单必填和长度限制。
- 请求加载、错误和重试状态。
- 防止重复提交。
- 牌位/正逆位显示。
- 历史记录刷新恢复。
- 认证过期行为。

## E2E
1. 首次抽牌自动建立访客会话。
2. 选择牌阵并提交问题。
3. 后端创建 Reading。
4. 展示正确牌数和牌位。
5. 请求解读并显示结构化结果。
6. 追问。
7. 刷新后恢复记录。
8. 删除记录。
9. 验证其他访客不能访问该记录。

## 质量门槛
- 核心规则和权限测试必须通过。
- 牌位一致率、引用 ID 有效率目标为 100%。
- 至少 30 条人工审核的 AI 评估用例。
- 不报告未实际运行的测试为通过。
