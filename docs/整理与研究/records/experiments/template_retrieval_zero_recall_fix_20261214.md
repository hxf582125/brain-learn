# search_wqb_templates 召回失效排查与修复记录

- 日期：2026-12-14
- 范围：`brain-learn`（本项目）；未改动下游 `brain-skills-baseline`
- 结果：**已定位根因并修复**，模板检索 6/6 典型 query 均正常召回，官方/论坛两路无回归

## 一、结论（根因定位）

`search_wqb_templates` 的"零召回"不是数据或索引本身损坏，而是 **`scripts/template_kb/retriever.py` 的失败处理存在三处叠加缺陷**，把"一次瞬时故障"固化成"进程期永久 0 召回"：

1. **负缓存永久化（主因）**：`_open_table()` 在表读取失败时执行 `_table = False`。此后进程存活期内每次调用都走 `return _table or None` 直接返回 `None`，`search()` 立即 `return []`。任何一次瞬时故障（表尚未建、目录挂载未就绪、索引重建间隙）都会把模板检索**永久**打成 0 召回，且无日志、无自愈。
2. **异常静默吞没**：`_hybrid()` 的 hybrid 与纯向量两条降级路径 `except Exception` 均无任何日志。FTS 索引异常/版本不兼容导致双通道失败时，返回 `[]` 与"语义上确实无相关骨架"在外部表现完全一致，无法区分、无法排障。
3. **`list_tables()` 用法脆弱**：`_open_table()` 用 `TEMPLATE_TABLE in db.list_tables()` 直接判断。lancedb 0.41.0 的 `list_tables()` 返回**有状态迭代器** `TableListing`（无 `len`、迭代即消耗），`in` 结果随调用次序漂移。而同仓库里**正常工作**的官方/论坛检索路径（`server.py::get_tables`）用的是 `set(db.list_tables())`——这一差异是"模板路坏、官方/论坛路好"的直接对照证据。

结论：数据与索引当前完好（346 行、向量 dim=512 非全零、FTS ngram 索引在位），因此修复以**加固失败路径 + 增加结构化兜底**为主，无需重建索引、无需换模型。

## 二、排查证据（按序）

| 步骤 | 结果 |
| --- | --- |
| 1. 表可读性 | 本地与容器内 `len(table)=346`，`TEMPLATE_DB_DIR` 均解析正确（`<repo>/data/forum_kb/templates/lancedb_data`） |
| 2. 向量非空 | 346 行 vector 维度 `{512}`，全零行数 `0` |
| 3. hybrid 单跑 | 返回 10 条，不抛异常（FTS 索引 `text_idx` 在位，ngram 2-3，`num_indexed_rows=346`） |
| 4. 纯向量单跑 | 返回 10 条，不抛异常 |
| 5. 复现 0 命中 | **未能复现**——6 个典型 query 本地直跑、容器 `docker exec` 直跑、live MCP 调用均返回 ≥10 条 |
| 6. 环境一致性 | 容器 `brain-kb-mcp` 以 bind mount `D:\code\brain-learn -> /app` 挂载，代码/数据与本地同源 |

补充发现：`list_tables()` 返回的 `TableListing` 为 `Iterator[str]` 且**无 `len()`**；`list(lt)` 消耗迭代器后 `"wqb_template_catalog" in lt` 会从 `True` 翻转为 `False`（实测 T1=True，`list()` 后再 `in`=False），证实第 3 点缺陷的脆弱性。

## 三、修复动作

仅改动 2 个文件（`git diff --stat`：retriever.py +45/-8，test +31）：

1. `retriever.py::_open_table`
   - `db.list_tables()` → `set(db.list_tables())` 物化后再做成员判断；
   - 删除负缓存 `_table = False`，失败改为 `return None`（下次调用重连自愈）；
   - 失败时向 stderr 写诊断日志（表名 + 现有表清单）。
2. `retriever.py::_hybrid`
   - hybrid 失败、纯向量失败两条路径均补 stderr 日志（异常类型 + 消息），失败不再不可见。
3. `retriever.py::search`
   - 新增**通用兜底**：语义/词法双通道召回为空、但存在结构化过滤条件（operator/category/heat/source_side/legacy）时，退化为 `table.search().limit(FULL_SCAN_CAP)` 全表扫描 + Python 侧 `matches_filter` 过滤，保证 `operator=` 等结构化检索在向量与 FTS 双异常时仍可用。
4. `tests/unit/test_template_kb_retriever.py`
   - 新增 `_EmptyVectorTable` 夹具与 2 个用例：`test_structured_fallback_when_semantic_empty`（语义空 + operator 过滤 → 触发全表兜底）、`test_no_fallback_without_filter`（语义空 + 无过滤 → 不返回噪声）。

## 四、前后召回对比

| query | 修复前（下游实测） | 修复后（本地直跑） |
| --- | --- | --- |
| rank ts_delta structure ratio growth 骨架 | 0 | **10** |
| group_rank ts_zscore ts_delta composite margin two-leg non-equal weight（对照） | 1（tpl.1/tpl.4） | **10** |
| bucket 流动性分组 门控 | 0 | **10** |
| days_from_last_change ts_av_diff ts_delta 组合骨架 | 0 | **10** |
| reversal smoothing ts_mean rank | 0 | **10** |
| neutralize rank 组合骨架 | 0 | **10** |

结构化过滤（`operator=`）修复后：`ts_delta / group_rank / ts_mean / group_neutralize` 各返回 5 条。

## 五、验收结果

| 验收项 | 结果 |
| --- | --- |
| 1. 6 个典型 query 至少 4 个 ≥1 条相关骨架 | **6/6 通过** |
| 2. 对照 query（two-leg）命中 group_rank/ts_zscore/ts_delta 骨架 | 通过（不回归） |
| 3. official/forum 两路不受影响 | 通过（live MCP 重启后三工具均正常返回） |
| 4. 346 行向量非空、维度正确 | 通过（dims={512}，全零=0；本次未重建索引） |
| 5. 单测回归 | `pytest tests/` 65 passed |

## 六、后续建议

1. 已通过 `docker restart brain-kb-mcp` 让容器加载修复后代码，live MCP 三工具复测通过。
2. 本次**未换模型、未重建索引**（数据完好，无需）；若后续要将英文算子 query 的语义相关性进一步拉高，可评估 `compose_text` 前置英文算子名或换 `bge-m3` 多语模型——该路径需重跑 `build_index.py`，须在临时表验证召回质量后再原子替换正式表。
3. 运维提醒：`build_index.py` 重建表后仍需重启 MCP 服务清表缓存（`retriever._table` 模块级缓存），此坑与本次修复无冲突，沿用即可。
