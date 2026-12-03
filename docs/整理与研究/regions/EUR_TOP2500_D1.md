# 地区独立作战档案：`EUR / TOP2500 / D1`（泛欧多国市场 · Tier-1 高 Base 首选主力）

> [!IMPORTANT]
> - **战略定位**：`EUR` 是 BRAIN **Tier-1 高 Base Weight 核心市场**之一，且在广州历史 7,894 条回测复盘中 **`EUR / TOP2500` 录得全场最高的平均最优 Sharpe（`2.018`，157 条样本）**！
> - **金字塔现状（2026-11-25 实时核验）**：现有 `26` 条 EUR OS，其中 **`other` 塔倍率最高（`1.5×`）**，而 **`model (1.3×)`、`news (1.4×)`、`sentiment (1.4×)` 均为空白 `0` OS**（`analyst` 仅 `1` OS）！

---

## 1. 欧洲股票市场特征与宇宙/规则说明

- **宇宙范围选择**：官方合法 D1 Universes 为 `TOP2500`, `TOP1200`, `TOP800`, `TOP400`, `TOPCS1600`。
  - **主战宇宙：`TOP2500`** —— 覆盖英/德/法/瑞/荷/北欧等泛欧约 2,500 只高流动性股票，截面宽、容量大、单股集中度风险低；
  - 备选排障宇宙：若遇 `Sub-Universe Sharpe` 不足，可单独在 `TOP1200` / `TOP800` 对照检查大中盘稳定性。
- **市场微观结构**：跨多国、多币种（EUR/GBP/CHF/SEK 等），机构主导，质量/动量/盈利修正与深度新闻情绪信号稳定性极高；**多国池天然支持 `COUNTRY` 中性化**，配 `SUBINDUSTRY` / `REVERSION_AND_MOMENTUM` 消除跨国宏观 beta 非常有效。
- **平台 RA 硬门槛**：`Delay = 1` · `Sharpe > 1.58` · `Fitness > 1.0` · `2Y Sharpe > 1.58` · `1% < TVR < 70%` · `Weight < 10%` · 经验 `Margin ≥ 10bp` · 并发占 **1 槽**。
- **本地 SC 注意事项**：本账号已有 `26` 条 EUR OS，Stage-4 必须用全量同步的 `os_pnl_cache.db` 严查本地 SC `< 0.68`（优先主攻 `0 OS` 的 `model`/`news`/`sentiment` 与新数据集降撞车率）。

---

## 2. 严格分层首轮探针资产（2026-11-25 `cnhkmcp` 实盘核验）

| 梯队 | Dataset ID | 目标塔 (倍率 / 现 OS) | 队列 | 字段类型 & 覆盖率 | 首轮精选清洗字段 |
| :-: | --- | :-: | :-: | --- | --- |
| **P0** | **`news_sentiment_dl`** | `other` (`1.5×` / 4) | **`Alphas=0` 免额** | `VECTOR`, `cov=75.1–77.2%`, `dCov=0.9507` | `min_positive_word_sentiment_inferess`, `negative_word_count_inferess`, `negative_word_sentiment_stddev_inferess`, `positive_word_sentiment_entropy_inferess`, `min_negative_word_sentiment_trna`, `min_positive_word_sentiment_trna` |
| **P0** | **`price_signal_dl`** | `model` (`1.3×` / **0**) | `NORMAL` (`aCnt=1–5`) | `MATRIX`, **`cov=100%`**, `dCov=0.87–0.95` | `raw_trend_indicator_2`, `raw_volume_indicator_2`, `normalized_trend_indicator_6`, `raw_trend_indicator_0`, `raw_volume_indicator_3`, `normalized_trend_indicator_2`, `raw_trend_indicator_1`, `raw_trend_indicator_6` |
| **P1** | **`analyst10`** | `analyst` (`1.3×` / 1) | `NORMAL` (`aCnt=11–16`) | `MATRIX`, `cov=50.2%`, `dCov=1.0` | `anl10_analyst_innovation_tbv_revise_ratio_to_consensus_fy1`, `anl10_analyst_innovation_tbv_revise_ratio_to_close_fy1`, `anl10_analyst_innovation_tbv_innovation_score_fy1` *(严格剔除 `*_det_excflag`/`*_det_indicator`/`*_det_anntime` 等元数据陷阱！)* |

- **中性化轮换序列**：`SUBINDUSTRY` → `COUNTRY` → `REVERSION_AND_MOMENTUM`（前置 `ts_mean(x, 22)` / `ts_decay_linear(x, 10)` 控换手保 `Margin ≥ 10bp`）。
- **独立漏斗快照**：`data/exports/eur_ra_funnel_latest.json`。

---

## 3. 实盘运行与 30 分钟滚动复盘日志

- **2026-11-25 17:26（建档完成）**：完成 `EUR/TOP2500/D1` 实时字段核验与探针队列接入，纳入高 Base 多市场轮巡首位。
- **2026-11-25 17:45（30 分钟巡检 #1 · `news_sentiment_dl` 首波偏弱，静待 `price_signal_dl` 波次）**：
  - `EUR / TOP2500 / news_sentiment_dl`（`Alphas=0` 免额，Wave #1 `32` FULL 耗时 `165.0s`）：`0` 条 `|Sh| ≥ 0.80`，最高仅 `+0.42` / 最低 `-0.40`，`avg_mgn = -0.16bp`，信号偏弱。
  - **方向判断**：无需中途打断服务，等待 Pass 2 对 `EUR / price_signal_dl`（`cov=100%` MATRIX，同系列已在 USA 首波打出 `Sh=1.10 / 2Y=1.84 / Mgn=24.9bp`）进行实盘验证；若 `EUR / news_sentiment_dl` 满 48 条仍无起色，守护进程将自动早停该数据集。

- **2026-11-25 20:16（1 小时定时检查 #2 · 重大方向升级至 `model25` 历史冠军矿脉！）**：
  - `EUR / price_signal_dl` 完成 `68` 条，产出 `4` 条 `POOL_B`（最高 `Jj3wRw7j Sh=+0.90`），但单集天花板偏低。
  - **深度诊断与换轨**：对照 [guangzhou_history_postmortem.md](../records/experiments/guangzhou_history_postmortem.md)，EUR 历史产出 `Sh 2.37–3.26, Fit 2.77, Margin 29.8bp` 的真正核心矿脉是 **`model25`**（`model 1.3×`, 本账号 **`0` OS**）配 1 算子直出 `group_zscore(x, industry)`！现已实时核验 `value_momentum_region_percentile`、`operating_efficiency_component_percentile`、`exclusions_component_percentile`、`regional/mid/long/global_momentum_percentile`（`cov=89–100%`, `dCov=1.0`, `aCnt=5–21`），置顶全队列第 1 顺位并升级 `v4` 4 组完全对称模板（含 1 算子 `group_zscore(x, industry)`）。

- **2026-11-25 21:05（大爆发！`EUR / model25` 单波 32 条直出 5 条 `POOL_S`，最高 `Sharpe = +3.16, Fit = +3.24`！）**：
  - **`legq0aml`**：`group_zscore(value_momentum_region_percentile, industry)` → **`Sharpe = +3.16, 2Y = +2.27, Fit = +3.24, Ret = 13.18%, TO = 11.09%, Margin = +23.78bp`** — **仅差 1 项 `LOW_SUB_UNIVERSE_SHARPE (1.29)`**！
  - **`6XG8EML5`**：`group_zscore(ts_mean(value_momentum_region_percentile, 22), subindustry)` → **`Sharpe = +2.66, 2Y = +2.07, Fit = +2.31, TO = 3.13%, Margin = +60.53bp`** — **仅差 1 项 `LOW_SUB_UNIVERSE_SHARPE (1.04)`**！
  - **`np6JW77q`**：`operating_efficiency_component_percentile` → **`Sharpe = +1.85, 2Y = +1.79, Fit = +1.25, TO = 2.80%, Margin = +40.73bp`** — **仅差 1 项 `LOW_SUB_UNIVERSE_SHARPE (0.75)`**！
  - **`kq87KjPK`**：`operating_efficiency_component_percentile` → **`Sharpe = +1.70, 2Y = +1.85, Fit = +1.03, TO = 1.74%, Margin = +52.92bp`** — **仅差 1 项 `LOW_SUB_UNIVERSE_SHARPE (0.64)`**！
  - **立即启动 Stage-3 Sub-Universe 专项解救（`stage23_refiner.py`）**：采用嵌套分组 `group_cartesian_product(country, industry/subindustry)` + 宇宙切换 `EUR/TOP1200` / `EUR/TOP800` + 小幅参数微调（`decay ∈ {0,2,4,6}`、`truncation ∈ {0.04,0.06,0.08}`、`signed_power 0.5/0.75`）+ `val_mom × op_eff` ATOM 双支，直取 `0 FAIL` 可打 `Useful` 候选！

