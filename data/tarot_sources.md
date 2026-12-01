# 牌义来源登记

不熟悉英文书名或技术标记时，可先阅读 [中文评阅与来源说明](../docs/EVALUATION_REVIEW_ZH.md)。其中以现代日常生活视角说明资料局限，并逐条评阅 30 个用例；是 AI 辅助说明，不替换本文件中的原始书目信息。

## pg-43548

- 实际书名：*The Illustrated Key to the Tarot: The Veil of Divination*。
- 该版本署名：L. W. de Laurence（1868–1936），1918 年，Chicago，The de Laurence Company。不能将此数字版本误标为 Waite 原版。
- 目录页：https://www.gutenberg.org/ebooks/43548 。访问时作者、1918 年版本正文与版权状态均已核对；目录声明 **Public domain in the USA**。这是美国版权状态，不是全球授权保证。
- 原始 HTML：https://www.gutenberg.org/files/43548/43548-h/43548-h.htm 。获取日期：2026-10-29；本地完整快照：`data/sources/43548-h.htm`。原书署名和历史版权声明随快照保留。
- 大阿尔卡那：Part III, Section 3（`#III3`），逐牌条目。Strength 在该版本称 Fortitude，Judgment 称 The Last Judgment。
- 小阿尔卡那：Part III, Section 2；`#III2wands`、`#III2cups`、`#III2swords`、`#III2pent` 下逐牌 Divinatory Meanings 与 Reversed。
- **圣杯二例外**：Section 2 原文没有逆位段落；逆位摘自 Part III, Section 4（`#III4`），Cups → Two → Reversed: Passion。逐牌记录包含该例外定位和独立逆位链接，没有补写或伪造缺失原文。
- 英文摘录的处理方式为去掉 HTML 标记、解码实体、合并空白。关键词取摘录最前面的最多三个标点分句。中文释义另存，历史引文维持原样。
- 每张牌记录来源 ID、实际 URL、章节与条目定位、作者、出版年、版权状态、获取日期、内容版本、原始快照 SHA-256、正逆位合并摘录 SHA-256。`scripts/build_catalog.py` 可从本地快照确定性重建 JSON，测试比对全部 78 张。

## 使用边界

历史文本存在过时的性别、外貌、疾病、死亡和宿命描述。界面在可展开的英文原文区标注历史出处。现代中文释义以牌面和历史资料为参考，由 AI 辅助编写，覆盖全部 78 张牌的正位与逆位，随 `frontend/src/card-meanings.zh.json` 本地发布。它用于现代日常反思；词句、结论和视角可能与历史原文不同。

中文牌名为项目整理的检索标签，并非该英文版本中的中文译文。四种牌阵及其说明、位置与坐标由本项目按 SPEC 编写，不宣称来自上述书籍，也不冒称某种古老牌阵传承。

## 牌面插图

2026-12-01 从古登堡计划镜像取得 1918 年版数字化书中的 78 张牌面 JPEG。该馆藏标为美国公有领域。牌面属于原始韦特–史密斯图像传统；原牌由帕梅拉·科尔曼·史密斯（1878–1951）绘制。项目采用该历史扫描，未使用现代商业版本。古登堡目录的版权标注适用于美国，发行地另按当地规则核对。

每张图按本地原始 HTML 的图片说明匹配牌库。力量对应 Strength，审判对应 The Judgement。实际获取地址、文件名与 SHA-256 登记在 [牌图清单](../frontend/card-art-sources.json)。应用随前端分发 JPEG，离线可显示。

## 变更规则

Phase 6 知识库沿用上述同一份已登记历史文本，不新增网络资料或牌义。knowledge_documents 保存实际书名、许可原文、来源版本、源文件 SHA-256、书目信息、获取日期与数据库导入时间。knowledge_chunks 按 78 张牌的正/逆位各一段（156 段），保存对应内容哈希、牌 ID、方向、内容版本和原始章节 reference；圣杯二逆位仍用补充章节。可选 Embedding 是检索用数值，不被当作牌义来源。导入不覆盖已有内容，检索只有与 Reading 原摘录及来源版本一致时才标为已检索切片。

修改英文摘录须更新来源、版本及哈希并通过快照重建比对。种子导入只插入缺失记录。牌图与现代中文释义由前端按牌库 slug 映射，展示层更新无需改写数据库或历史快照。
