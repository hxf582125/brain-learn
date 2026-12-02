# official 侧召回盘点（2026-12-01）

> 范围：`scripts/forum_kb` + `data/forum_kb/lancedb_data` 的 `wqb_official_guides` 表（official 侧）。
> 方法：只读。表内全量 2,472 行逐行扫描 + 468 篇源文标题/分类路径/正文抽读 + 10 个高频 query 双路（`kind='official_doc'` / `kind='admin_post'`）hybrid 与纯向量复跑。
> 本轮不改代码、不补源、不动 forum 表。

---

## 一、结论（先看这一段）

1. **检索链路本身没有故障**。同一批 query 既能命中，也能因内容缺失而空转；问题落在「源结构 → 切块 → 排序」三层，不在 `.vector()` / `hybrid` 写法。
2. **official 侧一手准则极薄**。718 个 official_doc 块里只有 90 块（12.5%）来自 `docs/official_guides/`，而这 9 篇中真正一手官方来源只有 3 类（官方术语表、API 目录、SPC 协议），其余 5 篇是二手汇编与课件；另有 628 块来自 468 篇英文 Help Center FAQ。
3. **源结构失衡**。468 篇 FAQ 中研究相关 204 篇、竞赛/等级 125 篇、行政入职与薪酬 139 篇。后两类共 264 篇（56%）会与研究类 query 争夺命位。
4. **门限口径在同一个索引里打架**。英文 FAQ 写 `D1 Sharpe > 1.25 / D0 > 2.0`，二手汇编写 `D1 1.58 / D0 2.69 / CHN 2.08 / CHN-D0 3.50`，两套数字并存且都没有生效日期，检索命中哪条就答哪条。
5. **平台检测项几乎无原文**。`SELF_CORRELATION` / `PROD_CORRELATION` / `UNITARY` / `MATCHES_THEMES` / `REGION_SHARPE` 全库命中 0；`LOW_*` 类各项只有 1–4 处顺带提及。Prod Correlation 0.7 只存在于二手流程图的图注里。
6. **10 个代表 query 实测**：top1 完全切题 4 个、半切题 3 个、不切题 3 个；top5 内能拿到直接答案的 6 个。剩余 4 个中，2 个是源侧真缺口（事件字段、Prod Correlation 阈值原文），1 个是排序问题（decay 的正确答案掉出前 5），1 个是「有答案但 top1 是错段落」。
7. **切块与窗口不匹配**。guide 块 51%、admin 块 51% 超过 BGE 的 512 token 窗口，尾部（常是门限表、结论段）不参与向量；articles 只有 4%。另有 9 个 admin 巨块 32K–190K 字符。
8. **hybrid 融合分大面积并列**。同一次 top5 里常见 `0.0164 / 0.0161 / 0.0159` 三档并列，同分内先后近似随机，这是「明明源里有、就是排不上来」的直接原因之一。

---

## 二、表与源构成

| 维度 | 实测量 |
| --- | --- |
| official 表总行数 | 2,472 |
| `kind='official_doc'` | 718（guides 90 + articles 628） |
| `kind='admin_post'` | 1,754 |
| guides 篇数 / 块数 | 9 / 90 |
| articles 篇数 / 块数 | 468 / 628（篇均 1.3 块） |
| 块长 | p50 1,195 字符、p90 1,612、max 190,423 |
| 块语言 | latin 1,111 / 中文>30% 866 / 中文 5–30% 495 |
| 超 512 token 块 | 全表 972（39.3%）：guides 46/90、admin 901/1,754、articles 25/628 |
| 重复块 | 0 组 |

guides 分块明细：术语表 28、WQAPI 目录 15、官方文档核心总结 11、量化进阶 11、Skill 课件 8、表达式与数据集指引 7、finding_alphas 4、SPC API 4、SPC 计分 2。

468 篇 FAQ 的一级分类：

| 分类 | 篇数 | 与研究的关系 |
| --- | ---: | --- |
| Research FAQs | 203 | 直接相关（Creating Alphas 21、Operators 20、Performance 21、Python Alphas 23、Themes 22、Neutralizing 11、Universe 7…） |
| General FAQs | 85 | 行政：薪酬、背调、推荐、Workday |
| Power Pool Alphas Thematic | 32 | 竞赛 |
| SPC 2026 | 28 | 竞赛 |
| BRAIN Genius | 19 | 等级 |
| AQP | 19 | 竞赛 |
| Hall of Fame | 17 | 荣誉 |
| Osmosis | 14 | 竞赛 |
| Process to become consultant | 14 | 入职 |
| Getting Started for Consultants | 14 | 入门 |
| IQC 2026 | 13 | 竞赛 |
| Getting Started for Users | 9 | 入门 |
| Glossary | 1 | 词条 |

