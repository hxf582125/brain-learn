# 独立 Alpha 模板知识库（Template KB）方案基线

Status: **approved · 决策已锁定 2026-12-03（§10）** · Created: 2026-12-03 · Owner: main
关联：`.scratch/template-screening/`（模板筛选与变异工单）、`scripts/forum_kb/`（现有 QA 知识库）。

> **现状注记（2026-12-03 瘦身）**：文中提及的 `legacy_core/...` 旧源码目录已随挖掘管线剥离，
> 仅作为移植历史坐标出现；当前 `scripts/template_kb/` 运行时不依赖旧包，旧目录路径不代表现存资产。

> 本文档是后续执行的**对照基线**：每个阶段以「验收闸」为准入条件，证据落台账；未达闸不进下一阶段。执行中若需偏离本文档（范围、口径、目录、闸值），必须先回写本文档并标注原因，禁止口头临时改口径。

---

## 1. 背景：为什么要单独建模板库

现有 QA 知识库（`scripts/forum_kb/`）把论坛帖压成「痛点 Q + 经验 A」的原子对，服务**语义排障/查准则**。它不适合直接当模板库，原因已由代码证实：

- `atomize.py` 的指令明确要求「不要代码围栏」，答案只保留算子名、参数、阈值和代码关键行；**完整表达式与骨架在 QA 原子化阶段被摘要丢弃**。QA 产物（`data/forum_kb/qa/*.qa.md`）里反推不出可复用骨架。
- 模板检索的目标不是「找一段经验文字」，而是「按算子/分组/槽位/结构精确过滤 + 骨架哈希去重 + 经济含义语义召回」，需要结构化字段，和 QA 的自由文本检索是两种形态。

因此模板库必须**回原始 Markdown 重建**，独立成表/独立通道，不从 QA 表拆标签。

## 2. 概念边界（执行中严禁混淆，对齐官方术语表）

| 层 | 定义 | 可否回测 | 本库是否收录 |
| --- | --- | --- | --- |
| Operator 算子 | 平台函数（`rank`/`ts_mean`/`group_zscore`…） | 否 | 作为模板内字段标注，不单独建条目 |
| **Template 模板** | 带占位符的表达式骨架：`{x}` 字段槽、`{n}` 数字槽、`{group}` 分组槽，如 `group_zscore(ts_mean({x}, {n}), {group})` | 否，未填字段不可回测 | **本库主条目** |
| Expression 表达式 | 骨架填入具体字段/数字后的可执行代码串 | 否，缺设置 | 仅作为模板的 `raw_expression` 溯源实例保留 |
| Simulation Settings | 地区/宇宙/Delay/中性化/Decay/截断 | — | 不属模板库；模板只记录适用阶段建议 |
| **Alpha** | 表达式 + 设置回测后的唯一实体，带 `alpha_id` 与 IS 指标/checks | 是，被筛选/提交的对象 | **本库不产 Alpha、不回测、不提交** |

链路：`模板（骨架）→ 填字段/参数 → 表达式 → 加设置回测 → Alpha`。论坛帖里分享的多为**已填字段的表达式**，抽取时需先抽象回骨架；抽象不出骨架的，不算模板条目。

## 3. 目标与非目标

### 3.1 目标
1. 从原始论坛/文章 Markdown 中抽取 FastExpression 骨架，形成**带完整溯源、可去重、可结构化检索**的模板目录。
2. 与既有模板资产（旧 catalog 224 骨架、`templates_50_50.json`、全算子代码模板）按骨架哈希**归并去重**，标注每条骨架的全部来源。
3. 提供独立检索通道：结构化过滤为主、语义召回为辅；命中条目可回链到原帖行号与原文。
4. 留存经济假设/适用场景标注位，供挖掘时选模板参考；状态与拥挤度字段预留，回测证据后续回填。