- **2026-11-25 21:16（`TOP1200` 对比实证 & 切换专注 `EUR + USA` 双方向独占运行）**：
  - Stage-3 首波实测：`EUR / TOP1200 / model25` 将 `value_momentum_region_percentile` Sharpe 从 `3.16` 降至 `1.26`（`vRYq23qw`, `2Y=0.85`），证明**核心超额仍在 `TOP2500` 中大盘+次优盘结构中，不宜直接切小宇宙 `TOP1200`**！
  - **立即精准修正**：停掉 `TOP1200/TOP800`，回归 **`EUR / TOP2500`**，在 `TOP2500` 内直接采用 **单数据集 ATOM 总资产大盘门控/分桶**（`mdl25_bsv421_5v`: `if_else(rank(...)>0.3/0.45, ...)` 与 `bucket(rank(...), range="0.2,1,0.2")`）+ **`adv20` 流动性大盘门控** + 轻参数微调（`decay ∈ {0,2,4,6}`、`truncation ∈ {0.04,0.06,0.08}`），专攻把 `Sub-Universe Sharpe` 从 `1.29` 推过门槛实现 **`0 FAIL` `POOL_S`**！同时广州服务已热切换至 **`--region EUR,USA` 专注 2 方向独占模式**。

- **2026-11-25 22:20（2 小时定时审计 #1 · 0-FAIL 大爆发 + 真实远程 PC 体检救命避坑 & 精准压 PC 升级！）**：
  - **重大战果**：`EUR / TOP2500 / model25` 累计 `224` FULL，产出 **`82` 条 `Sharpe ≥ 1.58`**，其中 **`adv20` / `mdl25_bsv421_5v` 大盘门控一次斩获 `20+` 条 `0-FAIL` `POOL_S` 全绿因子**（全部通过 `LOW_SUB_UNIVERSE_SHARPE` 与 `IS_LADDER_SHARPE 2Y > 2.02`），最高 **`6XG8AOVP`**（`Sh=2.49, 2Y=2.40, Fit=2.38, Mgn=18.60bp`）、**`rK030WX9`**（`Sh=2.25, 2Y=2.29, Mgn=31.44bp`）、**`pwWXv5Kq`**（`Sh=1.95, 2Y=2.20, country*industry, RAM`）、**`WjYqLeGo`**（`Sh=1.63, 2Y=2.28, min(rank(val_mom), rank(op_eff)), RAM`）！
  - **关键 Stage-4 真实体检（本地 92-OS SC + 异步远程 `pc_poller.py`）**：
    - **本地 SC 全部极度安全（`0.23–0.41 << 0.68`）**，与我方现有 18/26 条 EUR OS 零撞车；池内正交剪枝保留 `6XG8AOVP` + `pwWXv5Kq`（两两 `0.6242`）+ `1YG9P5lK`。
    - **但真实远程 Prod Correlation（PC）暴露关键规律（幸亏严禁轻信 `cnhkmcp` 假通过！）**：
      - 普通 `INDUSTRY`/`MARKET` 的 `model25` 因子（`6XG8AOVP`、`rK030WX9`、`xAl6lnMp`、`A1LWQKrW`、`gJrArXVO`）`PC = 0.863–0.947`（StarMine 热门拥挤区）；
      - **但仅凭 `REVERSION_AND_MOMENTUM` + `country*industry`（`pwWXv5Kq`）就把 `PC` 砍降 `-0.153` 至 `0.7948`**；
      - **仅凭 `REVERSION_AND_MOMENTUM` + 双支 `min(rank(val_mom), rank(op_eff))`（`WjYqLeGo`）就把 `PC` 砍降 `-0.166` 至 `0.7815`（距 `< 0.70` 仅差 `0.08`！）**
  - **本轮精准方向修正**：
    1. **下线低天花板 `EUR / price_signal_dl`**（`148` FULL，`0` 条 `≥1.25`，最高 `1.22`、`max_fit=0.36`）；
    2. **上线 `S3-r2-EUR-M25PCA/B` 专项压 PC 组合包**（`stage23_refiner.py`）：将 `WjYqLeGo` 与 `pwWXv5Kq` 两大已验真降 PC 杠杆叠加 **`STATISTICAL` / `SLOW_AND_FAST` / `CROWDING` / `FAST`** 风险模型中性化 + **`signed_power(..., 2/0.5)`** + **`ts_av_diff(..., 126)`** + **`vector_neut(..., rank(ts_mean(returns, 22)))`** + **跨数据集融合超低拥挤 `EUR / model238`（SmartHoldings，`cov=96.27%`, `aCnt=0..2`！）**，目标把 `PC` 从 `0.7815` 压穿 `< 0.68` 直取可打 `Useful` 的全绿正交因子！
    3. **接入 `EUR_M238_SMARTHOLDINGS_NORM`**（8 个 `aCnt=0..3`、`cov=96.27%` 的 `_d1` 干净 MATRIX 字段，直补 `EUR / model 1.3×, 0 OS` 空白塔）。

- **2026-11-26 00:41（2 小时定时审计 #1 · 重大里程碑：首条 100% 全绿 `Useful` 因子 `RR5QjWYz` 诞生并完成平台打标写别名！）**：
  - **首破 `EUR / D1 / model (1.3×, 0 OS)` 空白金字塔！** 经过 `S3-r3b-EUR-FINA` 精准微调（`CROWDING, d=5, tr=0.08, adv20 > 0.4` + `val_mom × mdl25_8v` 应计项双支 + `country*industry`），一次性跑出 **`8` 条新 `0-FAIL` `POOL_S`**，其中：
    - **`RR5QjWYz`（已打 `Useful` + 别名 `SC 0.259 PC 0.668`）**：**`Sharpe = 1.74, 2Y = 2.28 (>2.02 PASS), Fit = 1.04, Sub-Uni = 0.94/0.90 PASS, TO = 6.3%, Margin = 14.10bp, 本地 SC = 0.259, 远程 PC = 0.668 < 0.70`**！
    - **`np6RxVz3`（已打 `SC_PASS` + 别名 `SC 0.241 PC 0.720`）**：`Sh=2.10, 2Y=2.73, Fit=1.56, Margin=15.10bp, 0 FAIL`（仅 PC 差 `0.02`）；
    - **`3qGrQQ8Q`（已打 `SC_PASS` + 别名 `SC 0.242 PC 0.720`）**：`Sh=2.14, 2Y=2.75, Fit=1.61, Margin=14.20bp, 0 FAIL`；
    - 同批另 5 条 `0-FAIL` 且 `SC = 0.229–0.259`（`WjYQ18WQ`, `kq8rEEAl`, `MPgRMMJ8`, `A1LZjjAw`, `omP588xJ`）已进入异步 PC 排队，下轮巡检继续按 **`Margin` 降序 + 正交 `< 0.68`** 收割！
  - **新集首波战果**：`EUR / TOP2500 / model238`（SmartHoldings）首波已出 **`kq87w6vO`（`Sh=1.50, SC=0.233, PC=0.6349`）**，已从易超时 `STATISTICAL` 切换至高速 `CROWDING/RAM`；新接入 `EUR / TOP2500 / model354`（`cov=100%, aCnt=1..3`）同步进入 `4,500/天` 连续流水线。

- **2026-11-26 02:50（2 小时定时审计 #2 · 串行 PC 体检再斩 5 条 `PC < 0.70` 全绿因子 + `model238` 正交大突破 + 僵尸仿真 `DELETE` 提速上线！）**：
  - **串行 Stage-4 PC/SC/正交审计战果（11/11 全部完成 `SC_PASS` 打标 + `SC 0.xxx PC 0.xxx` 别名，`0` 次 `/submit`）**：
    - 在 11 条新 `0-FAIL + 2Y ≥ 2.24` 候选中，共 **5 条全部打穿 `PC < 0.70`**：`kq8rEEAl`（`13.37bp, Sh=1.78, SC 0.259 PC 0.665`）、**`vRYM8X5d`**（`12.97bp, Sh=1.92, 2Y=2.73, Fit=1.35, SC 0.254 PC 0.662`）、`A1LZjjAw`（`12.89bp, SC 0.251 PC 0.659`）、`omP57YLE`（`12.38bp, Sh=1.95, 2Y=2.74, Fit=1.39, SC 0.252 PC 0.661`）、`ZYX3k2O0`（`12.03bp, Sh=1.82, SC 0.239 PC 0.659`）；另 6 条 `vector_neut` / `sp2` 候选录得 `PC = 0.713–0.767`。
    - **Margin 优先 + 正交 `< 0.68` 关键洞察**：所有含 `value_momentum_region_percentile` 的 11 条候选与现役冠军 **`RR5QjWYz`（`Margin=14.10bp, SC 0.259 PC 0.668`）** 两两相关均达 `0.7069–0.9997`（均 `≥ 0.68`），因此 **`RR5QjWYz` 稳居该簇唯一最高 Margin `Useful` 冠军**，其余 11 条全部落位 `SC_PASS` + 精确 `SC/PC` 别名（`vRYM8X5d` 作为高夏普 `1.92` 备胎登记在案）。
  - **重大正交突破 & 换轨升级**：
    1. **`EUR / model238`（SmartHoldings）直出 `xAl8adOn`（`country_relative_investment_rank_d1`, `Sh=1.58, 2Y=1.95, SC=0.284`）且与 `RR5QjWYz` 两两相关仅 `0.2957`（完全正交！）**，仅缺 `Fitness(0.77)` 与 `Sub-Uni(0.13)` → 已上线 **`S3-r4-EUR-M238-*`** 置顶第 1 顺位直冲第 2 条正交 `Useful`！
    2. **新增纯非 `val_mom` 高 Margin 正交包 `S3-r4-EUR-OPEFF-*`**（主攻 `operating_efficiency_component_percentile` × `exclusions`/`accruals`/`NOA`/`model238`，脱离 `val_mom` 相关性簇，历史 Margin `40–52bp`！）。
    3. **止损弱集 & 接入新蓝海**：淘汰 `EUR / model354`（`40 FULL, 0 命中, max=0.47`），换入实盘核验的 **`EUR / ai_equity_alpha`**（`cov=86.1%, aCnt=0..1`，分析师预测修正 AI 信号）。
    4. **根治吞吐卡顿**：实证抓出 BRAIN 后端卡死在 `progress=0.15/0.90` 长达 44 分钟以上的僵尸仿真占满并发槽并引发 `POST 429` → 已实测官方 `DELETE /simulations/{id}` 返回 `HTTP 200` 清理僵尸成功，并在 `sim_runner.py` 固化 **`stall_timeout_sec=240s` 停滞早退 + 自动 `DELETE` 释槽 + 子查询 429 重试**！