---

## 三、主题覆盖现状

### 3.1 地区 / Universe 硬门限

- 有一手但埋得深：`[13] Intermediate Pack - Understanding Results`（Sharpe D1>1.25、D0>2.0；Turnover 1%–70%）、`How is Fitness calculated`（Fitness 公式 + 1.25 口径）、`How to improve Turnover`（建议 <40%）。
- Sub-Universe：`How do I resolve this error: Sub-universe Sharpe NaN is not above cutoff`、`What is ISladder test and how is it constructed` 有一手解释；阈值公式 `0.75×√(N_sub/N_all)` 只在二手汇编 `BRAIN-官方文档核心总结.md` 里。
- 分地区门限（ASI 日本 ≥1.0、CHN 2.08/3.50、Returns ≥8%/12%）**只有二手汇编**，官方 FAQ 无对应条文。
- 2Y Sharpe（`LOW_2Y_SHARPE`）官方侧完全缺失，仅 1 处 admin 帖提到「2Y≥1.58 硬筛」。
- Universe 语义：`What do the Universes mean: TOP3000, TOP2000, TOP1000`、`How to get started with TOPSP500 / TOP2000U`、`In CHN region, -1 x Alpha may not be equal to -Alpha` 覆盖尚可。

### 3.2 算子语义与表达式写法

- 只有 20 篇零散 FAQ（decay、delay、rank、truncate、ts_moment、Pasteurize、min(x,y)、条件表达式、嵌套条件），**没有一篇文章系统讲算子的输入类型与字段类型约束**。
- 真正的结构化资产 `docs/official_guides/wqapi_hualabtech/operator-reference.json`（167 个算子，含 `input_types` / `output_type` / `semantics` / `caveats` / 合法非法示例，946KB）**完全没进索引**——`ingest_official.py` 只 glob `*.md`。入库的 `WQAPI_HUALABTECH_REFERENCE.md` 只有 123 个接口表和部分算子名，无语义。
- **事件字段（event field）全库 0 命中**；`group_rank(...)` 遇到事件字段的行为在本地任何源里都查不到（operator json 的 caveats 也只写「严格 2 参」）。
- 分组算子模板（group_rank / group_zscore / group_neutralize）的一手语义薄弱，主要靠 admin 帖（58 / 45 / 58 块）。

### 3.3 API / MCP 接口约束

- 端点目录有一手：`WQAPI_HUALABTECH_REFERENCE.md`（123 接口）、`SPC_SUBMISSIONS_API_REFERENCE.md`、`SPC_SCORING_20261127.md`。
- 运行约束只有零散 FAQ：并发模拟上限、`Correlation request limit reached`、`You may have exceeded the number of sign-ins today`、`simulation has been running too long`。**没有**成文的 429/退避/批量并发上限口径。
- MCP（含 CNHKMCP 工具语义）在 official 侧为零，只有 admin 帖。

### 3.4 提交规则（Power Pool / Prod Correlation / 倍率 / 检测项）

- 竞赛规则充足：Power Pool 32 篇、Osmosis 14 篇、SPC 28 篇、AQP 19 篇、IQC 13 篇；倍率体系（Theme / Dynamic Pyramid Multiplier）在 Themes 22 篇里讲得较全。
- 但**「提交会被哪些 check 卡住、每项阈值多少」没有一篇成文**。检测项名命中：`LOW_SHARPE` 3、`LOW_FITNESS` 3、`CONCENTRATED_WEIGHT` 4、`LOW_SUB_UNIVERSE_SHARPE` 1、`IS_LADDER` 1、`MATCHES_PYRAMID` 1；`SELF_CORRELATION` / `PROD_CORRELATION` / `UNITARY` / `MATCHES_THEMES` / `HIGH_CORRELATION` / `REGION_SHARPE` 均为 0。
- Prod Correlation 阈值：31 块提到这个词，**无一处给出 0.7 原文**，唯一成文数字在二手流程图注 `相关性检测 Prod/Self Correlation < 0.7`。

### 3.5 其他

- 二手汇编三件套：`BRAIN-官方文档核心总结.md`（11 大主题）、`量化进阶与收入倍增指南.md`（收入/避坑）、`5_skill_workflow_courseware.md`（Skill 实操课件）。
- 入门/等级：Genius 19 篇、Getting Started 23 篇。行政流程（背调/Workday/银行卡/推荐）85 篇 + 28 篇入职流程，占比过重。