### 3.2 非目标（本轮不做，防止范围漂移）
- 不回测、不仿真、不提交、不查生产相关（对齐纯挖掘红线：不打标签、不做提交规划）。
- 不改 daemon/runner 队列，不把新模板自动接进挖掘流水线；接入需另行批准。
- **只收现成 FastExpression 模板**：纯 Python 工具脚本、NLP/网络代码、散文式经济概念（DuPont、M-score、波动率理论等无可执行表达式的「Alpha Inspiration」）**直接排除**，不建独立 ideas 分流清单（决策 2026-12-03）。
- 不修改 `legacy_core/Core/runtime_data/`、`reference/`、旧 `forum_catalog/` 产物（只读保护区）。

## 4. 现状证据基线（Stage0 实跑 [V]，2026-12-03，`data/forum_kb/templates/manifest_summary.json`）

| 语料 | 路径 | 文件数 | 字符数 | 含围栏块 | 宽口径算子命中 | 备注 |
| --- | --- | --- | --- | --- | --- | --- |
| 旧参考帖 | `reference/forum/**` | **518** | 13.72M | 306 | 354 | QA 库来源之一 |
| 新导出帖子 | `staging/forum_import/posts/regular/` | **10905** | 56.66M | 1955 | 6121 | 旧模板管线**尚未扫过**；宽口径命中含普通英文词，白名单过滤在 Stage1 |
| 帮助文章 | `staging/forum_import/articles/` | **468** | 0.54M | 9 | 166 | 多为概念/教程，表达式稀疏 |
| **合计** | — | **11891** | 70.92M | **2270** | 6641 | 行级 sha256 已抽样复算一致 |
| 现有 QA 产物 | `data/forum_kb/qa/*.qa.md` | 10901 | — | — | — | 模板库**不读取** |
| 旧模板目录 | `legacy_core/.../forum_catalog/` | 扫描旧清单 2598 帖；75276 片段；**224 去重骨架 / 966 实例**；3768 唯一块（1113 待验证 + 2655 隔离） | 只读参照；骨架通过率极低（约 0.3%） |

既有可复用资产：
- 抽取/校验管线：`legacy_core/Core/tools/forum_template_audit.py`（5 种片段格式识别、本地 AST + 算子白名单 + 参数域校验、18 类排除原因口径见 `full_scan_summary.exclusion_reasons`、骨架归一与 sha256、origins 溯源）。
- 精选模板：`config/rules/templates_50_50.json`（Stage0/双分支/救援模板，带 `source_side`、`canonical_post_id`、matrix/vector 双表达式、note）。
- 黑名单：`config/rules/buggy_templates_blocklist.json`（42 类静态缺陷模式 + 违禁归一表达式）。
- 算子代码模板：`legacy_core/Core/factor/templates/all_operator_templates.py`（去重比对用，不复制进新库）。

> 已核对（2026-12-03）：`index_meta.json` 记录论坛表 **0 行** 是过时元信息，表实际在线 **264 行**（官方表 2529 行），QA 论坛通道可用；仅计数元信息滞后，不阻塞模板库。

## 5. 总体数据流

```
reference/forum/**            ─┐
staging/forum_import/posts/**  ├─► Stage0 语料指纹 manifest（只读，sha256/篇幅/代码块/算子命中）
staging/forum_import/articles/─┘
                                   │
                                   ▼
                     Stage1 片段抽取 + 本地静态校验（复用旧管线纯函数）
                                   │
                    ┌──────────────┴───────────────┐
                    ▼                                ▼
              通过片段（候选骨架）              拒绝片段（带排除原因落盘）
                    │
                    ▼
                     Stage2 骨架归一 + 跨源去重 + 黑名单/红线打标
                    │  （合并旧 catalog 224、templates_50_50、全算子模板）
                    ▼
              模板目录 catalog（JSONL，结构化 + 溯源 + 状态位）
                    │
              ┌─────┴──────┐
              ▼             ▼
        Stage3a MVP    Stage3b 完整版（可选）
     结构化清单/查询   独立 LanceDB 表 + 向量+结构化混合检索
              │             │
              └─────┬───────┘
                    ▼
              Stage4 证据回填（回测/PC 结果后续人工或台账回写，本方案不执行）
```

## 6. 数据模型（新库条目 schema）

以旧 catalog 字段为基底，补检索与溯源所需字段。运行期产物落 `data/forum_kb/templates/`（`data/*` 已 gitignore，不入库）。