- **2026-11-26 04:42（2 小时定时审计 #3 · 0 次 `429` + `model238` 爆出 `88G9Kk9o` (`Sh=1.76, SC=0.188, PC=0.608, corr=0.205`) + EUR 并发降为 1 槽消杀 `Sim ERROR`！）**：
  - **新增 3 条 `0-FAIL + SC < 0.65` 全完成打标与别名**：`1YGb19Gm`（`13.64bp, Sh=1.74, SC 0.239 PC 0.667`）、`2rGzqY2x`（`12.91bp, Sh=1.77, SC 0.239 PC 0.664`）、`WjYQw5xG`（`11.24bp, Sh=1.61, SC 0.251 PC 0.742`），均因与 `RR5QjWYz`（`14.10bp`）相关性 `0.820–0.979 ≥ 0.68` 归入 `SC_PASS`；**`RR5QjWYz` 稳居唯一最高 Margin `Useful` 冠军**。
  - **头号正交核弹诞生：`EUR / model238` `88G9Kk9o`**：`group_zscore(ts_backfill(regional_change_in_preference_rank_d1, 21), industry)`（`RAM d=0`）直出 **`Sh = 1.76, 2Y = PASS, 本地 SC = 0.1876, 远程 PC = 0.6075, 与 RR5QjWYz 相关性仅 0.2054`**，仅缺 `Fitness(0.60)` 与 `Sub-Uni(0.43)`！
  - **坏批次复盘与精准纠偏**：`S3-r4-EUR-M238` 与 `S3-r4-EUR-OPEFF` 因直接硬切 `adv20 > 0.40/0.45` 导致信号掉至 `0.71/0.83` → 新上线严格单轴 **`S3-r5-EUR-88G-*`**（严禁硬切 `adv20 > 0.40`，在 `RAM` 下采用轻衰减 `d={2,4,6}` + `ts_decay_linear(3/5)` + `hump(0.01)` + 轻门控 `adv20 > 0.20/0.30` 及原池 `TOP1200/TOP800` 对照），直冲第 2 条正交 `Useful`！
  - **工程与数据集换血**：实证 `EUR` 2 并发叠加 `VECTOR` 集 `ai_equity_alpha` 导致 `58%` 后端 `Sim ERROR`/停滞（而 `USA` 零 `Sim ERROR` 且完成率 `88–100%`！）→ 立即淘汰 `EUR/ai_equity_alpha`，引入纯 `MATRIX` 机构大集 **`EUR/model77`**（S&P Capital IQ Alpha Factors, `dCov=1.00`）与 **`EUR/other455`**（`other 1.5×` 最高塔倍率, `cov=97.1%`），并上线 **`--region-caps EUR:1,USA:3`**（EUR 单槽稳健零抖动 + USA 三槽高速满载）+ 修复空体 `HTTP 200` 僵尸漏删边界。

- **2026-11-26 06:40（2 小时定时审计 #4 · `EUR / model77` 首波 48 条直接爆矿！全员天然正交 `RR5QjWYz` + 19–25bp 高 Margin！）**：
  - **重大新矿脉大爆发（`EUR / TOP2500 / model77` S&P Capital IQ Alpha Factors，仅跑 `48` FULL 即出 `2` 条 `POOL_S` + `3` 条 `Sh ≥ 1.65`）**：
    - **`1YGbzOlz`**（`mdl177_qvm_ev_qvaeur_alt`, `RAM d=0`）：**`Sh = 1.80, 2Y = 2.49, Fit = 1.25, TO = 6.2%, Mgn = 19.30bp, SC = 0.345, 与 RR5QjWYz 相关仅 0.583 (< 0.68 正交!), PC = 0.850`** — 仅差 1 项 `Sub-Uni(0.53)` + 压 PC！
    - **`N1KmRLLE`**（`mdl177_qvm_ev_qvaeur_alt m22`, `RAM d=0`）：**`Sh = 1.65, 2Y = 2.45, Fit = 1.01, TO = 3.7%, Mgn = 25.29bp, SC = 0.336, corr(RR5) = 0.540, PC = 0.813`** — 仅差 1 项 `Sub-Uni(0.45)` + 压 PC！
    - **`gJrO9RbK`**（`mdl177_emm_fc_rev3y2_alt` 3M FY2 EPS 修正, `RAM d=0`）：**`Sh = 1.66, Fit = 0.91, SC = 0.149, corr(RR5) = 0.135（几乎零相关!）, 远程 PC = 0.6976（原生态已破 < 0.70!）`**！
  - **`model238` 复盘**：`S3-r5-EUR-88G` 将 `88G9Kk9o` 推至 **`78GbxbA1`（`Sh=1.73, 2Y=2.21, Fit=0.99, SC=0.346, corr=0.250, PC=0.721`）**，但 `TOP1200` 骤降至 `0.43` 证实其纯单集难过 `Sub-Uni`，本轮将其作为正交减 PC 辅支融入 `S3-r6-EUR-M77`！
  - **立即置顶第 1 顺位**：上线 **`S3-r6-EUR-M77-*`**（复刻 `RR5QjWYz` 冠军公式：`country*industry + adv20(0.35/0.40/0.45) + qvm × emm/balshtrank/roe/model238 + signed_power + CROWDING/RAM`），同步追加 `EUR_M77_CAPIQ_V2_NORM`（8 个精选 `qvm/emm/dvm` 字段）并淘汰死集 `EUR / other455`（`24 FULL, max=0.36`）。

- **2026-11-26 08:40（2 小时定时审计 #5 · `EUR / model77` V2 再爆 `Sh=2.05` & `1.95` 正交双星！上线软门控 `S3-r7-EUR-M77V2`）**：
  - **V2 新星连爆**：
    - **`YPlK5WxA`**（`mdl177_qvm_dvm_qvaeur_alt`, `RAM d=0`）：**`Sh = 2.05, 2Y = 2.24, Fit = 1.54, Mgn = 21.81bp, SC = 0.316, corr(RR5QjWYz) = 0.557 (正交!), PC = 0.893`**，仅缺 `Sub-Uni(0.62)` + 压 PC；
    - **`88G93gMv`**（`mdl177_qvm_estrevrank_qmaeur_alt`, `RAM d=0`）：**`Sh = 1.95, 2Y = 1.63, Fit = 1.17, SC = 0.159, corr(RR5) = 0.271 (完全正交!), PC = 0.846`**，仅缺 `Sub-Uni(0.84)`（只差 `0.17`！）；
    - **`78GbZK6v`**（`mdl177_qvm_dvm_qvaeur_alt m22`）：**`Sh = 1.87, 2Y = 2.31, Fit = 1.24, TO = 3.7%, Mgn = 29.39bp`**！
  - **坏批次纠偏**：`S3-r6-EUR-M77` 对 `1.80` 的 `qvm_ev` 用 `adv20 > 0.40` 略重（降至 `1.47`）→ 新上线 **`S3-r7-EUR-M77V2-*`** 改以 `2.05 / 1.95` 更强基座配 **软门控 `adv20 > 0.25/0.30/0.35`** + `dvm × estrev × emm(PC=0.698) × model238` + `country*industry` + `signed_power(2)` 冲刺高 Margin 正交 `Useful`！
- **2026-11-26 09:15（`S3-r7-EUR-M77V2` 复盘 + 上线 `S3-r8-EUR-M77SUB` 精修 `Sub-Universe`）**：
  - `S3-r7-EUR-M77V2` 在 `adv20 > 0.30` 下完整保住了高 Margin 与强 Sharpe：`wpNxbL9x`（`Sh=1.74, 2Y=2.03, Fit=1.25, Mgn=22.88bp`）、`58G0gkRJ`（`Sh=1.70, Mgn=26.07bp`）、`88G9P92o`（`Sh=1.74, Mgn=17.47bp`），但仍仅差 **`LOW_SUB_UNIVERSE_SHARPE(0.53–0.55)`**；
  - 上线 **`S3-r8-EUR-M77SUB-*`**（`32 FULL`）：直接对 `2.05` `dvm` / `1.95` `estrev` / `1.66` `emm(PC=0.698)` 对比测试 **`TOP2500` + `adv20 > 0.45/0.50`** 与 **原生 `TOP1200`**（缩小中小盘稀释效应），直攻 `EUR` 第二条 `20bp+` 正交 `Useful`！
  - **重要反证（`09:34` 实测）**：`S3-r8-EUR-M77SUB-u1200_crd_d4_t08`（原生 `TOP1200`）全部掉至 `Sh <= 0.76`（最高 `GrQAWPMJ Sh=0.76`），证实 `EUR / model77` 超额收益高度集中于 `TOP2500` 中小盘端、不适合直跑 `TOP1200`；后续 `EUR` 应回到 `TOP2500` 搭配更强多因子组合或低拥挤新机构大集。