---

## 四、缺口清单

| # | 主题 | 现有最接近来源（实测） | 缺口类型 |
| --- | --- | --- | --- |
| 1 | 平台检测项清单与逐项阈值（checks 数组） | 无成文；零散散落在 `Ideas to clear the submission test - ...`、`What is ISladder test` | **完全缺失** |
| 2 | Prod Correlation 0.7 阈值原文 | `BRAIN-官方文档核心总结.md` 流程图注 | **只有合集转述** |
| 3 | 门限版本口径（1.25/2.0 vs 1.58/2.69/2.08/3.50） | `[13] Intermediate Pack`、`How is Fitness calculated`、`核心总结` | **版本冲突/陈旧**（两套并存无日期） |
| 4 | 2Y Sharpe（`LOW_2Y_SHARPE`）定义与门槛 | 仅 1 篇 admin 帖顺带提及 | **完全缺失**（官方侧） |
| 5 | 算子输入类型 / 字段类型约束（MATRIX/GROUP/VECTOR/事件） | `operator-reference.json`（未入库）；术语表 Vector Data field 段 | **结构化数据未入库** |
| 6 | 事件字段（event field）行为与算子兼容性 | 无 | **完全缺失** |
| 7 | 算子全集语义（167 个） | `WQAPI_HUALABTECH_REFERENCE.md` 仅名字与接口表 | **只有目录无语义** |
| 8 | PPA 结构约束（≤8 算子 / ≤3 字段） | 课程作业、我们自己的规则；官方仅 `What is the Operator count limit`（SuperAlpha 语境） | **只有二手** |
| 9 | 批量/并发/限流/429 退避成文规则 | 4 篇零散 FAQ | **只有零散转述** |
| 10 | Coverage 语义（weight coverage 10% vs SPC segment 5/14 vs 市场覆盖） | `Weight Coverage common issues`、`What is the segment coverage requirement` | **语义冲突**（「覆盖率 50%」全库 0 命中） |
| 11 | 地区差异化门限（ASI 日本 ≥1.0、CHN 特例） | `核心总结` + 若干 CHN FAQ | **只有合集转述** |
| 12 | maxTrade / testPeriod / pasteurization 操作口径 | 术语表词条 + `核心总结` 的 settings 示例 | **有一手但仅词条级** |

---

## 五、检索实测（10 个高频 query）

路由：`where kind='official_doc'` 与 `where kind='admin_post'` 各取 top5（hybrid），另跑纯向量对照。

| # | query | top1（official_doc） | 直接答案在哪 | 判定 | 归因 |
| --- | --- | --- | --- | --- | --- |
| 1 | D1 回测 Turnover Sharpe 门限 | `核心总结` 的 python retry 代码段（错段落） | top2 `How is Fitness calculated` 给 Sharpe 1.25；Turnover 门限无 | 半切题 | 同文档错段落抢位 + Turnover 无一手 |
| 2 | Sub-universe Coverage 覆盖率要求 | `Sub-universe Sharpe NaN is not above cutoff` | top1 | 切题 | 但 "coverage" 被解释成 sub-universe，非 weight coverage |
| 3 | Power Pool Prod Correlation 提交限制 | `SPC_SUBMISSIONS_API_REFERENCE` | 无（阈值原文不存在） | 不切题 | 源侧缺口 + SPC 词面抢位 |
| 4 | 算子 group_rank 事件字段不支持 | `量化进阶与收入倍增指南` | 无 | 不切题 | **源侧完全缺口** |
| 5 | Fitness 怎么算 公式 | `How is Fitness calculated` | top1 | 切题 | — |
| 6 | Self-correlation 提交检测 0.7 | `Ideas to clear ... Self-correlation 0.9588` | top1 | 切题 | 数字只在报错标题里 |
| 7 | decay 参数作用 过拟合 | `BRAIN-Alpha表达式…指引`（讲防过拟合） | `Please explain Decay and Delay in detail` 未进 top5 | 半切题 | **排序问题**：长中文块压过英文短文 |
| 8 | 中性化 SUBINDUSTRY 与 group_neutralize 区别 | `Difference between group_neutralize and Neutralization setting` | top1 | 切题 | — |
| 9 | TOP3000 universe 流动性要求 | `TOPSP500 universe on USA` | top2 `What do the Universes mean TOP3000/2000/1000` | 半切题 | 近似文档互抢 |
| 10 | IS ladder Sharpe 检测不通过 | `核心总结` 2.1 门限表 | top2 `IS ladder Sharpe is below cutoff` | 半切题 | 二手汇编压过一手 FAQ |

