# BRAIN 提交检测项与门限速查（按检测项查阈值）

> 本文是检索用汇总：每一条都标注官方原文出处（`staging/forum_import/articles/…` 为 Help Center 原帖，
> `docs/official_guides/…` 为本地汇编）。**凡与原文冲突，以原文为准**；标注「本地实测」的不是平台条文。
> 目的：解决此前同一索引里 `Sharpe 1.25` 与 `Sharpe 1.58` 并存、看起来互相矛盾的问题（两者是不同检测项）。

## 0. 一句话辨析：1.25 与 1.58 是两道不同的线

- `1.25` 是**平台基础 Sharpe 检测**的通过线（D1；D0 为 2.0），官方 FAQ 明写，见 §1。
- `1.58` 是**本项目自己的入选门槛**（高于平台线，属自定筛选标准），不是平台条文，见 §9。
- 所以「D1 Sharpe 要 1.25 还是 1.58」的正确回答是：平台过关 1.25；本项目内部收进候选池按 1.58，两者不冲突，只是主体不同。
- 相关系数同理：**平台 Prod Correlation cutoff 是 0.7，但本项目写死 0.65**，筛因子只认 0.65，不要按 0.7 放行（见 §5）。

## 1. 检测项总表

| 检测项 | 触发/口径 | 阈值（原文） | 出处 |
| --- | --- | --- | --- |
| Sharpe（基础） | IS 全区间 Sharpe | D1 > 1.25；D0 > 2.0 | `[13] Intermediate Pack - Understanding Results`；`How is Fitness calculated` |
| Turnover | 日均换手 | 通过区间 1%–70%；建议 < 40% | `[13] Intermediate Pack`；`How to improve Turnover` |
| Fitness | return / turnover / Sharpe 的函数 | 官方只给"函数关系"，未给单一通过线；本地按 ≥1.0（D1）、≥1.5（D0） | `How is Fitness calculated`（关系）；`BRAIN-官方文档核心总结.md`（数值，二手） |
| 权重集中度（weight / concentration） | 单票权重占 book 比例 | 单票 ≤ 10%；`truncation=0.1` 即 10% 上限 | `Weight Coverage common issues and advice` |
| 权重覆盖（coverage） | 多空两侧股票数 | 任一侧 < 10 只、或合计 < 20 只易失败；起始段覆盖低于终值 60% 建议剔除 | 同上 |
| Sub-universe Sharpe | 下一档更流动宇宙复算 | `subuniverse_sharpe >= 0.75 * sqrt(subuniverse_size / alpha_universe_size) * alpha_sharpe` | `How do I resolve this error: Sub-universe Sharpe NaN is not above cutoff` |
| 最不流动 50% 成本后 Sharpe | 最不流动一半标的的成本后表现 | `threshold = 52.5% × AfterCostOriginalSharpe` | `Error message: Most illiquid 50% instruments after cost Sharpe…` |
| Self-correlation | 与本人历史 alpha 相关 | cutoff 0.7；且"表现未高出 10% 以上"才判失败 | `Ideas to clear the submission test - Self-correlation 0.9588 is above cutoff of 0.7…` |
| Prod correlation | 与全平台 alpha 相关 | 平台 cutoff **0.7**（二手流程图注，官方 FAQ 无数字原文）；**本项目一律按 0.65 写死**（更严，留 5bp 缓冲） | 平台值：`BRAIN-官方文档核心总结.md`（二手）；项目值：`AGENTS.md` / 本项目规则 |
| IS Ladder | 阶梯窗口显著性 | 平台专有，阈值解析式计算，**不公开具体数值** | `What is ISladder test and how is it constructed?` |
| 2Y Sharpe | 近 2 年窗口 Sharpe | 平台有 `LOW_2Y_SHARPE` 检测项（阈值未公开）；本项目自定 2Y ≥ 2.02（**非官方条文**） | 本地 `REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md`；`docs/agents/OPTIMIZATION_LEDGER.json` |
| 单 Alpha 结构（PPA） | 算子/字段去重计数 | ≤8 唯一算子、≤3 唯一字段（`ts_backfill`/`group_backfill` 与分组字段豁免）——**本地规则，非官方条文** | 本地 `AGENTS.md` / PPA 流程 |

## 2. 指标定义（官方原文）

- 年化收益：`Annual Return = annualized PnL / Size`
- 日换手：`Daily Turnover = Trading_volume / 2 * Size`
- 夏普：`Sharpe = Avg(return) / Std_dev(return)`
- Fitness：收益、换手、夏普三者的函数（官方只说"函数"，未展开公式）；论坛流传形式为 `Sharpe * sqrt(|returns| / max(turnover, 0.125))`，属二手。
- 出处：`How is Fitness calculated`（Help Center）。

## 3. Sub-universe 检测怎么算

平台把 alpha 的权重 `Pasteurize` 到目标宇宙（非子宇宙标的置 NaN）→ 做市场中性化并缩放回原规模 → 用这套权重算 PnL 与 Sharpe，再与下式比较：

