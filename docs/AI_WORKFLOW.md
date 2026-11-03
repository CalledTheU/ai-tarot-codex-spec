# AI 工作流与 RAG 规格

## 当前实现：Phase 5

LangGraph 1.2.19 单图实现：`load_context → build_context → generate_interpretation → validate_interpretation → persist_result`。只有校验错误进入 `repair_interpretation → validate_interpretation`，最多一次；生成/修复中的超时或供应商错误直接走 persist_result 失败分支。编译图设 recursion_limit=12，正常最长路径 7 个节点。

`app/agent/state.py` 定义类型化状态，`graph.py` 定义节点与条件边，`context.py`、`prompts.py`、`validators.py` 分别构建来源上下文、版本化提示和校验。`services/interpretation.py` 保留数据库认领、所有者权限、运行互斥、状态持久化和迟到结果隔离，作为 load/persist 回调注入图。`app/llm.py` 保持供应商适配边界。

load_context 在所有者权限下读取并认领原快照，完成状态直接返回已有结果。读取/提交和持久化节点使用短事务，两次模型调用均没有未提交的数据库事务。knowledge_chunks 当前来自快照中对应方向的结构化摘录，不存在额外检索；向量和全文检索将在 Phase 6 实现。

提示词版本为 `langgraph-interpretation-v1`。只有快照中抽到的牌、对应方向的历史摘录及其来源编号提供给模型，背景与资料不能覆盖系统规则。traditional_meaning 必须精确复制原英文摘录；contextual_interpretation 与 possible_scenarios 是生成解释与推演。修复提示只增加允许的校验错误码和重新输出完整 JSON 的要求，不转发原草稿、不改变原上下文或抽牌。输出校验不能保证内容事实性或安全语义；真实模型质量与高风险问题人工评估尚未完成。

`LLM_PROVIDER=openai_compatible`，实际服务的 `LLM_BASE_URL`（通常含 `/v1`）与 `LLM_MODEL` 必填于调用时；密钥可选。HTTPX 禁止重定向、不读取系统代理，设置超时和输出 token 上限；兼容服务须接受 `response_format=json_object`。HTTP 响应上限 256 KiB，生成文本上限 64000 字符；截断、工具调用式空内容、供应商错误均失败。没有模型时抽牌独立可用。

初次生成和最多一次修复共享 `LLM_TIMEOUT_SECONDS` 总图预算，另有适配器 HTTP 超时与输出 token 上限；修复可能增加费用。只有通过所有校验的 final_result 才保存；草稿不会入库。取消/整体超时由服务收尾标记失败并释放并发槽；意外节点错误标记 WORKFLOW_FAILED，数据库故障沿用 DATABASE_UNAVAILABLE，旧运行仍可过期恢复。成功结果缓存于原记录（含旧版本结果）。processing 超过 timeout + 30 秒可重新领取；active_run_id 保证过期请求无法覆盖新结果。

一个图运行对应一个 AgentRun。诊断只存 `nodes`（固定节点名）、`model_calls`、`repair_count`、`retry_count`（等于修复次数）、安全的 validation_errors、elapsed_ms、usage（两次调用可用 token 计数相加）。运行主字段保留 provider、model_name、prompt_version、error_code、started_at、finished_at。显式重试创建新运行。不会保存完整提示、用户背景、原始模型响应或异常详情。

每请求单独构建图，模型适配器及数据库会话放在服务闭包中，不进入可序列化 state；不配置 checkpointer、store 或跨请求记忆。调用期间显式关闭 LangSmith tracing，即使 shell 已设 LANGSMITH_TRACING；不上传用户资料。图只经适配器访问管理员配置的模型，没有 SQL、Shell 或任意工具权限。

Phase 5 采用 mock 验证正常成功、一次修复成功、修复仍无效/超时/供应商失败、整图超时、取消、意外节点异常、外部 tracing 禁止、步数上限及用户上下文隔离；既有权限、并发与快照测试继续运行。不代表 Qwen3-0.6B 已安装、兼容性或质量已实测。

## 后续 RAG 扩展（Phase 6）
`load_context → retrieve_knowledge → build_context → generate_interpretation → validate_interpretation → [repair once] → persist_result`

任何节点失败必须进入可解释的错误分支。数据库事务不跨越外部模型调用。

## State
至少包含：
- reading_id
- question/category/background
- spread snapshot
- cards snapshot
- knowledge_chunks
- draft
- validation_errors
- repair_count
- final_result
- error_code

## 节点约束
- load_context：校验用户对 Reading 的访问权，加载持久化快照。
- retrieve_knowledge：先使用 card_id、orientation 等结构化过滤，再按需执行全文/向量检索。
- build_context：限制总上下文长度；将检索内容标为不可信资料。
- generate_interpretation：调用模型适配器并要求严格 JSON。
- validate_interpretation：检查 Schema、牌面 ID、牌位索引/名称、正逆位、每个牌位恰好一次、来源 ID。
- repair：最多一次，只传校验错误和必要输入。
- persist_result：仅保存通过校验的结果；失败时保存安全错误码。

## 牌义来源
每个来源记录 title、source_id、source URL/书目信息、license、version、content_hash。不得将没有许可的内容加入可分发种子数据。

## 检索策略
- 牌面已知时，直接读取牌库中的结构化正/逆位解释。
- 补充知识使用 PostgreSQL 全文检索和 pgvector；可根据评估决定是否融合排序。
- 结果去重并限制 top_k 和 token 预算。
- 模型只能引用本次检索返回的 source_id。
- RAG 关闭时仍可基于结构化牌义生成基础解读。

## 安全
- Prompt injection 文本不具有系统指令优先级。
- 不执行模型输出中的工具调用、SQL、Shell 或文件路径。
- 不推断用户或第三方未提供的事实。
- 不将塔罗作为医学、法律、投资结论。
- 不记录密钥、Cookie、密码或不必要的完整敏感背景。

## 评估
维护至少 30 条人工审核用例，覆盖主题、牌阵、正逆位、冲突牌义、无关检索内容、模型超时、无效 JSON 和伪造引用。报告召回、来源有效率、牌位一致率、Schema 通过率、延迟和人工质量评分。