汇总：完全切题 4 / 半切题 3 / 不切题 3；top5 内有直接答案 6/10。不切题的 4 个中，源侧真缺口 2 个（#3、#4），排序问题 1 个（#7），错段落 1 个（#1）。

---

## 六、疑似排序问题（按可疑度排序）

1. **hybrid 融合分并列**：同一次 top5 内 `0.0164 / 0.0161 / 0.0159` 分档并列，同档内顺序不可解释；`_relevance_score` 只有 3–4 个离散值。这解释了「top1 对了、top2 就飞到无关日记帖」。
2. **长中文块 vs 短英文块**：guides 中位块 1,200 字符、有 46/90 块超窗口，尾部被截断；articles 多为 800 字符英文单块。语义中心化的长块更容易在向量上「什么都沾一点」，从而挤掉精确短文（#7 的直接原因）。
3. **同文档错段落优先**：切块按 1,100 字符滑窗 + 标题优先，同一个 md 内代码段/附录段与正文段等权；#1 命中 `核心总结` 里一段 python retry 代码。
4. **来源头稀释语义**：每块前缀 `[官方准则] <相对路径> 章节:<标题>` 占比不小（长路径尤其），对短块是可观的语义噪声。
5. **词面抢位**：`SPC Poll / Power Pool / submit` 这类高频词使竞赛类文档在研究类 query 上拿高分（#3 命中 SPC API）。
6. **只有 1.3 块/篇**：短 FAQ 被切成单块，缺少标题+正文的上下文扩展，短块向量信息量偏低。

---

## 七、与 forum 灌入的关系

forum 表（`wqb_forum_experiences`）与 official 表物理隔离，灌入进度（当前 1,673 done / 10,905 源帖）**不会改善 official 侧任何一条命中**。official 侧的问题是源薄 + 口径冲突 + 切块排序，只能靠补源与重建 official 表解决。

---

## 八、补源执行与复测（同日，已落地）

只落了两项真正能关缺口的，其余按"低收益/会加深二手压一手"跳过（见 §8.3）。

### 8.1 已补内容

| 新增 | 产物 | 块数 | 关掉的缺口 |
| --- | --- | --- | --- |
| 167 个算子单页（签名/输入输出类型/语义/坑位/合法非法示例/平台实测报错） | `docs/official_guides/operators/<算子名>.md` + `BRAIN_OPERATOR_INDEX.md` | 198 + 12 | #5 #6 #7 |
| 检测项与门限速查（逐条标官方出处，区分平台条文与本地口径） | `docs/official_guides/BRAIN_CHECKS_AND_THRESHOLDS.md` | 4 | #1 #2 #3 #4 #10 #11 |

生成器：`scripts/forum_kb/export_operator_docs.py`（读 `operator-reference.json`，可重复执行；目录更新后重跑即可）。

重建命令（注意 `--extra-dir` 两个都要带，漏掉 articles 会丢 628 块）：

```powershell
python scripts/forum_kb/export_operator_docs.py
python scripts/forum_kb/ingest_official.py --extra-dir docs/official_guides/operators --extra-dir staging/forum_import/articles
python scripts/forum_kb/build_index.py --only official
docker restart brain-kb-mcp
```

结果：official 表 2,472 → **2,686 行**（official_doc 718 → 932，admin_post 1,754 不变）；容器内复核 `official 2686 / forum 264`，forum 表未被触碰。

### 8.2 补源前后 top1 对照（同一组 10 query）

| # | query | 补源前 top1 | 补源后 top1 | 结论 |
| --- | --- | --- | --- | --- |
| 1 | D1 回测 Turnover Sharpe 门限 | 核心总结的代码段（错段落） | `BRAIN_CHECKS_AND_THRESHOLDS` 门限总表 | 修好 |
| 2 | Sub-universe Coverage | 正确文章 | 正确文章（第 3 为门限速查） | 保持 |
| 3 | Power Pool Prod Correlation | SPC API 文档 | SPC API 文档 | 未解决：源里确无阈值原文 |
| 4 | group_rank 事件字段 | 量化进阶（无关） | `operators/group_rank`（含类型约束） | 从 0 命中变精准 |
| 5 | Fitness 公式 | 正确文章 | 正确文章 + 门限速查 | 保持 |
| 6 | Self-correlation 0.7 | 正确文章 | 正确文章 + 门限速查 | 保持 |
| 7 | decay 过拟合 | 表达式指引 | 表达式指引（官方短文仍掉队） | 未解决：排序 |
| 8 | 中性化 vs group_neutralize | 正确文章 | `operators/purify`（错），正确文章退到第 2 | 略退化 |
| 9 | TOP3000 流动性 | TOPSP500 | TOPSP500 | 未解决：近似文档互抢 |
| 10 | IS ladder 不通过 | 核心总结 | 门限速查 | 改善 |