```
subuniverse_sharpe >= 0.75 * sqrt(subuniverse_size / alpha_universe_size) * alpha_sharpe
```

官方例子：USA `TOP3000` 的 alpha（Sharpe 2.73）在 `TOP1000` 上的门槛 = `0.75 * sqrt(1000/3000) * 2.73 = 1.18`；子宇宙实测 1.17 即判失败。
改善方向：避免 `rank(-assets)`、`1-rank(cap)` 这类规模乘子；把流动/非流动两段分别衰减。
出处：`How do I resolve this error: Sub-universe Sharpe NaN is not above cutoff`。

## 4. 权重与覆盖（weight / coverage）不是一回事

- 权重集中度：单票上限 10% of book，用 `truncation` 控制（0.1 = 10%）。
- 权重覆盖：任一侧少于 10 只、或两侧合计少于 20 只，极易失败；起始段覆盖低于终值 60% 建议直接剔除。
- 常用补救：`group_count(is_nan(x), market) > 40 ? x : nan`、`ts_backfill(x, 2)`（隔日缺失）、`ts_backfill(x, 60)`（季度基本面）、`rank`/`group_rank`/`zscore` 压极值。
- 注意：SPC 里的 "segment coverage"（14 个 segment 至少覆盖 5 个）是**竞赛口径**，与本条无关，查"覆盖率"时别混。
- 出处：`Weight Coverage common issues and advice`、`What is the segment coverage requirement?`。

## 5. 相关性两关

- Self-correlation：与**自己**历史提交比，cutoff 0.7；判失败的条件是"高度相关 **且** 表现没有高出 10% 以上"。解法是换数据集、换算子集、换思路，而不是微调参数。
- Prod correlation：与**全平台**比。平台 cutoff 为 **0.7**（此数字只见于本地汇编的流程图注，官方 FAQ 未给原文）；**本项目不看 0.7，一律按 0.65 写死**——即本地筛因子时 PC 必须 < 0.65，留出缓冲，不要踩着 0.7 走。
- 出处：`Ideas to clear the submission test - Self-correlation…`；`BRAIN-官方文档核心总结.md`。

## 6. 最不流动 50% 的成本后检测

`Threshold = 52.5% × AfterCostOriginalSharpe`：把最不流动的一半标的单独算成本后 Sharpe，低于这个比例即失败。
改善方向：给不流动段更高权重、对不流动段单独设衰减、用 `group_neutralize` / `vector_neut` 对冲 size 与流动性因子。
出处：`Error message: Most illiquid 50% instruments after cost Sharpe is above cutoff of original universe`。

## 7. IS Ladder

平台专有的显著性检验，阈值由解析式计算，官方**不公布**具体数值；能拿到的信息只有"它属于防假阳性随机信号的统计检验"。
实践中把它当成黑箱门槛：只要 2Y / 分年 Sharpe 塌陷，先按 §9 修补，别试图反推公式。
出处：`What is ISladder test and how is it constructed?`。

## 8. 常见失败 → 先修哪一项

| 报错/症状 | 优先修 |
| --- | --- |
| `LOW_SHARPE` | 换数据集/换模板，别在低基数上死磕 |
| `LOW_FITNESS` | 提收益或降换手（换手权重最大） |
| `HIGH_TURNOVER` / 换手 > 70% | `ts_decay_linear`、`hump`、提高 `decay` |
| `LOW_TURNOVER` / 换手 < 1% | 缩短窗口、提高信号频率 |
| `CONCENTRATED_WEIGHT` | 降 `truncation`、`rank` 化、`ts_backfill` 补覆盖 |
| `LOW_SUB_UNIVERSE_SHARPE` | 去规模乘子、分流动性衰减（见 §3） |
| `SELF_CORRELATION` / `PROD_CORRELATION` | 换算子集/换数据集/换地区，或把 Sharpe 拉高 10% |
| 2Y 塌陷（`LOW_2Y_SHARPE`） | `group_zscore`/`group_rank`/`group_neutralize(subindustry)` + 前置平滑（`ts_mean 22`、`ts_decay_linear 10`） |

## 9. 2 年窗口检测与本项目门槛（非平台条文）

平台在提交检查里会给出 `LOW_2Y_SHARPE`（近两年窗口的 Sharpe 检测）。平台侧的通过阈值未公开；能查到的是检查项名与失败提示。

本项目在此之上自定了更严的入选线，用于候选池分层（**不是平台规则**）：
- 三阶段冲 `POOL_S`：`Sharpe ≥ 1.58`、`Fitness ≥ 1.0`、`2Y ≥ 2.02`、`0 FAIL`；
- 二阶段冲 `POOL_A`：`Sharpe 1.25–1.45+`（即刚过平台线这一段）。

出处：本地 `docs/整理与研究/records/rules/REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md`、`docs/agents/OPTIMIZATION_LEDGER.json`。