### 6.1 模板条目 `template`
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `template_id` | string | `tpl.<skeleton_sha16>`，骨架唯一 |
| `skeleton` | string | 规范骨架：字段→`{field}`、数字→`{n}`、分组→`{group}` |
| `skeleton_sha256` | string | 骨架归一后哈希，去重主键 |
| `formula_matrix` / `formula_vector` | string\|null | MATRIX / VECTOR 实例表达式（可空） |
| `raw_expression` | string[] | 各来源原始已填字段表达式实例 |
| `slots` | object | `field_count`、`group_slots`[]、`numeric_slots`[]、`abstract_fields`[] |
| `operator_list` | string[] | 去重算子调用序列 |
| `op_count` | int | 算子调用总数（对齐旧 `total_operator_count`） |
| `nesting_depth` | int | AST 嵌套深度 |
| `category` / `template_class` | string | 分类（截面/时序/组内/波动…）与静态类别 |
| `stages` | int[] | 建议适用阶段（1/2/3），仅建议非证据 |
| `field_type` | string | `MATRIX` / `VECTOR` |
| `source_side` | enum | `ADMIN_ORIGINAL` / `TOP100_2026Q4` / `REFERENCE_OTHER` / `FORUM_NEW` / `MIXED`（`WANGGE_SKILL` / `INTERNAL` 为预留枚举，本轮无来源产出） |
| `origins` | object[] | 溯源，见 §6.2 |
| `status` | enum | `UNTESTED` / `PROBATION` / `KEEP` / `MODIFY` / `RETIRE`（默认 `UNTESTED`） |
| `crowded` | bool\|null | 公开模板拥挤标记；无 PC 证据前为 `null` |
| `evidence_tag` | enum | `V` / `R` / `C` / `U`（默认 `U`） |
| `coordinates` | object\|null | region/universe/dataset/settings 坐标；无匹配证据为 `null` |
| `economic_idea` | string\|null | 经济假设/适用场景（抽取或人工标注，可空） |
| `flags` | object | `decision3_compliant`、`single_dataset`、`blocklist_match`、`forbidden_operator` |
| `note` | string | 备注/变异提示 |

### 6.2 溯源 `origin`（对齐旧 catalog，保证可回链）
`post_id`、`source_url`、`source_relation`、`source_section`（BODY/COMMENT）、`source_author`、`source_path`、`source_line`、`source_sha256`、`expression_sha256`、`extraction_format`（FENCED/INLINE/PLAIN_LINE/QUOTE_LINE/JSON_STRING）。

### 6.3 其他产物
- `manifest.jsonl`：每篇语料一行（post_id、path、sha256、chars、has_fence、operator_hits[]）。
- `rejected.jsonl`：未过静态校验的片段，`reason` 取旧管线 17 类口径 + 新增分流原因。
- `dedupe_report.json`：跨源合并前后骨架数、命中旧 catalog / 50_50 / 全算子模板的对照。

## 7. 分期管线与验收闸

> 每阶段交付物先落台账，对照「验收闸」逐条核验；闸不过不进入下一阶段。Backtest budget：**0**（本轮无回测）。

### Stage 0 · 语料指纹（只读盘点）
- **输入**：§4 三个语料目录。
- **动作**：遍历 md，算 sha256、篇幅、是否含围栏、算子命中清单；不抽取表达式、不写向量库。
- **产出**：`manifest.jsonl`、覆盖对账小结。
- **验收闸**：
  1. manifest 行数 = 三个目录 md 实际总数（启动时复核 §4 数字）；
  2. 任一条目可复算 sha256 与原文一致；
  3. 原始文件零改动（读完即关，不写回 reference/ 与 staging）。

### Stage 1 · 片段抽取 + 静态校验
- **输入**：manifest 命中代码块/算子的篇目。
- **动作**：复用旧管线的片段识别与静态校验（详见 §8）；逐片段判本地合规，产出候选与拒绝两类。
- **产出**：`fragments_candidate.jsonl`、`rejected.jsonl`（含排除原因分布）。
- **验收闸**：
  1. 候选片段算子全部在本地白名单内，**0 条**含 `add`/`multiply`/`trade_when`/`rank_by_side` 函数名，**0 条**含裸二元 `+`/`*`（Decision #3，AST 闸）；
  2. 拒绝原因按旧管线既有口径归类（18 类，以 `full_scan_summary.exclusion_reasons` 为准），TOP 原因分布落盘；
  3. 括号/占位符不配对、Python/NLP/网络脚本片段一律进 rejected，不进候选。