top5 内能拿到直接答案：**6/10 → 8/10**。

新发现的副作用：167 个算子页共用同一套模板（类别/签名/语义/示例），彼此向量高度相似，会互相抢位（#8 的 `purify`、#4 的 `densify`）。若要进一步提纯，可在每页补一句"适用/不适用场景"增加区分度，或对 `operators/` 来源做轻度降权。

### 8.3 评估后未执行的项

| 项 | 不做的原因 |
| --- | --- |
| 从平台 API 拉 checks limit 建表 | 本地无存量 checks 数据；需联网打平台接口，超出「只处理本地知识库」范围 |
| 复制 `REGION_AND_UNIVERSE_GUIDE.md` 进 official | 会新增第三份门限二手件，进一步加剧「二手压一手」；其内容已由 §3 门限速查交叉注明 |
| `api-catalog.json` 参数级目录 | 现有 `WQAPI_HUALABTECH_REFERENCE.md` 已覆盖 123 接口的 method/path/摘要，参数级增量收益低 |
| 补抓 Help Center 缺失文章 | 定向检索无结果，没有确认存在的目标文章；不做无靶抓取 |

### 8.4 噪音向量清理（同日第二轮）

**判定**：以下两类在实测中被证实为噪声——(a) 顾问行政/入职/薪酬/推荐/背调/账号类文章，与因子研究无关且在研究类 query 上词面抢位；(b) 单行代码/序列化 blob 形成的超巨块，BGE 512 token 截断后 embedding 是垃圾。源 md 一律不删，只在生成侧排除。

**生成逻辑改动（隔离，未动 official_doc 切块）**：

- `scripts/forum_kb/ingest_official.py`：新增 `_is_noise_article()` 谓词，按文章头 `分类路径` 判定；只作用于 `--extra-dir` 纳入的文章，guides / admin_post 不套用。
  - 整类排除：`Process to become a BRAIN consultant`、`Getting Started for Consultants`、`Hall of Fame`。
  - `General FAQs` 二级排除：Compensation / Quarterly payments / Referral Program / Background check / Admin / Account-related / Career Opportunity / Webinars / Research consultant role / Vision。
  - 保留：`Report an error`（并发上限、登录限制、排错等技术报错帖）。
- `scripts/forum_kb/kb_common.py`：新增 `ADMIN_CHUNK_CHAR_CEILING = 4000`，仅在 `chunk_admin_post()` 内丢弃超上限的不可拆巨块；`split_markdown_safely()` 与 official_doc 路径不变。

**清理结果**：

| 指标 | 清理前 | 清理后 |
| --- | --- | --- |
| official 表行数 | 2,687 | 2,529 |
| official_doc | 933 | 784 |
| admin_post | 1,754 | 1,745 |
| 文章文件数 | 468 | 346（122 篇排除，0 残留） |
| 最大块字符 | 190,423 | 2,786 |

**复测**：122 篇排除源在表内 0 残留；10 个研究类代表 query 命中结构保持（门限/sub-universe/Fitness/group_rank/neutralize/TOP3000/IS ladder 仍命中正确来源）。边界未动：`Getting Started for Users`、`BRAIN Genius`、竞赛类（SPC/AQP/IQC/Osmosis/Power Pool）保留在库。

### 附：复现命令（只读）

```powershell
cd D:\code\brain-learn
& C:\Users\Administrator\miniconda3\envs\brain-learn\python.exe -c @"
import sys, os; sys.path.insert(0,'scripts/forum_kb'); os.environ['HF_HUB_OFFLINE']='1'
import lancedb
from kb_common import DB_DIR, OFFICIAL_TABLE, resolve_model_path, QUERY_INSTRUCTION
from sentence_transformers import SentenceTransformer
db = lancedb.connect(str(DB_DIR)); ot = db.open_table(OFFICIAL_TABLE)
model = SentenceTransformer(resolve_model_path())
q = 'D1 回测 Turnover Sharpe 门限'
qv = model.encode(QUERY_INSTRUCTION+q, normalize_embeddings=True).tolist()
for where in (\"kind = 'official_doc'\", \"kind = 'admin_post'\"):
    for r in ot.search(query_type='hybrid').text(q).vector(qv).where(where).limit(5).to_list():
        print(r['kind'], r['source'], r['text'][:80].replace('\n',' '))
"@
```