- **2026-11-26 10:55（2 小时定时审计 #6 · 修复 `S3-r10-EUR` `clamp`/`group_median` 算子报错并重发 `S3-r10b-EUR-PC-M25 / M77` 48 FULL！）**：
  - 根因定位：`S3-r10-EUR-PC-M25-*`（24 FULL）与 `S3-r10-EUR-PC-M77-*`（24 FULL）此前因含本账号不可用的 `clamp` 与 `group_median` 全部 `RESULTS_UNOBSERVED`；
  - 已在 `S3-r10b` 中分别替换为真实可用 Gold-81 算子 `tail(..., lower=0.2, upper=0.8, newval=0.5)` 与 `winsorize(divide(group_neutralize(...), group_std_dev(...)), std=3)`，并在广州热重启开跑，主攻 **`EUR/model25`（非 `val_mom` `OpEff × emm` 正交簇 + L6 `tail`）** 与 **`EUR/model77` 连续流动性倾斜（无硬切悬崖）**，冲刺 `EUR` 第 2 条正交高 Margin `Useful`！
- **2026-11-26 12:55（2 小时定时审计 #7 · EST `2026-11-26` 美东新一天 `EUR` 全新纯 `MATRIX` 机构四连发上新！）**：
  - `S3-r10b/r11` 复盘：`EUR / model77` 连续流动性倾斜打出 `wpNx22Gd`（`22.47bp, Sh=1.62, Fit=1.01`）与 `24.87bp`，但 `Sub-Uni` 仍停在 `0.52`；为跳出 `model25`（`RR5QjWYz` 已入 OS）与 `model77` 中小盘约束，美东新一天（`13:00 CST`）直接为 `EUR:1` 槽位前置 **4 个全新实盘核验纯 `MATRIX` 机构大集（零 `VECTOR` 停滞）**：
    1. **`EUR / model36`**（StarMine SmartRatios 信用风险，`cov=0.764–0.941, aCnt=0..4`）；
    2. **`EUR / model28`**（StarMine 结构性信用风险，`cov=0.911–0.930, aCnt=0..1`）；
    3. **`EUR / predictive_starmine`**（StarMine 预测性分析师修正，**7/7 `Alphas=0` 免额**, `cov=0.756–0.949`）；
    4. **`EUR / model27`**（StarMine 综合信用风险 CCR，`cov=0.779–0.967, aCnt=0..6`）。
- **2026-11-26 14:53（2 小时定时审计 #8 · 果断止损 3 个欧股弱集，全速换装 `model110` 机构多因子 + `model39` + `analyst39` + `shortinterest6`！）**：
  - **快速止损（已记入 `INEFF-05`）**：`EUR / model28`（`0/32, max=0.66`）、`EUR / predictive_starmine`（`0/24, max=0.26`）、`EUR / model27`（`0/24, max=0.73`）全部清出主队列；保留 `EUR / model36`（`4/32, max=0.89, 12.09bp`）观察。
  - **欧股纯 `MATRIX` 机构四王牌置顶**：换入 **`EUR / model110`**（`quality / value / growth / analyst_sentiment / alternative / tree / price_momentum_reversal / score` 8 大机构复合因子，纯 `MATRIX, cov=0.853`）、**`EUR / model39`**（StarMine Valuation-Momentum 纯 `MATRIX`）、**`EUR / analyst39`**（分析师盈利与财务比率 `cov=0.77–0.92`）、**`EUR / shortinterest6`**（SmartHoldings `cov=1.000, aCnt=5..25`），零 `VECTOR` 停滞直冲 `EUR` 正交高 Margin `Useful #2`！
- **2026-11-26 21:05（2 小时定时审计 #10 · 修复多区饿死调度 Bug 恢复 `EUR:2` 满载 + 上线 `S3-r17` 攻打正交低 PC 矿脉 `model238 (PC=0.608)` 与 `shortinterest6`！）**：
  - **`S3-r16-EUR-M110-LOWPC` 复盘（24/24 FULL 零超时）**：`mdl110_value × mdl110_tree` 最高 `P0P93QrM`（`Sh=1.47, 2Y=1.05, Fit=0.70`）与 `zqApRpJX`（`Sh=1.44, 2Y=0.97`）——注意因仅含 2 字段触发平台 **PPA-First** 检查显示 `FAIL=[]`，实为未达 RA `1.58` 且 `2Y` 偏弱，已严守规则不误标。
  - **高 ROI 正交升级 (`S3-r17`, 40 FULL) + `EUR:2` 恢复满载**：修复 `daemon_ra_runner.py` 去重前缀饿死 Bug（`collect_balanced_runnable_window()`），将 `EUR` 升回 **`EUR:2`** 并发并置顶两路低 PC 高 2Y 正交冲刺：
    1. **`S3-r17-EUR-M238-ORTHO`（24 FULL）**：直救仅差 `Fit=0.99` 与 `Sub-Uni` 的超低相关王牌 `78GbxbA1`（`Sh=1.73, 2Y=2.21, corr=0.205 vs RR5QjWYz, PC=0.608 < 0.70!`），叠 `EFF-03` (`adv20 > 0.35/0.40/0.45` + `country*industry` + 后置 `d10/15/22` + `tail25`) 冲刺 `EUR` 第 2 条完全正交 `Useful`；
    2. **`S3-r17-EUR-SI6-PROMO`（16 FULL）**：将 `shortinterest6` 首波 `1YGQzpGR`（`Sh=1.47, 2Y=1.91`）与 `P0PdGrlJ`（`1.37, 2Y=1.84`）配 `adv20` 门控 + `country*industry` + 跨集 `model238` 推向 Stage-3 `1.60+`。
- **2026-11-26 23:00（2 小时定时审计 #11 · 97-OS 实时防撞清理 + 爆发 7 条超低 `SC (0.12–0.33)` 正交新矿 + 上线 `S3-r18` 冲刺 `97→100 OS`！）**：
  - **2 小时满载吞吐**：`EUR` 完成 `392` 条（`320 QUICK + 72 FULL`，**`0` 未观测、`100%` 完成率**）；新产出 5 条 `EUR/model25` `0-FAIL FULL`（`ZYX3klw3 13.11bp`、`78GbgXg1 12.50bp`、`gJrO7Pqv 12.14bp`、`xAl8XzXl 12.03bp`、`qM5rezkO 11.84bp`）经 **97-OS 实时体检全部与已入 OS 的 `RR5QjWYz` 撞车（`SC = 0.768–0.999`）**，已秒打 `SC_IS_HIGHT` 并将饱和的 `EUR_M25_PCT_NORM` 正式移出主队列！
  - **超低 `97-OS SC (0.12–0.33)` 互补双雄爆发 → 立即上线 `S3-r18`（48 FULL）**：
    1. **`S3-r18-EUR-M77M110-ORTHO`（32 FULL）**：将高 `2Y` / 高 `Margin` 的 `model77`（`zqApnwdR dvm_ttmgfp_alt 20.29bp, Sh=2.05, 2Y=2.21, Sub=0.90/1.07, SC=0.336`；`GrQJ50gP 23.63bp, 2Y=2.52, SC=0.288`）与大盘强 `Sub-Uni`、超低自相关的 `model110`（`P0P95bbx analyst_sentiment Sh=2.30, Sub=1.16/1.20, SC=0.123!`；`RR5W58Qg score Sh=2.02, Sub PASS, SC=0.329`）及 `78G9RNAZ`（`emm_fc_epsrm_alt Sh=1.90, Sub=0.90/0.99, SC=0.149!`）做正负对齐双支融合（严禁 `adv20 > 0.40` 重切！）；
    2. **`S3-r18-EUR-SI6-TOFIX`（16 FULL）**：对 `shortinterest6` 新爆出的 `1YGE0pEz`（`Sh=1.80, 2Y=1.61, TO=28.9%, SC=0.216`）与 `VkMJ5KqY`（`Sh=1.76, TO=28.7%`）执行通用高换手降换手梯队（`ts_decay_linear`/`ts_mean`/`ts_target_tvr_decay`/`hump`，零 `adv20` 硬切）。