### Stage 2 · 骨架归一 + 跨源去重 + 红线打标
- **输入**：候选片段。
- **动作**：字段→`{field}`、数字→`{n}`、分组→`{group}` 归一；按 `skeleton_sha256` 归并 origins；与旧 224 骨架、`templates_50_50.json`、全算子模板比对；匹配黑名单归一表达式打 `blocklist_match`；跨字段族标 `single_dataset=false`。
- **产出**：`catalog.jsonl`、`dedupe_report.json`。
- **验收闸**：
  1. `skeleton_sha256` 在 catalog 内唯一；
  2. 每条目 ≥1 个可回链 origin（post_id + line + sha256）；
  3. 命中黑名单或违禁算子的条目 0 条进入未标记候选（必须显式打标并移出主目录）；
  4. 去重报告给出「合并前片段数 → 唯一骨架数 → 与既有资产重合数」。

### Stage 3a · MVP：结构化清单 + 查询（**本轮采纳，先行交付**）
- **动作**：基于 `catalog.jsonl` 提供结构化查询（按算子、分组槽、类别、source_side、状态过滤；骨架哈希精确查重）。先以脚本/CLI 形式交付，MCP 工具视使用情况再挂。
- **验收闸**：
  1. 给定算子/类别查询能返回对应骨架与溯源；
  2. 清单可导出，字段与 §6.1 一致；
  3. 配套单测：schema 解析、状态/证据标签枚举合法、`template_id` 唯一。

### Stage 3b · 完整版：独立检索表（**已落地 2026-12-03**）
- **动作**：独立 LanceDB 表 `wqb_template_catalog`（独立 DB 目录 `data/forum_kb/templates/lancedb_data/`，与 QA 库物理分离），结构化 `where`/Python 过滤 + 骨架精确匹配 + 向量召回（嵌入对象：骨架公式文本 + 算子 + 中文结构标签；`economic_idea` 暂空）；`server.py` 增第三个工具 `search_wqb_templates`，复用现有懒加载与混合检索封装。
- **嵌入模型**：复用现有 `BAAI/bge-small-zh-v1.5` 本地权重（只读引用，不另下模型）；dim 512，查询统一加检索指令前缀，与建库同嵌入空间。
- **验收闸**：
  1. 表内条目数与 `catalog_classified.jsonl` 一致：**439 = 439**；
  2. 结构化过滤（无查询词走全表过滤）与向量/混合召回两路冒烟均有命中；
  3. 新工具不影响现有两个 QA 工具：`verify_mcp.py` round-trip 通过，forum_kb 单测 29 例全绿；表重建后需重启 MCP 服务清缓存（沿用现有坑）。

### Stage 4 · 证据回填（本方案不执行，仅预留字段）
- 后续由回测台账/PC 结果回填 `status`、`crowded`、`coordinates`、`evidence_tag`；回填必须引用匹配证据（同地区/宇宙/数据集/设置），精修批 `S3-*`/`PC*-*` 不作模板证据（对齐 ADR-0003）。

## 8. 复用与改造点（对齐现有代码，避免重造）

