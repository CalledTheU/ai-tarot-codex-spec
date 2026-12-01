# 部署规格

当前完成 Phase 0–5 本地开发，Phase 6 RAG 工程实现已接入（人工质量验收未完成）。PostgreSQL、Alembic 迁移与种子导入的实际命令见 README；Dockerfile、Compose、Nginx 与备份恢复仍为 Phase 8 目标，下述 Compose 命令当前不可执行。

## 开发环境
要求安装兼容版本的 Python、Node.js、Docker Engine/Desktop。具体版本由仓库依赖锁文件确定，并在 README 中写明实际验证版本。

## Docker Compose 服务
- `web`: Nginx 静态前端和 API 反向代理。
- `api`: FastAPI/Uvicorn。
- `db`: PostgreSQL；V1.1 启用 pgvector。
数据库仅加入内部网络，生产环境默认不发布数据库端口。

## 配置
`.env.example` 列出配置，后端从进程环境读取。PowerShell 设置方式见 README，真实 `.env` 不得提交 Git。数据库迁移至 0004。首次抽牌自动签发访客会话，默认有效期由 `VISITOR_SESSION_MINUTES` 控制。模型服务需由管理员提供，配置空缺时抽牌仍可用，解读返回 503。开发浏览器通过 Vite 同源代理访问 API。

当前使用单 API worker。访客会话 IP 限流和全局模型并发由进程负责，多实例上线需统一限流。访客级模型互斥与抽牌幂等使用 PostgreSQL 行锁。SQLite 可用于本地体验和辅助测试。访客令牌保存在当前标签页的 sessionStorage，生产须启用 HTTPS 和 XSS 防护。

Phase 5 历史升级仅增加 LangGraph 依赖，无新迁移，当时数据库为 0003；当前 Phase 6 升级要求见下段。反向代理超时须覆盖 LLM_TIMEOUT_SECONDS 总图预算及数据库收尾。框架 checkpoint/store/外部 tracing 关闭，不能依赖环境变量启用云端 tracing 来收集私有上下文。

Phase 6 升级需安装最新锁文件（新增 pgvector 0.4.2 与其 NumPy 2.4.4 依赖），运行 0004 迁移。服务器须安装 pgvector 扩展文件，迁移账户可在 public 创建 vector 扩展，或由管理员先创建；已有其他 schema 的 vector 扩展须先由管理员处理位置。应用自定义 search_path 必须可访问 public 的 vector 类型与运算符。降级仅移除本阶段表和列，不删除共享扩展；不要在含用户资料的库运行降级验收。

按 README 显式运行知识导入，默认 RAG 关闭。可不配置 Embedding，使用结构过滤与 PostgreSQL 全文排序；配置向量服务后先执行 --embed，变更模型/服务/维度须 --rebuild-embeddings。维度存于每行，不在迁移中写死；仅同配置指纹的向量参与检索。现有 156 个片段使用精确扫描，尚无 ANN 索引或性能承诺。外部向量服务仅收到问题；生成与向量服务均须纳入隐私和超时配置。检索、生成、修复共享总图预算。

本阶段使用镜像 `pgvector/pgvector:0.8.1-pg17`（摘要 `sha256:3e8b3adfd27b5707128f60956f62a793c3c9326ea8cfaf0eab7adccb5d700b21`）隔离验证，实际 PostgreSQL 为 17.8；不是生产 Compose 部署验收。

## 预期操作
```bash
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.scripts.seed_cards
docker compose ps
```
以上命令必须在实现后按真实入口校准并验证，不得仅复制到文档就宣称有效。

## 生产要求
- HTTPS、合理安全响应头。
- 容器非 root。
- 镜像版本固定。
- 数据库持久化卷和备份。
- 迁移作为单独步骤执行。
- 健康检查、日志轮转、限流、模型超时。
- 数据库不暴露公网。
- 备份恢复必须实际演练。
- 发布前运行数据库迁移、后端测试、前端测试和端到端测试。

## 备份
明确备份频率、保留周期、恢复点目标和负责人。至少验证一次从备份恢复到空数据库，并确认牌库、用户和历史数据可读取。