- **2026-11-27 00:56（2 小时定时审计 #12 · 🚀 重大破壁：`S3-r18` 48/48 零超时实测 `EUR/model77 × model110` 砸出 `PC = 0.5419` + `97-OS SC = 0.2660`（零碰撞！）+ 热部署 `S3-r19-EUR-PC54-FIN` 临门封口！）**：
  - **2 小时高吞吐与自动排雷**：全服官方日回测跃升至 **`4,464`**（近 2 小时净增 **`+1,168` = `584/hr`**，`0` 次 `HTTP 429`！），其中 `EUR` 完成 `520` 条（`472 QUICK + 48 FULL`，`0` 未观测）；弱集 `EUR/analyst39`（`2/128, max=0.81`）已自动早停降权。
  - **串行 Stage-4 SC/PC 核验重大发现（记入 `EFF-10`）**：`S3-r18` 48/48 `FULL` 虽暂未出 RA `0-FAIL`（注意 `1YG5kgpz`/`ZYXLPo2d` 仅 2 字段触发 **PPA-First** 显示 `FAIL=[]` 但 `2Y=1.23/1.17 < 1.58`，已严防误标），但 4 条核心互补融合候选的真实相关性指标惊艳破壁：
    1. **`3qGWQAeX`**（`dvm_ttmgfp_alt × mdl110_analyst_sentiment`, `RAM d=0`）：**`Sh=2.32, Fit=1.39, Mgn=7.78bp, Sub=1.19/1.21（仅差 0.02!）, 2Y=1.51/1.58（仅差 0.07!）, 97-OS SC=0.2660, 远程 PC=0.5419（>=0.70 碰撞=0!）`**；
    2. **`vRYVwmJv`**（同式 `RAM d=4`）：**`Sh=2.19, Fit=1.28, Mgn=10.06bp, Sub=1.12/1.14（差 0.02）, 2Y=1.45, SC=0.2673, 远程 PC=0.5446（0 碰撞!）`**；
    3. **`MPgAMxbM`**（`dvm_ttmgfp_alt × emm_fc_epsrm_alt`, `RAM d=4`）：**`Sh=1.95, Fit=1.10, Mgn=11.36bp, 2Y=2.05 PASS!, Sub=0.81/1.01, SC=0.2593, 远程 PC=0.5643（0 碰撞!）`**；
    4. **`YPldLA5q`**（轻门控 `adv20 > 0.25`）：**`Sh=1.97, Fit=1.11` 且已直接打穿 `Sub-Universe PASS`**！
  - **立即热部署封口包 `S3-r19-EUR-PC54-FIN`（32 FULL）**：利用高达 `0.15` 的自由 PC 裕度，将 `dvm_ttmgfp_alt`（高 2Y/高 Margin）× `emm_fc_epsrm_alt`（`2Y=2.05 PASS`）× `mdl110_analyst_sentiment / score`（强 Sub-Uni）做 3 支互补融合并配超轻 `adv20 > {0.15, 0.20, 0.25, 0.35}` 与后置 `d10`，横扫 `RAM d={0,2,5}` 与 `SUBINDUSTRY d=4`，直取 **98 OS `Useful`**！
- **2026-11-27 02:57（2 小时定时审计 #13 · 🏆 重大里程碑：干净 4 层跨集互补 `Useful` 冠军 `1YG578aX`（`Sh=2.39, 2Y=2.25, Fit=1.46, SC=0.260, PC=0.590`）官方 `/check` 0-FAIL 全绿通关并完成打标！）**：
  - **🏆 新增 `EUR / TOP2500` 干净 4 层 `Useful` 冠军：`1YG578aX`**（`S3-r19-EUR-PC54-FIN-ram_d0_t06`, `model77 × model110`, `REVERSION_AND_MOMENTUM d=0 tr=0.06`）：
    - 表达式：`group_zscore(min(rank(reverse(ts_backfill(mdl177_dvm_ttmgfp_alt, 21))), min(rank(reverse(ts_backfill(mdl177_emm_fc_epsrm_alt, 21))), rank(ts_backfill(mdl110_score, 21)))), group_cartesian_product(country, industry))`
    - 官方 `/check` 100% 全绿（`0 FAIL`）：**`Sharpe = 2.39 PASS`**, **`2Y(3Y Ladder) = 2.25 / 2.02 PASS`**, **`Fitness = 1.46 PASS`**, **`Sub-Uni = 1.24 / 1.24 PASS`**, `TO = 12.88%`, `Margin = 7.44bp`（`investabilityConstrained: Sh=1.59, Mgn=11.43bp`）, **`官方 97-OS SC = 0.2598 PASS`**, **`官方 PC = 0.5897 PASS（>=0.70 碰撞=0!）`**, **`DATA_DIVERSITY PASS`**, **`MATCHES_PYRAMID = EUR/D1/MODEL (1.3×)`**, 命中 **`AQP202611`**！已执行 `Useful` 标签 + 别名 **`SC 0.260 PC 0.590`**（`HTTP 200 OK`，严守零 `/submit`，静待人工提交冲击 **`98 / 100 OS`**！）。
  - **关键控制变量归因（`EFF-11`）**：同式在 `SUBINDUSTRY d=4` 下的 `O06vZ7md` 虽冲到 `16.12bp`（`Sub=1.14/1.16` 差 0.02），但远程 PC 飙至 **`0.7793`（142 个 `>=0.70` 碰撞！）**；而切到 **`RAM`（`1YG578aX`）直接砍掉 `-0.1896` PC（`0` 碰撞）**！因此 `S3-r20-EUR-1YG-HIGHMGN`（16 FULL NORMAL）严守 **`RAM d={3,5}`**（此前 `wpNVlEP1` 已在 `RAM d=5` 拿到 **`11.09bp, Sh=2.20, 2Y=2.20`**, Sub 仅差 `0.04`）+ 超轻 `adv20 > 0.08/0.10/0.12` 与后置 `d5/d10` 冲刺 `11–13bp` 高 Margin 升级版！
  - **Phase-2 `Alphas=0` 零额度续接**：`EUR/analyst_revision_horizons`（`0/88, max=0.64`）已自动早停，立即补入两大实盘核验 `cov=1.000, dateCov=1.000` 纯 `MATRIX` `Alphas=0` 免费矿脉：**`EUR_M264_DL_FREE`（`model264`, `model 1.3×`）** 与 **`EUR_OTH460_DL_FREE`（`other460`, `model 1.3×`）**！
- **2026-11-27 04:54（2 小时定时审计 #14 · 快速止损 `model264/other460`，秒切实盘核验 `60d` `EUR_GLBSEASON_60D_FREE` 免额矿脉！）**：
  - `EUR/model264`（`0/64, max=0.68`）与 `EUR/other460`（`1/80, max=0.80`）经守护进程自动早停止损；
  - 借鉴同源 `global_seasonal_model` 在 `ASI` 首波狂出 `12` 条 `Sh ≥ 1.58`（`16–38bp`）的爆发，已为 `EUR:2` 实时核验并接入 8 个 `60d` 长周期 `Alphas=0` 纯 `MATRIX` 字段 **`EUR_GLBSEASON_60D_FREE`（`cov=0.997`, 零额度消耗！）**；同时 **`1YG578aX`（`Useful`, `SC 0.260 PC 0.590`）** 静待人工冲 `98 OS`，其高 Margin 升级包 `S3-r20-EUR-1YG-HIGHMGN` 将于次轮常规额度首波发射。
- **2026-11-27 06:53（2 小时定时审计 #15 · `EUR/global_seasonal_model` 408 `QUICK` 偏弱收尾，等待 `13:00 CST` 常规额度首波发射 `S3-r20-EUR-1YG-HIGHMGN`！）**：
  - `EUR_GLBSEASON_60D_FREE` 完成 `408 QUICK`（`19` S1, `0` S2, `maxSh=1.15, TO=66%`），即将跑完收尾（记入 `INEFF-11`）；Phase-2 剩余 6 小时聚焦全额免费的 `ASI/USA` `multifactor_return_pred` 核弹矿脉，待美东新一天（`13:00 CST`）开盘即发射 **`S3-r20-EUR-1YG-HIGHMGN`** 冲刺 `11–13bp` 高 Margin 升级版！
- **2026-11-27 12:46（2 小时定时审计 #18 · 🏆 `S3-r20-EUR-1YG-HIGHMGN` 16/16 `FULL` 大捷：诞生 `10.25bp` 更高 Margin 全绿 `Useful` 新冠军 `6XGgvmpY`（`SC 0.255 PC 0.590`）与 `9.06bp` `SC_PASS` 姊妹 `0mGn32A6`！）**：
  - **严格单轴提 Margin 大捷（记入 `EFF-16`）**：在 `1YG578aX`（`7.44bp, RAM d=0`）上锁定 `REVERSION_AND_MOMENTUM`（维持 `PC ~ 0.589`，`0` 碰撞！），单轴叠加超轻流动性门控 `if_else(rank(adv20) > 0.12, expr, 0)` 并轮询 `decay ∈ {3, 5}`：
    1. **`6XGgvmpY`**（`RAM d=5, tr=0.08`, `adv20 > 0.12`）：**`Margin = 10.25bp（较 1YG578aX +2.81bp，正式突破 EUR 10bp 目标线!）`**, **`Sh = 2.04`**, **`2Y(3Y Ladder) = 2.19 / 2.02 PASS`**, **`Fit = 1.19`**, **`TO = 8.32%`**, **`Sub-Uni = 1.06 / 1.06 PASS`**, **`官方 97-OS SC = 0.2551 PASS`**, **`官方 PC = 0.5898 PASS（>=0.70 碰撞=0!）`**, `EUR/D1/MODEL (1.3×)` + `AQP202611` **官方 `/check` 100% 全绿 `0-FAIL`**！已按 **Margin 优先原则** 打标 **`Useful`** + 别名 **`SC 0.255 PC 0.590`**（`HTTP 200 OK`，严守零 `/submit`）！
    2. **`0mGn32A6`**（`RAM d=3, tr=0.08`, `adv20 > 0.12`）：**`Margin = 9.06bp, Sh = 2.12, 2Y = 2.18, Fit = 1.26, TO = 9.76%, SC = 0.2552, PC = 0.5872（0 碰撞）`**，同样 `0-FAIL` 全绿，验证 `d = 0 -> 3 -> 5` 平滑无悬崖！已打标 **`SC_PASS`** + 别名 **`SC 0.255 PC 0.587`**（`1YG578aX` 同步补充 `SC_PASS` 标记，人工提交 **`98 / 100 OS`** 时请优先提交 `10.25bp` 的 **`6XGgvmpY`**，若偏好 4 层极简高夏普则选 `1YG578aX`，二者同簇 `corr=0.9775` 仅提交其一）。