| 能力 | 现状 | 本方案处置 |
| --- | --- | --- |
| 片段格式识别 | `forum_template_audit.py::extract_fragments` | **全部移植**到 `scripts/template_kb/fragments.py`，运行时不 import legacy_core；源码行为对齐并配单测（决策 2026-12-03：解耦） |
| 静态校验/参数域 | `strict_unary`、`strict_parameter_check`、`_local_checks` + PLY `ExpressionValidator`/`ASTNode`/`supported_functions` | 整组移植到 `scripts/template_kb/validator/`（含 `parsetab`/算子字典/`validOp.json` 若有），去掉 legacy 包内导入；算子白名单以移植后的 `supported_functions` ∩ 全算子模板调用名为准；**不在实时清单的算子不投模拟探测**（对齐偏好） |
| 骨架归一/哈希 | audit 内 regex 归一 + sha256 | 移植复用口径；保证与旧 224 骨架哈希可比 |
| 黑名单 | `buggy_templates_blocklist.json` | 读取匹配，不修改 |
| QA 建库链路 | `ingest_forum/ingest_official/build_index/server` | **不复用其 QA 原子化**；Stage3b（暂缓）若建表，仅复用 `build_index.py` 的嵌入/建表与 `server.py` 懒加载/混合检索封装 |
| 精选模板 | `templates_50_50.json` | 作为去重比对来源与 `source_side` 标注来源，不回写 |

新脚本目录：`scripts/template_kb/`（manifest / fragments / validator / audit / catalog / query 分文件），测试落 `tests/unit/`。**不在 `legacy_core/Core/tools/` 内改旧脚本；运行时不依赖 `legacy_core` 包导入。**

## 9. 不变量与红线（防漂移硬约束）

1. **只读保护区**：`reference/`、`legacy_core/Core/runtime_data/`、旧 `forum_catalog/` 产物只读取证，不删不改不迁移。
2. **纯挖掘边界**：不调用 submit、check_correlation、cache_submitted、save_reference_pc；不打标签、不做提交规划；不接 daemon 队列。
3. **Decision #3 禁令**：骨架与实例中禁止 `add(+)`、`multiply(*)`、`trade_when`；双分支只认 `min(rank(A),rank(B))` / `reverse(min(...))` 形态。
4. **单数据集约束**：一条模板非分组字段同属一个数据集；跨字段族实例打 `single_dataset=false` 并隔离。
5. **D1 口径**：模板条目记录 Delay 锁定 D1 口径；不产出 D0 回测结论。
6. **证据纪律**：无回测/PC 证据前状态默认 `UNTESTED`、证据标签 `U`、`crowded=null`；禁止把本地静态通过表述为「有效/已验证」。
7. **可复现**：同输入重跑，骨架集合与 `skeleton_sha256` 必须一致；每次抽取落 manifest 与拒绝台账。
8. **测试伴随**：新模块配 `tests/` 单测与 AST 校验（AGENTS.md 红线 6）。

## 10. 决策记录（2026-12-03 用户拍板）

| # | 决策点 | 结论 |
| --- | --- | --- |
| 1 | 检索形态 | **先走 Stage3a**（JSONL 结构化清单 + CLI 查询，无向量表）；Stage3b 原暂缓，**2026-12-03 评估后启动并落地**：独立 LanceDB 表 + 第三 MCP 工具 |
| 2 | 复用方式 | **全部移植到 `scripts/template_kb/` 解耦**；运行时不 import `legacy_core` 包，旧源码仅作只读参照与行为对齐基准 |
| 3 | 内容口径 | **只要现成 FastExpression 模板**；无可执行表达式的概念/思想帖直接排除，不建 ideas 分流清单 |
| 4 | 嵌入模型 | Stage3b 复用现有 `bge-small-zh-v1.5` 本地权重（只读引用）；3a 阶段不涉及嵌入 |
| 5 | PLY 依赖（Stage1 前置） | **装 `ply` 到 `brain-learn` 环境**；整组移植 `validator.py` + `parsetab.py`，解析行为与旧管线对齐；不 vendor 第三方源码、不自写解析器 |
| 6 | 单数据集隔离（2026-12-03 review 复核） | 跨字段族骨架打 `single_dataset=false` 并移入隔离池（原因 `CROSS_FIELD_FAMILY`）；抽象槽位别名不计入族判定 |
| 7 | 负号方向位（2026-12-03 review 复核） | 归一**保留前导负号**，`-x` 与 `x` 拆为不同骨架；哈希基准相对旧 224 口径变更，旧目录重合数以新库实测为准 |
| 8 | 裸二元符号闸（2026-12-03 知识库核查后定） | 核查结论：平台层 `add`/`multiply` 为 VERIFIED 合法算子，禁令是项目内部 Decision #3 策略；配置 `operators_gold_81.json`（`forbidden_binary_symbols=["+","*"]`）、冻结基线四阶段管线、生产 `expr_validator` 三处一致。**对齐生产粗闸**：AST 二元节点出现 `+`/`*` 即拒（不区分两侧是否常数，`信号*N`/`信号+N` 一并拒）；减法 `-`、除法 `/` 放行，一元负号保留。Stage1 层拒绝 `FORBIDDEN_BINARY_SYMBOL` |
| 9 | `rank_by_side` 归类纠正（2026-12-03 全量禁令复核） | legacy 旧管线与生产 Decision #3 禁令均**不含** `rank_by_side`；旧文档实证其被排除原因是「当前账户暂无该算子权限」，属权限缺失而非策略红线。从 `FORBIDDEN_OPERATORS` 移到 `NO_PERMISSION_OPERATORS`，拦截不变（白名单外兜底），拒绝原因单列 `NO_PERMISSION_OPERATOR:<op>`；是否纳入需实时 `get_operators` 复核本 Gold 账号权限 |

