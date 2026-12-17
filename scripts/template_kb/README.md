# template_kb · 独立 Alpha 模板知识库

从原始论坛/文章 Markdown 抽取 FastExpression **模板骨架**，归一去重后形成可结构化检索的目录。
与 QA 知识库（`scripts/forum_kb/`）分离：QA 存经验文字，本库存表达式骨架 + 完整溯源。

## 边界（红线）

- 只收现成可执行的单字段一元变换骨架；纯概念/思想帖、Python 脚本、NLP/网络代码不收。
- 不回测、不仿真、不提交、不打标签；状态默认 `UNTESTED`、证据标签 `U`、`crowded=null`。
- Decision #3 禁令算子（`add`/`multiply`/`trade_when`）一律拒绝；裸二元 `+`/`*` 与其函数形式等价，同闸拦截（对齐生产 `expr_validator` 粗闸，常数缩放/取反也一并拒）；一元负号保留，减法 `-`、除法 `/` 不在禁令内；跨字段族实例打 `single_dataset=false` 并移入隔离池。
- 账号无权限算子（当前仅 `rank_by_side`）单独归 `NO_PERMISSION_OPERATOR`：非 Decision #3 策略禁令，拦截口径同白名单外，是否纳入需实时 `get_operators` 复核本 Gold 账号权限后再定。
- 运行时自包含，不依赖任何已剥离的旧引擎包；表达式校验器为独立移植版本，口径与历史粗闸对齐。
- 产物在 `data/forum_kb/templates/`（`data/*` 已 gitignore，不入库）。

## 管线（Stage 0 → 3a）

| Stage | 脚本 | 输入 | 产物 |
| --- | --- | --- | --- |
| 0 指纹盘点 | `manifest.py` | 三个语料桶原始 md | `manifest.jsonl`、`manifest_summary.json` |
| 1 抽取校验 | `extract.py` | `manifest.jsonl` | `fragments_candidate.jsonl`、`rejected.jsonl`、`extract_summary.json` |
| 2 归一去重 | `catalog.py` | 候选片段 | `catalog.jsonl`（干净）、`catalog_quarantine.jsonl`（隔离）、`dedupe_report.json` |
| 3a 结构化查询 | `query.py` | `catalog.jsonl` | 终端清单 / `--json` 导出 |
| 3a 分类分层 | `classify.py` | `catalog.jsonl` | `catalog_classified.jsonl`（干净+标签）、`catalog_degenerate.jsonl`（退化恒等）、`quality_summary.json` |
| 3a 浏览看板 | `build_html.py` | `catalog_classified.jsonl` | `templates_viewer.html`（自包含单文件） |
| 3b 向量建表 | `build_index.py` | `catalog_classified.jsonl` | 独立 LanceDB `lancedb_data/wqb_template_catalog.lance`、`index_meta.json` |
| 3b 混合检索 | `retriever.py` / `search.py` | 向量表 | CLI 查询；MCP 工具 `search_wqb_templates`（挂在 `forum_kb/server.py`） |

### 运行（brain-learn 环境，已装 `ply`）

```powershell
python scripts/template_kb/manifest.py
python scripts/template_kb/extract.py
python scripts/template_kb/catalog.py
python scripts/template_kb/classify.py
python scripts/template_kb/build_html.py
python scripts/template_kb/build_index.py   # 3b 建向量表（含冒烟自检）
python scripts/template_kb/search.py --query "时序动量排名" --operator ts_mean
```

常用查询：

```powershell
python scripts/template_kb/query.py --source-side ADMIN_ORIGINAL --limit 20
python scripts/template_kb/query.py --flag domain_sensitive
python scripts/template_kb/query.py --skeleton tpl.829bd31f8bf03c42
python scripts/template_kb/query.py --keyword hump --json
```

## 模板条目字段（`catalog.jsonl`）