- **2026-11-27 14:02（2 小时定时审计 #19 · 清理 `1YG578aX` 为纯 `SC_PASS` 突出 `10.25bp` `6XGgvmpY` 唯一 `Useful` + 晋级 `EUR/model238` 新黑马上线 `S3-r26b-EUR-M238-ORTHO`！）**：
  - 已清理 `1YG578aX` 平台标签为纯 `['SC_PASS']`（保留别名 `SC 0.260 PC 0.590`），确保 `Useful` 清单仅保留本簇最高 Margin 冠军 **`6XGgvmpY`（`10.25bp, SC 0.255 PC 0.590`）**；
  - EST `2026-11-27` 首小时 `EUR/model238 (COUNTRY)` 连续爆出正交高 Margin 种子：**`d59elG5K`**（`global_screening_factor_alignment_rank_d1`, `Sh=1.68, 2Y=1.61, Fit=1.27, 13.51bp`）、**`A1LqgYaE`**（`regional_institutional_preference_rank_d1`, `Sh=1.72, 2Y=1.61, Fit=1.12, 8.52bp`）、**`kq8eLwA8`**（`m22`, **`34.29bp`**, `Sh=1.48, TO=3.13%`）；已热部署 **`S3-r26b-EUR-M238-ORTHO`（16 FULL `NORMAL`, `COUNTRY/RAM d=4` + `EFF-16` 超轻 `adv20 > {0.08,0.12,0.16}` + `align × pref` 双支）** 冲刺与 `RR5QjWYz`/`6XGgvmpY` 完全正交的 `EUR Useful #3`！
- **2026-11-27 14:47（服务重启巡检补记 · `S3-r26b` `EUR/model238` 16/16 `FULL` 止损记入 `INEFF-14` + 热部署 `S3-r27b-EUR-1YG-13BP` 冲刺 `12.5–14.0bp` 更高 Margin `Useful`！）**：
  - `S3-r26b` 16/16 `FULL` 完成，证实 `EUR/model238`（`QPWmawe5 21.10bp, Sh=1.50`）即便在 `adv20 > 0.08..0.16` 下 `Sub-Uni` 仍仅 `-0.05 ~ 0.41 / 0.78`，果断止损不再排入 Stage-3；
  - 转向 `S3-r20` 中仅差 `0.02–0.07` `Sub-Uni` 的高 Margin 准过关三杰 **`2rGPb8N6`（`10.56bp, Sub=1.07/1.09`）**、**`N1Kkvxb7`（`12.07bp, Sub=0.99/1.05`）**、**`RR50nj7j`（`13.26bp, Sub=0.94/1.01`）**，立即上线 **`S3-r27b-EUR-1YG-13BP`（16 FULL `NORMAL`, `RAM d={4,6}` + `post-min d5/d8/d10` + `adv20 > {0.14, 0.16, 0.18, 0.20}`）**，把现役 `Useful` 冠军 **`6XGgvmpY`（`10.25bp, PC=0.590`）** 进一步推高至 **`12.5–14.0bp`**！

### 2026-11-27 · S3-r27b 验真与方向切换

- **[V][C] [有效] Margin 局部提升。** 广州 SQLite 确认 16/16 `D1 FULL NORMAL` 完成，5 条回测硬检零 FAIL。`adv20 > 0.14` 无额外平滑的同式配对，`decay 4 → 6` 令 `E5moVZbK → akRXVPwx` 的 Margin `9.60 → 10.65bp`，换手 `8.98% → 7.89%`，Sharpe `2.06 → 2.00`，Fitness `1.21 → 1.16`。`post-min d5` 配对的 `VkMKdleY` 达 `11.29bp`，Sub-Uni `0.96/0.96` 擦线过关。
- **[V][C] [无效] 同族交付。** `post-min d8/d10` 共 6 条，全部失败于 Fitness 和 Ladder。BRAIN 确认 `6XGgvmpY` 在北京时间 `15:22:37` 进入 OS。五条零 FAIL 候选的官方 SC 对手均为 `6XGgvmpY`，SC 和 PC 同为 `0.9901–0.9972`。本地用平台 PnL 的 2,578 个共同日差分交叉复算为 `0.9890–0.9963`。本批新增 `Useful` 和 `SC_PASS` 均为 0，结束该组参数扫描。详见 `EFF-18`、`INEFF-16`。
- **[V] 点塔方向。** 平台 Pyramid 快照显示 `EUR/D1/news` 在 OS 为 0，`pv` 为 10，`fundamental` 为 12。`news84` 的 `median_primary_sentiment_score_transfer` 是 `MATRIX`，覆盖率 `0.7986`、历史覆盖 `1.00`、字段 Alpha 数 `7`。**[U]** 下轮优先核对该字段的真实非零覆盖和更新频率，再用 Stage 1–2 `D1 QUICK` 测试正向新闻情绪假说。只有筛过的种子才进入 FULL。本轮未发起探针或回测。
- **2026-11-27 20:15（2 小时定时审计 #22 · `EUR/news84` 64/64 `QUICK` 实证 `0/64` 止损记入 `INEFF-19` → 秒切 `0-OS` 空白金字塔 `EUR/D1/sentiment (1.4x)` 满覆盖纯 `MATRIX` 集 `sentiment21`！）**：
  - **[V][C] [无效] `EUR_NEWS84_PYRAMID_NORM`（64/64 `QUICK` 完成，记入 `INEFF-19`）**：`median_primary_sentiment_score_transfer` 在 `SUBINDUSTRY`/`RAM`/`COUNTRY` 三种中性化与三大模板族下 64 条全部完成，**`0/64` 达到 `Sharpe >= 0.80`**（最高 `ZYXwKEZQ Sh=0.36, Fit=0.04, TO=63.9%, Mgn=0.23bp`），证实该单字段在 `EUR/TOP2500 D1` 信号极弱且高换手，已立即从守护进程队列下线止损；
  - **[U] 换装 `0-OS` 空白塔 `EUR / D1 / sentiment (1.4x)` 主力纯 `MATRIX` 集 `EUR_SNT21_PYRAMID_NORM`（`sentiment21`）**：经 BRAIN API 实盘核验，`EUR/TOP2500/sentiment21` 拥有 `50` 个 `coverage=1.000, dateCoverage=1.000, aCnt=5..10` 的纯 `MATRIX` 情绪置信度与均值/标准差字段（精选 `snt21_2pos_conf_low_85`, `snt21_2pos_max_87`, `snt21_2pos_median_99`, `snt21_2pos_conf_up_88`, `snt21_3neg_conf_low_48`, `snt21_3dts_gen_55`, `snt21_2neut_mean_102`, `snt21_3dts_tuen_51`），已置顶热部署开跑！
### 2026-11-27 18:19 · news84 首检

- **[V]** BRAIN 复核 `median_primary_sentiment_score_transfer` 为 EUR/TOP2500/D1 的 `news84` MATRIX 字段，覆盖率 0.7986、历史覆盖 1.00、已有 Alpha 数 7，新闻金字塔倍率 1.4。检验假说为较正面的新闻情绪对横截面后续收益有正向预测力。
- **[V]** 广州守护进程 18:19:12 开始提交。当前定义 9 批、72 条 D1 QUICK NORMAL。8 批已入台账，其中 16 条已提交、48 条排队，另 8 条尚未入台账。首检完成 0，达标 0，待判 72。实查已排任务为 decay 0、truncation 0.04、maxTrade OFF，包含 SUBINDUSTRY、REVERSION_AND_MOMENTUM、COUNTRY 三种中性化。计划在 21:19 前按现有巡检回看正向 Sharpe ≥0.80 命中与 ≥1.25 的晋级种子。
- **[U]** 台账已看到模板快筛，真实非零覆盖和 5/22/66 日更新频率尚待探查。已用现有生成器核对探针定义，晋级 FULL 前核实覆盖与更新频率。

### 2026-11-27 21:18 · 情绪快筛收口与 model110 晋级预核