## 11. 风险与已知局限

- **通过率低**：旧管线 75276 片段仅 224 骨架通过；新料 10905 篇中预计可复用骨架量级有限，**不预设数量承诺**，以 Stage2 去重报告实测为准。
- **覆盖率上限**：多元回归、向量算子、依赖局部变量/散文概念的表达式按保守口径排除；这类骨架不强行收录。
- **经济语义标注弱**：`economic_idea` 初版可空；若要批量生成需走 LLM 网关，质量与成本另估。
- **QA 论坛表计数滞后**：`index_meta.json` 记论坛表 0 行为过时元信息，表实际 264 行在线可用；Stage3b 复用 server 封装不受影响。
- **来源偏倚**：admin/top100 骨架可能更拥挤；`crowded` 只能在拿到 PC 证据后回填，本库不做拥挤结论。
- **白名单偏紧（Stage1 实测）**：算子白名单 = `supported_functions`(186) ∩ `all_operator_templates.py` 调用名(55)，剔违禁/回归后约 **53** 个；`ts_co_skewness/ts_co_kurtosis/ts_theilsen/group_vector_proj` 等未进模板库文件的平台算子会被 UNKNOWN 拒掉，这是旧管线既有保守口径，本轮不放宽；若要扩白名单需另行评估并对照官方实时算子清单。

## 12. 启动前复核清单

- [x] 决策点 §10.1–10.5 已拍板（2026-12-03）。
- [x] 复核 §4 语料计数与旧 catalog 数字（manifest 实跑为准）。
- [x] 确认 `scripts/template_kb/` 与 `data/forum_kb/templates/` 目录归属不触碰只读区。
- [x] Stage1 前置：PLY 已装入 `brain-learn`，移植后校验器独立加载通过。

## 13. 执行台账（2026-12-03 落地，Stage0–3a）

