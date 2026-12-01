# 版本化资料

正式牌库与牌阵 JSON 随后端包分发，位置为 `backend/app/data/cards.json` 和 `spreads.json`。
来源、许可边界、章节定位与内容加工方式见 `tarot_sources.md`。英文原始快照保存在 `sources/`。

在仓库根目录执行 `backend/.venv/Scripts/python scripts/build_catalog.py` 可离线重建 78 张牌和四种项目定义的牌阵。此命令仅重建 JSON，不修改数据库。
迁移与导入命令见根目录 README。实际数据库导入入口为 `python -m app.scripts.seed_cards`（在 backend 内运行）。

Phase 6：`python -m app.scripts.ingest_knowledge` 将同一受校验牌库导入文档与 156 个方向切片；无需模型即可幂等执行。可选 `--embed` 需要独立配置向量服务；配置变化时显式 `--rebuild-embeddings`。不支持任意来源导入，后续扩充须先登记许可与版本。

`evaluation_cases.jsonl` 包含 30 条项目编写的固定反思问题，覆盖五类主题。预期来源编号和摘录哈希已冻结，人工审核状态均为 pending_human_review。`python -m app.scripts.evaluate_rag` 只测结构检索，不调用生成模型，也不产生人工质量分数。人工审核后须记录审核证据，不能由脚本自动将 review_status 改为已审核。

中文阅读与逐条现代适用性意见见 [30 条评估用例的中文评阅](../docs/EVALUATION_REVIEW_ZH.md)（2026-11-06，AI 辅助评阅）。包含中文牌名、方向、原文大意、适用性问题与来源说明；不是已审核译文或真实模型质量验收，不改变原始评估状态。

CodeBuddy 留存的 `evaluation_generation_report.json` 和 `evaluation_generation_smoke.json` 保留原样。完整报告元数据记载模型为 deepseek-flash，30 条中 24 成功、6 失败；本次未重新调用服务。其 [中文阅读版](evaluation_generation_report.zh.md) 由脚本离线生成，保留失败条目和人工评分空位。24 份成功输出已按当前固定用例重新通过结构、牌位、方向、来源 ID 和原文摘录校验；这不证明旧运行完整输入或文字质量，也不等于人工审核。

生成/转换命令、环境变量与指标解释见根目录 README。报告文件禁止覆盖；需要重新转换时选择新的 `--output`。新增报告保存合成用例输入，不应把真实用户隐私放入评估集或提交到 Git。

2026-11-14 新增 `evaluation_generation_retry_20261114.json` 和 `evaluation_generation_retry_diagnostic_20261114.json` 及各自中文阅读版：第一份仅复测原失败六条并成功两条，第二份仅复测剩余四条并全部成功。原始全量报告保持不变。三轮合起来为 30 条各提供至少一份成功输出，但不是单次全量 30/30 通过；40 次评估请求中有 10 次失败，失败历史必须保留。

30 条最新成功答案的逐条 AI 辅助评级、0–5 分及九条语义证据风险见 [中文评阅](../docs/EVALUATION_REVIEW_ZH.md)。AI 辅助平均分为 4.30/5，21 条可用、9 条需谨慎；这不是真人评分，`human_reviewed`、`human_quality_score` 和 `hallucination_score` 仍未填写。