- **[V][C] news84 在 64 条有结果后停止，0 条达标，已有 INEFF-19。** 初始规划中另有 8 条未入台账。sentiment21 的 72 个唯一指纹在 20:15–20:25 全部完成，均为 D1 QUICK NORMAL、SUBINDUSTRY。0/72 达正向 Sharpe 0.80，最高 `6XGPWp55` 为 0.69、换手 17.70%。见 INEFF-21。
- **[V][C] model110 预核保留 `ZYXwM1Xn`。** `mdl110_score` 的平台覆盖率 0.8525、历史覆盖 0.9507。该候选 QUICK Sharpe 2.11、Fitness 1.82、Margin 26.66bp、换手 7.02%。对 `E5m0L2N0`，1,020 个共同日的 PnL 差分相关为 0.9758。100 个 OS 的平台名单与本地缓存逐个一致，20 个 EUR 对手 PnL 齐全，两候选本地 SC 分别为 0.4380 和 0.4293。见 EFF-21。
- **[U] FULL 晋级条件。** 常规队列执行顺序恢复后重查指纹，只保留 `ZYXwM1Xn` 的原表达式和设置做 D1 FULL，换手低于 8%，跳过降换手。FULL 硬检零 FAIL 才进入 Stage 4。本轮已核对广州台账，未见同表达式与设置的在途或已完成 FULL。
- **2026-11-27 22:12（2 小时定时审计 #23 · 下线 `EUR_SNT21_PYRAMID_NORM` (`0/72`) + 热部署 `S3-r31-EUR-M110-ZYX-FULL` 落地 `ZYXwM1Xn` (`26.66bp, SC=0.4380`) 原式同参转 `FULL` + 补入 `EUR/analyst11` (ESG `1.3x`) 等 4 大全新 `NORMAL` 矩阵矿脉恢复常规队列！）**：
  - 已从守护进程移除 `EUR_SNT21_PYRAMID_NORM`（`72/72 QUICK` `0/72 >= 0.80`，`INEFF-21`），并补入实盘核验 `cov=0.80–0.86, dCov=0.95–1.00` 的 4 个全新 `NORMAL` 纯 `MATRIX` 机构活动：**`EUR_ANL11_PYRAMID_NORM`（`EUR/TOP2500/analyst11` ESG `aCnt=2..7`，攻打仅 `1 OS` 的 `EUR/D1/analyst 1.3x` 塔）**、**`USA_M110_PYRAMID_NORM`（`USA/TOP3000/model110`）**、**`USA_SI6_SMARTHOLD_NORM`（`USA/TOP3000/shortinterest6`）**、**`USA_ANL11_PYRAMID_NORM`（`USA/TOP3000/analyst11`）**，彻底恢复 `NORMAL_ONLY` 队列（直冲 `4,500` 常规额度不提前回退 `Alpha0`！）；
  - 同时上线 **`S3-r31-EUR-M110-ZYX-FULL-sub_d0_t04`（8 FULL `NORMAL`, `SUBINDUSTRY d=0, tr=0.04`）**，对 `EFF-21` 选定的 **`ZYXwM1Xn`（`group_neutralize(ts_decay_linear(ts_backfill(mdl110_score, 21), 10), subindustry)`, `QUICK Sh=2.11, Fit=1.82, TO=7.02%, Margin=26.66bp, 100-OS SC=0.4380`）** 及 **`E5m0L2N0`（`Sh=2.44, 11.26bp, 100-OS SC=0.4293`）**、**`akR2wXZv`（`mdl110_value`, `23.69bp, TO=3.94%`）** 执行原式同参 `FULL` 复核！

### 2026-11-28 00:13 · r31 FULL 复核

- **[V][C] `S3-r31-EUR-M110-ZYX-FULL-sub_d0_t04` 8/8 D1 FULL NORMAL 完成，0 条通过硬检。** 七条 `LOW_2Y_SHARPE` 为 WARNING，值在 0.84–1.51。第八条 `3qG3aNZN` 只有 Ladder 值，缺 `LOW_2Y_SHARPE`。仅数 FAIL 会把本批误计为全过。
- **[V][C] 原式 FULL 的实际设置有偏差。** `ZYXwM1Xn`→`omPA3dpn`、`E5m0L2N0`→`6XG3ak8J`、`akR2wXZv`→`kq8b1Ard` 的 Sharpe、Fitness、Margin、换手均各自一致，`nanHandling` 同时从 ON 改为 OFF。两条 BRAIN 已查候选 `omPA3dpn` 与 `6XG3ak8J` 分别为 SC 0.4380/0.4294、PC 0.9971/0.9888，两者结束交付推进。固定 FULL 设置把表达式里的 subindustry 改为 country 与 industry 交叉分组后，Sharpe 2.11→2.18，2Y 1.23→1.04，Margin 26.66→23.30bp。见 INEFF-22。
- **[V] `EUR_ANL11_PYRAMID_NORM` 56 条 QUICK 已完成并自动早停。** 正向 Sharpe≥0.80 为 0/56，最高 0.45。
- **2026-11-28 00:22（2 小时定时审计 #24 · `S3-r31-EUR-M110-ZYX-FULL` 8/8 `FULL` 归因收口（`omPA3dpn` `PC ge070=568`、`6XG3ak8J` `PC ge070=452`，记入 `INEFF-22`）+ 下线早停 `EUR_ANL11` + 换装 `EUR/analyst10` (`analyst 1.3x`) 与 `EUR/institutions6` (`0-OS` 塔) 两大高覆盖纯 `MATRIX` 常规新集！）**：
  - `S3-r31-EUR-M110-ZYX-FULL-sub_d0_t04` 8/8 `FULL` 全部完成，虽全过 `Sharpe`、`Fitness`、`Turnover` 与 `Sub-Universe`（`omPA3dpn` `26.66bp, Sh=2.11, Fit=1.82, TO=7.02%, Sub=1.26/1.10 PASS, 100-OS SC=0.4380`；`6XG3ak8J` `11.26bp, Sh=2.44, Fit=1.83, Sub=1.45/1.27 PASS, 100-OS SC=0.4293`），但均未过 `LOW_2Y_SHARPE >= 1.58`（`0.84–1.51`），且远程 PC 直方图实测 **`omPA3dpn` `>=0.70` 碰撞达 `568` 条、`6XG3ak8J` 达 `452` 条（`PC_ABANDON_CROWDED_OR_FAR`）**，立即止损收口单集 `SUBINDUSTRY` 路线（记入 `INEFF-22`）；
  - 下线已自动早停的 `EUR_ANL11_PYRAMID_NORM`（`56/56 QUICK`, `0/56 >= 0.80`, `INEFF-24`），并补入实盘核验高覆盖纯 `MATRIX` 常规新集 **`EUR_ANL10_SMARTEST_NORM`（`EUR/TOP2500/analyst10` SmartEstimates，`analyst 1.3x` 塔仅 `1 OS`，`cov=0.836–1.000, dCov=1.00`）** 与 **`EUR_INST6_OWNERSHIP_NORM`（`EUR/TOP2500/institutions6` 机构持股变动，`0-OS` 塔，`cov=0.931–0.998, dCov=1.00`）**！
- **2026-11-28 02:21（2 小时定时审计 #25 · 100-OS SC + 远程 PC 直方图锁定严格 `PC < 0.60`（`>=0.60` 碰撞=0!）正交母版 `A1Ld9wqd` (`100-OS SC=0.5904`) 与高 Margin `np6JW77q/kq87KjPK` (`40.73–52.92bp, 2Y=1.79–1.85 PASS, 100-OS SC=0.4534`) → 秒发 `S3-r33-EUR-OPEFF-SI6-ORTHO` `FULL` + 换装 `EUR/ai_factor_transfer` & `EUR/analyst_consensus`！）**：
  - `EUR_ANL10_SMARTEST_NORM`（`64/64 QUICK`, `1/64 >= 0.80, max=0.83`）与 `EUR_INST6_OWNERSHIP_NORM`（`80/80 QUICK`, `1/80 >= 0.80, max=0.80`）已自动早停下线（记入 `INEFF-26`）；
  - **重大正交发现（记入 `EFF-24`）**：同步广州 `os_pnl_cache.db` 至 `100/100 OS` 后，实测 **`A1Ld9wqd`**（`shortinterest6 × model110`, `REVERSION_AND_MOMENTUM d=4, tr=0.08`, `FULL Sh=1.95, Fit=1.09, TO=8.24%, 9.53bp`）对 `100-OS`（含 `6XGgvmpY` 与 `RR5QjWYz`）的 **`100-OS SC = 0.5904 < 0.65`（`SC_READY_PASS`）**，且远程 PC 直方图 **`>=0.60` 碰撞为 `0` 条（最高桶 `[0.5, 0.6]=60` 条，`PC < 0.60` `PC_PASS_STRICT`！）**；同时 `EUR/model25` 的正交运营效率子项 **`np6JW77q` / `kq87KjPK`（`operating_efficiency_component_percentile`, `FULL 40.73–52.92bp, Sh=1.70–1.85, 2Y=1.79–1.85 PASS, 100-OS SC=0.4534–0.4710 < 0.65`）** 天然具备高 2Y 与高 Margin；
  - 立即热部署 **`S3-r33-EUR-OPEFF-SI6-ORTHO-ram_d4_t08`（8 FULL `NORMAL`, `REVERSION_AND_MOMENTUM d=4, tr=0.08`）** 将 `operating_efficiency_component_percentile` 与 `star_hold_region_rank` / `star_hold_industry_rank` (`2Y=1.91 PASS`) / `star_hold_global_screening_rank` (`2Y=1.84 PASS`) 融合并叠加 `adv20 > {0.15, 0.20, 0.25, 0.35}` 修通 Sub-Universe，同时补入满覆盖纯 `MATRIX` 常规新集 **`EUR_AIFACT_TRANSFER_NORM`（`ai_factor_transfer`, `cov=1.000`）** 与 **`EUR_ANL_CONSENSUS_NORM`（`analyst_consensus`, `valScore=3.0, cov=0.948, dCov=1.000`）**！