| Stage | 实测结果 | 产物（`data/forum_kb/templates/`） |
| --- | --- | --- |
| 0 指纹 | 11891 篇（reference 518 / posts 10905 / articles 468），70.92M 字符，2270 围栏；抽样 sha 复算一致 | `manifest.jsonl`、`manifest_summary.json` |
| 1 抽取校验 | 143059 片段 → 候选 **2423**、拒绝 140636；候选 0 违禁、0 括号不配平；Decision#3 违禁函数 `FORBIDDEN_OPERATOR` 3032 条、无权限算子 `NO_PERMISSION_OPERATOR:rank_by_side` 28 条、裸二元符号 `FORBIDDEN_BINARY_SYMBOL` 89 条（`+`/`*`）；articles 仅 5 条 | `fragments_candidate.jsonl`、`rejected.jsonl`、`extract_summary.json` |
| 2 归一去重 | 2423 片段 → **424 唯一骨架**；干净 **357**、隔离 **67**（跨字段族 64 + 黑名单归一 4，1 条双命中）；多来源骨架 135；旧 catalog 重合 189/224；50_50 重合 6 | `catalog.jsonl`、`catalog_quarantine.jsonl`、`dedupe_report.json` |
| 3a 结构化查询 | 干净目录分布：FORUM_NEW 262 / MIXED 25 / ADMIN_ORIGINAL 51 / TOP100 8；全 MATRIX | `query.py` CLI（`--json` 可导出） |
| 3a 浏览看板 | 346 条内联单文件 HTML：搜索/来源/标记/分组槽筛选、排序、分页、卡片展开原始表达式与溯源；内联 JSON 已转义 `<` 防脚本块提前闭合 | `templates_viewer.html`（生成器 `build_html.py`） |
| 3a 分类分层 | 干净池 **346**、剔退化恒等骨架 **11**（含嵌套同构自减/自除）；结构族 截面 38 / 时序 111 / 复合 168 / 组内基准 9 / 其他 15 / 一元 5；复杂度 一元 100 / 两阶 154 / 复合嵌套 92；热度 高共识 12 / 共享 119 / 长尾 215；旧目录重合 129、新骨架 217；待复核 20（域敏感/市场常数/窗口超限） | `catalog_classified.jsonl`、`catalog_degenerate.jsonl`、`quality_summary.json`（分类器 `classify.py`） |
| 3b 向量检索 | 独立表 `wqb_template_catalog` **346 行**（=分类干净池），BGE-small-zh + FTS ngram 混合检索（dim 以 `index_meta.json` 实写为准）；CLI `search.py` + MCP 工具 `search_wqb_templates`；结构化过滤（算子/族/热度/来源/新旧）+ 语义召回两路冒烟均命中；过滤后不足 top_k 梯度放大召回池重查；既有两 QA 工具无回归（forum_kb 29 例绿） | `lancedb_data/wqb_template_catalog.lance`、`index_meta.json`；脚本 `texts.py`/`embedding.py`/`build_index.py`/`retriever.py`/`search.py` |

- 代码：`scripts/template_kb/`（`kb.py`/`manifest.py`/`fragments.py`/`audit.py`/`validator/`/`catalog.py`/`query.py`/`classify.py`/`build_html.py`/`texts.py`/`embedding.py`/`build_index.py`/`retriever.py`/`search.py`/`README.md`）；MCP 第三工具薄封装于 `scripts/forum_kb/server.py::search_wqb_templates`。
- 测试：`tests.unit.test_template_kb_audit` / `_catalog` / `_query` / `_classify` / `_texts` / `_retriever` / `_mcp`，共 **63 例全过**（须在 `brain-learn` conda 环境跑）；forum_kb 既有 **29 例**无回归。
- 口径对齐：骨架占位符 `{field}`、分组 `GROUP`、数字 `N`。**2026-12-03 口径变更**：前导负号显式保留（`-x` 与 `x` 不再并为同一骨架），与旧 224 骨架哈希不再完全可比，旧目录重合以新库实测为准。
- 分层口径：族按算子归属判定（多族或 ≥3 算子归 composite）；热度按来源数 ≥10 共识 / 2–9 共享 / 1 长尾；退化判定为顶层同构子式自减 `A-A` 或自除 `A/A`（括号配平切分，支持嵌套；合法标准化比值两侧不同不判退化）。
- 单数据集口径：成员实例按字段族归组（`base` / 前缀族 / `other:<字段>`，抽象槽位别名不计），跨族骨架打 `single_dataset=false` 并隔离为 `CROSS_FIELD_FAMILY`。
- 3b 已知局限：① bge-small-zh 对中文经济词语义召回偏弱，精确检索靠算子/结构族过滤兜底；② `economic_idea` 暂空，嵌入文本为骨架+算子+中文结构标签；③ 同进程 QA 与模板各持一份 BGE 单例（未合并，小内存代价）；④ 表重建后需重启 MCP 服务清表缓存；⑤ 禁令闸已在 AST 层补齐裸二元 `+`/`*`（决策 8，对齐生产粗闸）；已知粗闸代价：`信号*N` 常数缩放、`信号+N` 平移、`信号*-1` 取反同样被拒，若后续要放行常数侧运算需单独评估并与生产闸口径对齐。
- 待办：证据位（status/crowded/coordinates/economic_idea）留待回测台账回填；待复核 20 条探针前先核域敏感/市场常数/窗口口径。