- `template_id` / `skeleton` / `skeleton_sha256`：骨架与去重主键（占位符 `{field}`、分组 `GROUP`、数字 `N`、串 `PARAM_STRING`，口径与旧 224 骨架哈希可比）。
- `formula_matrix` / `formula_vector` / `raw_expression`：代表实例与全部原始表达式实例。
- `slots`：`field_count` / `group_slots` / `numeric_slots` / `abstract_fields`。
- `operator_list` / `op_count` / `function_count` / `nesting_depth`（AST 递归深度，非括号计数）/ `field_type`。
- `field_families`：成员实例字段归属的数据集族集合（`base` 行情族 / `mdl110` 等前缀族 / `other:<字段>`）；抽象槽位别名不计入。
- `source_side`：`ADMIN_ORIGINAL` / `TOP100_2026Q4` / `FORUM_NEW` / `MIXED`。
- `origins[]`：post_id、bucket、路径、行号、原文 sha256、表达式 sha256、抽取格式（可回链原文）。
- `status` / `crowded` / `evidence_tag` / `coordinates` / `economic_idea`：证据位，回测后回填，本轮不填。
- `flags`：`decision3_compliant`、`single_dataset`（成员实例同属一个数据集族才为 True，否则隔离）、`blocklist_match`、`market_constant`、`domain_sensitive`、`window_overflow`。
- 分类标签（`catalog_classified.jsonl`，`classify.py` 产出）：`category`（截面排名/时序/复合/组内基准/一元变换/其他）、`template_class`（一元/两阶/复合嵌套）、`heat`（高共识/共享/长尾）、`risk_review[]`、`degenerate`、`legacy_overlap`。退化恒等骨架（相同调用自减/自除）单独进 `catalog_degenerate.jsonl`，不进干净池。
- 向量表行（`wqb_template_catalog`，`build_index.py` 产出）：`template_id` / `skeleton` / `operator_list`(JSON) / `category` / `template_class` / `heat` / `source_side` / `field_type` / `legacy_overlap`(yes/no) / `risk_review`(JSON) / `origins_count` / `text`（嵌入+FTS 文本）/ `vector`（512 维归一化）。检索过滤维度：算子、结构族、热度、来源侧、新旧。

## 测试

> 必须在 `brain-learn` conda 环境运行（已装 `ply` / `mcp` / `sentence_transformers`）；系统默认 Python 缺这些依赖会报校验器不可用。

```powershell
conda activate brain-learn
python -m unittest tests.unit.test_template_kb_audit tests.unit.test_template_kb_catalog tests.unit.test_template_kb_query tests.unit.test_template_kb_classify tests.unit.test_template_kb_texts tests.unit.test_template_kb_retriever tests.unit.test_template_kb_mcp
```

## 已知局限

- 算子白名单 = `supported_functions`(186) ∩ 全算子模板库调用名(55)，剔违禁/回归后约 53 个；未进模板库文件的平台算子会被 UNKNOWN 拒绝（旧管线既有保守口径）。
- 全量为 MATRIX；VECTOR/多元/回归/向量算子本轮排除。
- 3b 嵌入复用 `bge-small-zh-v1.5` 本地权重（dim 以 `index_meta.json` 实写为准，归一化）；bge-small-zh 对中文经济词语义召回偏弱，精确检索靠算子/结构族过滤兜底；`economic_idea` 暂空，嵌入文本为骨架+算子+中文结构标签。
- 表重建后重写 `index_meta.json`，server 端 `_open_table` 按签名（built_at + mtime）自动重载，无需重启 MCP 服务（改 `server.py` 代码仍须重启）；同进程 QA 与模板共用 `kb_common` 的进程级 BGE 单例（`embedding.py` 委托 `kb_common.get_embedding_model()`，模型/指令常量亦 re-export 自 `kb_common` 单一真源，`load_kb_common()` 负责路径引导与模块名归一）。
- 骨架归一**保留前导负号**：`-rank({field})` 与 `rank({field})` 是方向相反的不同骨架；该口径 2026-12-03 起变更，与旧 224 骨架哈希不再完全可比，旧目录重合数以新库 `dedupe_report.json` 实测为准。
- 禁令闸在 AST 层拦截：函数名 `add`/`multiply`/`trade_when`，以及二元 `+`/`*`（语法糖等价）。口径对齐生产 `expr_validator` 的粗闸：不区分两侧是否常数，`信号*N`、`信号+N` 同样拒；减法 `subtract(-)`、除法 `divide(/)` 放行，一元负号（方向位）保留。依据：平台层 `add`/`multiply` 为 VERIFIED 合法算子，禁令是项目内部 Decision #3 策略（配置 `operators_gold_81.json` 的 `forbidden_binary_symbols`、冻结基线四阶段管线、生产校验器三处一致）。`rank_by_side` 不属此列：它是账号当前无权限（legacy 文档实证），单独归 `NO_PERMISSION_OPERATOR`，待实时接口复核权限。
- `validator/parsetab.py` 为 PLY 自动生成表（文件头标注 Do not edit）；PLY 大版本升级后若解析异常，删除该文件让 yacc 重新生成即可。
- **改 `server.py` / 新增工具后**：`brain-kb-mcp` 容器是 bind 挂载 `/app`（代码非打进镜像），但运行中的 Python 进程不热重载，必须 `docker restart brain-kb-mcp` 拉起新代码；之后 WorkBuddy 侧还需在连接器面板重连该 MCP（或彻底重启 WorkBuddy）刷新工具列表缓存 `~/.workbuddy/mcp-tool-list.json`，否则客户端仍只显示旧工具。