- **2026-11-28 03:17 Codex 巡检 [V]**。`S3-r33-EUR-OPEFF-SI6-ORTHO-ram_d4_t08` 完成 8/8 D1 FULL NORMAL，实际 `REVERSION_AND_MOMENTUM d=4, tr=0.08, nanHandling=OFF, maxTrade=OFF`。8 条 Fitness、Sub-Universe、IS Ladder 都失败。与 `A1Ld9wqd` 同式同设置，门控无→0.15（`ZYXxqPQZ`）→0.25（`GrQ6Y1WQ`）时 Sharpe 1.95→1.72→1.42、Fitness 1.09→0.92→0.70、Margin 9.53→8.26→6.83bp。Sub-Universe 相对差距收窄但仍全部失败。四条 operating_efficiency 双支的最高 Sharpe 为 0.80（INEFF-28）。
- **[V] EUR/analyst_consensus 已早停**。64 条 NORMAL QUICK 无一达到 Sharpe 0.80，最高 0.41，守护进程已记录自动停止。EUR/ai_factor_transfer 暂沿现有队列，前 72 条中 1 条达 1.25，该条台账 2Y 为 0.34。
- **2026-11-28 04:16（2 小时定时审计 #26 · 下线已早停 `EUR_ANL_CONSENSUS_NORM` (`0/64`) + `EUR_AIFACT_TRANSFER_NORM` 累计完成 `304 QUICK` + 官方日总回测突破 `4,824 / 4,500`！）**：
  - 已从 `CURATED_RA_D1_CAMPAIGNS` 下线 `EUR_ANL_CONSENSUS_NORM`（`64/64 QUICK`, `0/64 >= 0.80`, `INEFF-28`）；`EUR_AIFACT_TRANSFER_NORM` 已完成 `304 QUICK`（`19` S1, `2` S2, `GrQ6d11O Sh=1.29`），随常规队列完成最后 ~120 条 `NORMAL` 回测后将自动切入 Phase-2 `UNUSED_ALPHA0` 免额队列。
- **2026-11-28 06:20 CST（2小时定时复盘 #27：EST 2026-11-27 跑满 `4,504 NORMAL` / 官方 `4,952` 条切入 Phase-2 `ALPHA0_EXEMPT_ONLY` + 上线两大未触达 `Alphas=0` 纯 `MATRIX` 活动）**：
  - `EUR_AIFACT_TRANSFER_NORM` 累计完成 `360 QUICK`（`19` S1, `2` S2: `GrQ6d11O Sh=1.29, 3.15bp`、`E5mbgaxG Sh=1.25, 2.07bp`）。
  - 随 EST `2026-11-27` 常规完成数达到 **`4,504 >= 4,500`**（官方日回测数 **`4,952`**），守护进程已自动切入 **Phase-2 `ALPHA0_EXEMPT_ONLY`（零常规额度消耗）**。
  - 为填满 EST `2026-11-27` 剩余 ~6.5 小时的免额窗口，已通过 BRAIN `/data-fields?order=alphaCount` 实盘筛出并热部署两个全新未触达 `alphaCount == 0` 纯 `MATRIX` 高覆盖活动：**`EUR_M77_PMM_FREE`（`EUR/TOP2500/model77`，4 个未触达免额字段 `cov=0.858..0.888, dCov=1.000`）** 与 **`EUR_AINEWS_NLP_FREE`（`EUR/TOP2500/ai_news_scores`，8 个未触达免额字段 `cov=0.792, dCov=0.900`，直攻 `0-OS` 空白 `EUR/D1/news 1.2x` 塔）**！
- **2026-11-28 08:15 CST（2小时定时复盘 #28：`EUR_M77_PMM_FREE` 爆出 `24.25bp` 低换手免额种子 + 增补 `admin_ts_regime` 模板族）**：
  - `EUR_M77_PMM_FREE` 已完成 `228` 条零额度 `QUICK`，产出 `8` 条 Stage-1 种子，其中 **`1YGLr8Ak`（`reverse(signed_power(group_zscore(ts_backfill(mdl77_eur_pmmm_relpricestrength_, 21), industry), 1.5))`, `SUBINDUSTRY d=0`）达 `Sh=1.02, Fit=0.65, TO=4.27%, Margin=24.10bp`**，**`6XG1kNVK` 达 `Sh=1.00, Fit=0.62, TO=3.98%, Margin=24.25bp`**，`qM5dQapO` 达 `Sh=0.89, 23.58bp`，`kq8mxrVl`（`mdl77_pmm_rationalalpha`）达 `Sh=0.87, 15.74bp`（`EFF-28`）。已为 `EUR_M77_PMM_FREE` 增补 `admin_ts_regime` 模板族继续零额度深挖！
  - `EUR_AINEWS_NLP_FREE` 完成 `64 QUICK`（`0/64 >= 0.80, maxSh=0.48`），已按早停规则下线（`INEFF-32`）。

- **2026-11-28 06:28 Codex 巡检 [V]**。新免额队列中，`EUR_M77_PMM_FREE` 已完成 16 条 D1 QUICK，0 条正向 Sharpe≥0.80，另有 16 条在途。`EUR_AINEWS_NLP_FREE` 有 16 条排队。累计 `EUR_AIFACT_TRANSFER_NORM` 已完成 360 条，19 条≥0.80，2 条≥1.25。
- **2026-11-28 10:18 CST（2小时定时复盘 #29：`EUR_M77_PMM_FREE` 316/316 完结收口 + 换装 `EUR_AIEQ_VEC_FREE` 6 个未触达 `alphaCount == 0` 免额字段）**：
  - `EUR_M77_PMM_FREE` 累计完成 `316/316` 条零额度 `QUICK`：对最高种子 `1YGLr8Ak`（`mdl77_eur_pmmm_relpricestrength_`, `SUBINDUSTRY d=0`, `Sh=1.02, Fit=0.65, TO=4.27%, 24.10bp`）执行 `100-OS` SC 与远程 PC 直方图核验，虽 `100-OS SC = 0.4580 (< 0.65)`，但远程 **`PC = 0.8854, >=0.70 碰撞高达 1,077 条（>=0.80 达 58 条，PC_ABANDON_CROWDED_OR_FAR）`**，且增补的 `88` 条 `admin_ts_regime` 模板 `0/88 >= 0.80`（`maxSh = 0.64`），已正式收口下线（`INEFF-34`）；
  - 为 `EUR:2` 免额队列换入实盘 API 核验的 **`EUR_AIEQ_VEC_FREE`（`EUR/TOP2500/ai_equity_alpha`，6 个未触达 `alphaCount == 0` `VECTOR` 字段 `cov=0.860, dCov=0.951`，默认 `REVERSION_AND_MOMENTUM` 中性化）**！
- **2026-11-28 17:48 CST（2小时定时复盘 #30：EST 2026-11-27 官方 `7,548 / 4,500` 收官 + `EUR_AIEQ_VEC_FREE` `akRPAAox` 实测 `100-OS SC=0.2109 & PC=0.6359 (ge070=0!)` + 换装 `EUR/model50` 与 `EUR/news85` 恢复 `EUR:2` 常规满槽！）**：
  - **`EUR_AIEQ_VEC_FREE`（`272 QUICK` -> `7` S1, `1` S2）双正交发现（`EFF-34`）**：头部种子 **`akRPAAox`**（`group_zscore(ts_mean(ts_backfill(vec_avg(analyst_opinion_metric_8), 21), 22), subindustry)`, `REVERSION_AND_MOMENTUM d=0, tr=0.04`, `Sh=1.36, Fit=0.70, 2Y=0.92, TO=2.66%, Margin=21.84bp`）经 `100-OS` 本地 SC 与远程 PC 直方图实测，同时达成 **`100-OS SC = 0.2109 (< 0.65 PASS)`** 与 **`Remote PC = 0.6359 (>=0.70 碰撞 = 0 条, PC_PASS_STRICT!)`**！
  - **`EUR:2` 常规队列满仓换血**：`EUR_AIFACT_TRANSFER_NORM`（`432/432 QUICK` 全部跑完，产出 `19` S1、`2` S2，最高 `GrQ6d11O Sh=1.29`）已完结下线；为防止 EST `2026-11-28` `EUR:2` 常规槽空置，立即补入两大实盘 API 核验高覆盖纯 `MATRIX` `NORMAL` 活动：**`EUR_M50_COUNTRY_NORM`（`EUR/TOP2500/model50`，8 个 `cov=1.000, dCov=1.000, aCnt=0..3` 国家层基本面/分析师评分 `MATRIX` 字段）** 与 **`EUR_NEWS85_PYRAMID_NORM`（`EUR/TOP2500/news85`，8 个 `cov=0.839, dCov=1.000, aCnt=8..13` 情绪分布 `MATRIX` 字段，直攻 `0-OS` `EUR/D1/news 1.4x` 空白塔）**！
