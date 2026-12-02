# BRAIN 算子总索引（167 个，离线目录导出）

> 逐条语义见同目录 `<算子名>.md`；来源 `docs/official_guides/wqapi_hualabtech/operator-reference.json`（catalog 1.15.3，含平台实测案例）。

共 167 个算子，分 8 个类别。

## Time Series（56）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `days_from_last_change` | `days_from_last_change(x)` | MATRIX→MATRIX | 距上次变化天数：返回当前值与上次不同值之间的天数，用于检测状态持续性。 |
| `hump` | `hump(x, hump=0.01)` | MATRIX→MATRIX | 逐日变化限幅：当今天的 x 相对前一期输出变化很小时保持前值；变化超过平台按 h |
| `hump_decay` | `hump_decay(x, p=0, relative=false)` | MATRIX→MATRIX | 小变化抑制：比较当前 x 与前一期输出；变化未超过阈值时沿用前值，超过阈值时才采 |
| `inst_tvr` | `inst_tvr(x, d)` | MATRIX→MATRIX | 单标的时序换手率：用过去 d 天内 x 的相邻日绝对变动总额除以对应持仓值总额， |
| `jump_decay` | `jump_decay(x, d, stddev=false, sensitivity=0.5, force=0.1)` | MATRIX→MATRIX | 跳跃衰减：检测当前 x 相对前一期的异常大跳变；触发阈值时仅保留 force 比 |
| `kth_element` | `kth_element(x, d, k, ignore="NaN")` | MATRIX→MATRIX | 窗口内第 k 个有效历史值：从当前日向过去 d 期搜索 x，跳过 ignore  |
| `last_diff_value` | `last_diff_value(x, d)` | MATRIX→MATRIX | 最近不同历史值：在过去 d 期内向前查找最近一个不等于当前 x 的取值并返回它； |
| `ts_arg_max` | `ts_arg_max(x, d)` | MATRIX→MATRIX | 滚动最大值距今天数：在过去 d 期内找到 x 的最大值，返回它距离当前日的交易期 |
| `ts_arg_min` | `ts_arg_min(x, d)` | MATRIX→MATRIX | 滚动最小值距今天数：在过去 d 期内找到 x 的最小值，返回它距离当前日的交易期 |
| `ts_av_diff` | `ts_av_diff(x, d)` | MATRIX→MATRIX | 时序均值偏离：用当前 x 减去过去 d 期 x 的算术平均；计算均值时忽略窗口中 |
| `ts_backfill` | `ts_backfill(x, lookback=d, k=1)` | MATRIX→MATRIX | 时序回填：当当前 x 为 NaN 时，在过去 lookback 期内由近到远寻找 |
| `ts_co_kurtosis` | `ts_co_kurtosis(y, x, d)` | MATRIX→MATRIX | 时序共峰度：在过去 d 期内计算 y 与 x 的四阶标准化交叉中心矩，衡量两序列 |
| `ts_co_skewness` | `ts_co_skewness(y, x, d)` | MATRIX→MATRIX | 时序共偏度：在过去 d 期内计算 y 与 x 的三阶标准化交叉中心矩，衡量两序列 |
| `ts_corr` | `ts_corr(x, y, d)` | MATRIX→MATRIX | 滚动皮尔逊相关：对每个标的分别计算 x 与 y 在过去 d 期的线性相关方向和强 |
| `ts_count_nans` | `ts_count_nans(x, d)` | MATRIX→MATRIX | 滚动缺失值计数：统计每个标的当前及过去 d-1 期内 x 为 NaN 的期数，用 |
| `ts_covariance` | `ts_covariance(y, x, d)` | MATRIX→MATRIX | 滚动协方差：对每个标的分别计算 y 与 x 在过去 d 期相对各自均值的共同变化 |
| `ts_decay_exp_window` | `ts_decay_exp_window(x, d, factor=1.0, nan=true)` | MATRIX→MATRIX | 指数衰减窗口：对过去 d 天的 x 按 factor 的幂赋权，越近期权重越高； |
| `ts_decay_linear` | `ts_decay_linear(x, d, dense=false)` | MATRIX→MATRIX | 线性衰减窗口：对过去 d 期按时间线性赋权，最新值权重最大、最旧值权重最小；de |
| `ts_delay` | `ts_delay(x, d)` | MATRIX→MATRIX | 时序延迟：对每个标的返回 d 个交易期之前的 x，用于构造滞后特征、差分和收益率 |
| `ts_delta` | `ts_delta(x, d)` | MATRIX→MATRIX | 时序差分：用当前 x 减去 d 个交易期之前的 x，正值表示相对 d 期前上升， |
| `ts_delta_limit` | `ts_delta_limit(x, y, limit_volume=0.1)` | MATRIX→MATRIX | 持仓变化限幅：把 x 相邻日期之间的变化限制为 y 的指定比例；y 可用成交量、 |
| `ts_entropy` | `ts_entropy(x, d, buckets=10)` | MATRIX→MATRIX | 时序信息熵：把每个标的过去 d 天的 x 划入 buckets 个直方图区间，根 |
| `ts_ir` | `ts_ir(x, d)` | MATRIX→MATRIX | 滚动信息比率：对每个标的用过去 d 期 x 的平均值除以同期标准差，衡量单位波动 |
| `ts_kurtosis` | `ts_kurtosis(x, d)` | MATRIX→MATRIX | 滚动峰度：计算每个标的过去 d 期 x 的四阶标准化中心矩，衡量分布的尖峭程度和 |
| `ts_max` | `ts_max(x, d)` | MATRIX→MATRIX | 滚动最大值：对每个标的返回当前及过去 d-1 期 x 中的最大值。 |
| `ts_max_diff` | `ts_max_diff(x, d)` | MATRIX→MATRIX | 距滚动最大值的差：用当前 x 减去过去 d 期的最大值；结果通常不大于 0，等于 |
| `ts_mean` | `ts_mean(x, d)` | MATRIX→MATRIX | 滚动算术平均：对每个标的计算当前及过去 d-1 期 x 的简单平均，用于平滑短期 |
| `ts_median` | `ts_median(x, d)` | MATRIX→MATRIX | 滚动中位数：对每个标的返回当前及过去 d-1 期 x 的中位数，相比均值更不受极 |
| `ts_min` | `ts_min(x, d)` | MATRIX→MATRIX | 滚动最小值：对每个标的返回当前及过去 d-1 期 x 中的最小值。 |
| `ts_min_diff` | `ts_min_diff(x, d)` | MATRIX→MATRIX | 距滚动最小值的差：用当前 x 减去过去 d 期的最小值；结果通常不小于 0，等于 |
| `ts_min_max_cps` | `ts_min_max_cps(x, d, f=2)` | MATRIX→MATRIX | 滚动最小最大中心偏离：把过去 d 期最小值与最大值相加，再减去 f 倍当前 x； |
| `ts_min_max_diff` | `ts_min_max_diff(x, d, f=0.5)` | MATRIX→MATRIX | 相对滚动中点的偏离：用当前 x 减去过去 d 期最小值与最大值之和的 f 倍；f |
| `ts_moment` | `ts_moment(x, d, k=0)` | MATRIX→MATRIX | 滚动中心矩：计算每个标的过去 d 期 x 相对窗口均值的 k 阶矩；k=2 对应 |
| `ts_partial_corr` | `ts_partial_corr(x, y, z, d)` | MATRIX→MATRIX | 滚动偏相关：在过去 d 期内移除第三序列 z 对 x 与 y 的线性影响，再衡量 |
| `ts_percentage` | `ts_percentage(x, d, percentage=0.5)` | MATRIX→MATRIX | 滚动分位点：返回每个标的过去 d 期 x 中由 percentage 指定的分位 |
| `ts_poly_regression` | `ts_poly_regression(y, x, d, k=1)` | MATRIX→MATRIX | 滚动多项式回归残差：在过去 d 期内用 x、x²…xᵏ 拟合 y，并返回 y 减 |
| `ts_product` | `ts_product(x, d)` | MATRIX→MATRIX | 滚动乘积：对每个标的把当前及过去 d-1 期 x 连乘，可用于复合增长或几何均值 |
| `ts_quantile` | `ts_quantile(x, d, driver="gaussian")` | MATRIX→MATRIX | 时序分位映射：先计算当前 x 在过去 d 期内的归一化排名，再通过 driver |
| `ts_rank` | `ts_rank(x, d, constant=0)` | MATRIX→MATRIX | 时序归一化排名：比较当前 x 与同一标的过去 d 期取值，返回当前值在窗口内的  |
| `ts_rank_gmean_amean_diff` | `ts_rank_gmean_amean_diff(input1, input2, input3,..., d)` | MATRIX→MATRIX | 时序排名几何均值与算术均值差：多输入排名差异。 |
| `ts_regression` | `ts_regression(y, x, d, lag=0, rettype=0)` | MATRIX→MATRIX | 时序回归：在过去 d 天内，以 x 为自变量、y 为因变量做滚动最小二乘回归；l |
| `ts_returns` | `ts_returns(x, d, mode=1)` | MATRIX→MATRIX | d 期相对变动：mode=1 用 d 期前的值作分母计算普通收益率；mode=2 |
| `ts_scale` | `ts_scale(x, d, constant=0)` | MATRIX→MATRIX | 滚动最小最大缩放：用过去 d 期的最小值和最大值把当前 x 映射到 [0,1]， |
| `ts_skewness` | `ts_skewness(x, d)` | MATRIX→MATRIX | 滚动偏度：计算每个标的过去 d 期 x 的三阶标准化中心矩，衡量窗口分布相对于均 |
| `ts_std_dev` | `ts_std_dev(x, d)` | MATRIX→MATRIX | 滚动标准差：衡量每个标的过去 d 期 x 相对窗口均值的离散程度，值越大表示时序 |
| `ts_step` | `ts_step(1)` | MATRIX→MATRIX | 时序计数阶跃：生成随交易日推进的时间索引，常用作时序回归的自变量；传入 1 时按 |
| `ts_sum` | `ts_sum(x, d)` | MATRIX→MATRIX | 滚动求和：对每个标的把当前及过去 d-1 期 x 相加，返回窗口总量。 |
| `ts_target_tvr_decay` | `ts_target_tvr_decay(x, lambda_min=0, lambda_max=1, target_tvr)` | MATRIX→MATRIX | 目标换手衰减：在 lambda_min 与 lambda_max 范围内自动选择 |
| `ts_target_tvr_delta_limit` | `ts_target_tvr_delta_limit(x, y, lambda_min=0, lambda_max=1, target_tvr)` | MATRIX→MATRIX | 目标换手变化限幅：结合规模基准 y，在 lambda_min 与 lambda_ |
| `ts_target_tvr_hump` | `ts_target_tvr_hump(x, lambda_min=0, lambda_max=1, target_tvr)` | MATRIX→MATRIX | 目标换手驼峰限制：在 lambda_min 与 lambda_max 范围内自动 |
| `ts_theilsen` | `ts_theilsen(x, y, d)` | MATRIX→MATRIX | 滚动 Theil–Sen 斜率：在过去 d 期内对 x 与 y 的所有有效点对计 |
| `ts_triple_corr` | `ts_triple_corr(x, y, z, d)` | MATRIX→MATRIX | 时序三重相关：在过去 d 期内计算 x、y、z 的三阶标准化交叉中心矩，衡量三个 |
| `ts_vector_neut` | `ts_vector_neut(x, y, d)` | MATRIX→MATRIX | 时序向量中性化：在每个标的过去 d 期的时序空间内，从 x 中减去其在 y 方向 |
| `ts_vector_proj` | `ts_vector_proj(x, y, d)` | MATRIX→MATRIX | 时序向量投影：把每个标的过去 d 期的 x 序列投影到同期 y 序列方向，返回  |
| `ts_weighted_decay` | `ts_weighted_decay(x, k=0.5)` | MATRIX→MATRIX | 两期加权衰减：用 k 加权当前 x，用 1-k 加权前一期 x，在保留最新信息的 |
| `ts_zscore` | `ts_zscore(x, d)` | MATRIX→MATRIX | 滚动 Z 分数：用当前 x 减去过去 d 期均值，再除以同期标准差，表示当前值偏 |

## Arithmetic（34）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `abs` | `abs(x)` | MATRIX→MATRIX | 绝对值函数，将负数转为正数，正数和零保持不变。 |
| `add` | `add(x, y, ..., filter=false)` | MATRIX→MATRIX | 逐元素加法。将两个或多个输入逐元素相加；filter=true 时先把 NaN  |
| `arc_cos` | `arc_cos(x)` | MATRIX→MATRIX | 反余弦函数。将 [-1, 1] 区间的输入映射到 [0, pi] 的弧度值；输入 |
| `arc_sin` | `arc_sin(x)` | MATRIX→MATRIX | 反正弦函数。将 [-1, 1] 区间的输入映射到 [-pi/2, pi/2] 的 |
| `arc_tan` | `arc_tan(x)` | MATRIX→MATRIX | 反正切函数。将任意实数输入映射到 (-pi/2, pi/2) 的弧度值。无定义域 |
| `ceiling` | `ceiling(x)` | MATRIX→MATRIX | 向上取整函数。返回大于或等于输入值的最小整数。 |
| `densify` | `densify(x)` | GROUP→GROUP | 分组字段压缩。将具有许多分组桶的分组字段转换为更少的仅含可用桶的密集表示，以提高 |
| `divide` | `divide(x, y), x / y` | MATRIX→MATRIX | 除法运算，返回 x 除以 y 的逐元素结果（x / y）。需注意除数为零会导致错 |
| `exp` | `exp(x)` | MATRIX→MATRIX | 自然指数函数，返回 e 的 x 次幂（e≈2.718），对输入逐元素求指数。 |
| `floor` | `floor(x)` | MATRIX→MATRIX | 向下取整函数。返回小于或等于输入值的最大整数。 |
| `fraction` | `fraction(x)` | MATRIX→MATRIX | 小数部分函数。去除整数部分，仅保留带符号的小数部分。 |
| `inverse` | `inverse(x)` | MATRIX→MATRIX | 倒数函数，返回 1 除以 x 的逐元素结果。需注意 x=0 时会导致错误，常用加 |
| `log` | `log(x)` | MATRIX→MATRIX | 自然对数函数，对正数输入逐元素求自然对数 ln(x)，常用于正值数据的压缩变换。 |
| `log_diff` | `log_diff(x)` | MATRIX→MATRIX | 对数差分函数，返回当前值与前一期值的对数差 log(x[t]) - log(x[ |
| `max` | `max(x, y,..)` | MATRIX→MATRIX | 最大值函数，返回所有输入中逐元素的最大值，至少需要 2 个输入。 |
| `min` | `min(x, y,..)` | MATRIX→MATRIX | 最小值函数，返回所有输入中逐元素的最小值，至少需要 2 个输入。 |
| `multiply` | `multiply(x, y, ..., filter=false)` | MATRIX→MATRIX | 逐元素乘法：将两个或多个输入逐元素相乘；filter=true 时先把输入中的  |
| `nan_mask` | `nan_mask(x, y)` | MATRIX→MATRIX | NaN 掩码函数，若第二个参数（掩码）在对应位置为负数，则将第一个参数的对应值替 |
| `nan_out` | `nan_out(x, lower=…, upper=…)` | MATRIX→MATRIX | 区间外置 NaN 函数，若 x 小于 lower 或大于 upper 则返回 N |
| `pasteurize` | `pasteurize(x)` | MATRIX,GROUP→MATRIX / GROUP | 巴氏化处理，若输入为 INF 或标的不在 Alpha 宇宙内则置为 NaN，用于 |
| `power` | `power(x, y, precise=false)` | MATRIX→MATRIX | 幂函数：逐元素返回 x 的 y 次幂；precise=true 启用精确计算模式 |
| `purify` | `purify(x)` | MATRIX,GROUP→MATRIX / GROUP | 净化处理，将 INF（正负无穷）替换为 NaN，用于清除异常无穷值。 |
| `replace` | `replace(x, target="v1 v2", dest="d1 d2")` | MATRIX→MATRIX | 值替换函数，将输入中等于 target 的值替换为 dest；支持数值或空格分隔 |
| `reverse` | `reverse(x)` | MATRIX,GROUP→MATRIX / GROUP | 数值取负：对 MATRIX 的每个数值或 GROUP 的每个组标签乘以 -1，并 |
| `round` | `round(x)` | MATRIX→MATRIX | 四舍五入函数，将输入四舍五入到最接近的整数。 |
| `round_down` | `round_down(x, f=1)` | MATRIX→MATRIX | 向下取整到 f 倍数，返回小于等于输入的最大 f 倍数，f 默认为 1。 |
| `s_log_1p` | `s_log_1p(x)` | MATRIX→MATRIX | 符号保持对数压缩函数，将输入映射到 (-1,1) 区间，保留正负号，高值仍高，负 |
| `sigmoid` | `sigmoid(x)` | MATRIX→MATRIX | Sigmoid 函数，返回 1/(1+exp(-x))，将输入映射到 (0,1) |
| `sign` | `sign(x)` | MATRIX,GROUP→MATRIX | 符号函数，返回输入的符号：正数→+1，负数→-1，零→0，NaN→NaN。 |
| `signed_power` | `signed_power(x, y)` | MATRIX→MATRIX | 符号保持幂函数，返回 x 的 y 次幂且保留 x 的符号，与 power 区别在 |
| `sqrt` | `sqrt(x)` | MATRIX→MATRIX | 平方根函数。返回 x 的非负平方根，等价于 power(x, 0.5)；当 x  |
| `subtract` | `subtract(x, y, filter=false)` | MATRIX→MATRIX | 逐元素减法。将两个输入逐元素相减，保留方向信息（x-y）；filter=true |
| `tanh` | `tanh(x)` | MATRIX→MATRIX | 双曲正切函数。将任意实数输入映射到 (-1,1) 区间，压缩极端值且保留符号与方 |
| `to_nan` | `to_nan(x, value=0, reverse=false)` | MATRIX→MATRIX | 数值与 NaN 互换：reverse=false 时把等于 value 的元素转 |

## Group（20）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `group_backfill` | `group_backfill(x, group, d, std=4.0)` | MATRIX,GROUP→MATRIX | 组内回填算子：对当日为 NaN 的个股，用同组其他个股在过去 d 天内非 NaN |
| `group_cartesian_product` | `group_cartesian_product(g1, g2)` | GROUP→GROUP | 笛卡尔积分组：合并两个独立分组为一个更细粒度的新分组，新分组数 = g1 分组数 |
| `group_coalesce` | `group_coalesce(original_group, group2,...)` | GROUP→GROUP | 组合并（Coalesce）算子：若 original_group 未覆盖全市场（ |
| `group_count` | `group_count(x, group)` | MATRIX,GROUP→MATRIX | 分组计数算子：统计同组内具有有效值 x 的标的数量，返回每只股票所在组的计数值（ |
| `group_extra` | `group_extra(x, weight, group)` | MATRIX,GROUP→MATRIX | 分组补充算子：将 x 中的 NaN 用其所属组的加权均值替换，其余非 NaN 保 |
| `group_max` | `group_max(x, group)` | MATRIX,GROUP→MATRIX | 分组最大值：返回每只股票所在组内 x 的最大值（组内广播），用于捕捉组内极值或构 |
| `group_mean` | `group_mean(x, weight, group)` | MATRIX,GROUP→MATRIX | 分组调和均值：计算组内 x 的加权调和均值（对比率类如 P/E 更稳健，削弱极值 |
| `group_median` | `group_median(x, group)` | MATRIX,GROUP→MATRIX | 分组中位数：返回每只股票所在组内 x 的中位数（组内广播），对偏态分布比均值更稳 |
| `group_min` | `group_min(x, group)` | MATRIX,GROUP→MATRIX | 分组最小值：返回每只股票所在组内 x 的最小值（组内广播）。 |
| `group_multi_regression` | `group_multi_regression(y, x1, x2,..., group, days=0, lag=0, solver="SVD")` | MATRIX,GROUP→MATRIX | 分组多元回归：对每组在窗口 days 内以 y 对 x1,x2... 回归，输出 |
| `group_neutralize` | `group_neutralize(x, group)` | MATRIX,GROUP→MATRIX | 分组中性化：减去组内均值消除组间偏差，使信号为组内相对值。 |
| `group_normalize` | `group_normalize(x, group, constantCheck=False, tolerance=0.01, scale=1)` | MATRIX,GROUP→MATRIX | 分组归一化：将组内 x 按绝对值和做缩放归一，使组内 /x/ 和为 scale， |
| `group_percentage` | `group_percentage(x, group, percentage=0.5)` | MATRIX,GROUP→MATRIX | 分组分位数：在每个 group 内按 x 排序，取 percentage 指定分 |
| `group_rank` | `group_rank(x, group)` | MATRIX,GROUP→MATRIX | 分组排名：组内按 x 排名归一化到 [0,1]。 |
| `group_scale` | `group_scale(x, group)` | MATRIX,GROUP→MATRIX | 分组缩放：组内 (x-min)/(max-min) 到 [0,1]。 |
| `group_std_dev` | `group_std_dev(x, group)` | MATRIX,GROUP→MATRIX | 分组标准差：按 group 划分标的，在每个截面内计算 x 的组内标准差，并把同 |
| `group_sum` | `group_sum(x, group)` | MATRIX,GROUP→MATRIX | 分组求和：按 group 划分标的，在每个截面内汇总 x 的组内总和，并把同一组 |
| `group_vector_neut` | `group_vector_neut(x, y, g)` | MATRIX,GROUP→MATRIX | 分组向量中性化：在每个分组 g 内将向量 x 对 y 做正交化/回归残差，去除  |
| `group_vector_proj` | `group_vector_proj(x, y, g)` | MATRIX,GROUP→MATRIX | 分组向量投影：在每个分组 g 内将向量 x 投影到 y 方向，提取与 y 对齐的 |
| `group_zscore` | `group_zscore(x, group)` | MATRIX,GROUP→MATRIX | 分组 Z-score：组内标准化，(x - 组均值)/组标准差，用于组内比较。 |

## Cross Sectional（17）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `generalized_rank` | `generalized_rank(x, m)` | MATRIX→MATRIX | 广义截面排序。基于带符号的距离均值对资产进行截面排序，m 控制距离幂次：m=1  |
| `multi_regression` | `multi_regression(y, x1, x2,..., days=0, lag=0, solver="SVD")` | MATRIX→MATRIX | 多元截面回归。每天对 y 关于多个自变量 x1,x2,… 做横截面最小二乘回归， |
| `normalize` | `normalize(x, useStd=false, limit=0.0)` | MATRIX→MATRIX | 截面标准化。每日减去市场均值，可选除以截面标准差并截断到[-limit,+lim |
| `one_side` | `one_side(x, side)` | MATRIX→MATRIX | 单边化。将截面信号整体平移使 Alpha 变为只做多（long）或只做空（sho |
| `quantile` | `quantile(x, driver="gaussian", sigma=1.0)` | MATRIX→MATRIX | 截面分位数变换。先对截面做秩与移位，再按指定分布（gaussian/cauchy |
| `rank` | `rank(x, rate=2)` | MATRIX→MATRIX | 截面排序。每日将截面数值按大小排序并均匀映射到[0,1]，去除量纲、抑极值，是最 |
| `rank_by_side` | `rank_by_side(x, rate=2, scale=1)` | MATRIX→MATRIX | 按侧截面排序。分别对正值和负值侧内部排序并按 scale 缩放至账本，保留原始多 |
| `rank_gmean_amean_diff` | `rank_gmean_amean_diff(input1, input2, input3,...)` | MATRIX→MATRIX | 截面几何均值与算术均值秩差。对多个输入分别做截面 rank 后，计算其几何均值与 |
| `regression_neut` | `regression_neut(y, x)` | MATRIX→MATRIX | 截面回归中性化。对截面做 y 关于 x 的 OLS 回归 ŷ=a+b·x，输出 |
| `regression_proj` | `regression_proj(y, x)` | MATRIX→MATRIX | 截面回归投影。对截面做 y 关于 x 的 OLS 回归 ŷ=a+b·x，输出投 |
| `scale` | `scale(x, scale=1, longscale=1, shortscale=1)` | MATRIX→MATRIX | 截面缩放。将输入按当日绝对值和归一至指定账本规模，支持分别调整多空规模。 |
| `scale_down` | `scale_down(x, constant=0)` | MATRIX→MATRIX | 截面缩比。将每日截面值按比例缩至[0,1]使最小→0最大→1，constant  |
| `truncate` | `truncate(x, maxPercent)` | MATRIX→MATRIX | 截面截断。将截面数值截断至最大权重 maxPercent（小数记法），限制单股对 |
| `vector_neut` | `vector_neut(x, y)` | MATRIX→MATRIX | 向量正交化。移除 x 中可被 y 解释的分量，得到与 y 正交的新向量 x*，消 |
| `vector_proj` | `vector_proj(x, y)` | MATRIX→MATRIX | 向量投影。将 x 投影到 y 方向，得到 x 在 y 上可解释的分量，用于衡量共 |
| `winsorize` | `winsorize(x, std=4)` | MATRIX→MATRIX | 截面 Winsorize（缩尾）算子：将当日截面数据中超出均值 ± std×标准 |
| `zscore` | `zscore(x)` | MATRIX→MATRIX | 截面 ZScore 标准化算子：将当日截面数据标准化为 (x-均值)/标准差，衡 |

## Logical（15）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `and` | `and(input1, input2)` | MATRIX→MATRIX | 逻辑与：两输入均为真（非零）时返回 1，否则 0。 |
| `equal` | `equal(input1, input2)` | MATRIX→MATRIX | 相等判断：两输入相等时返回 1，否则 0。 |
| `greater` | `greater(input1, input2)` | MATRIX→MATRIX | 大于判断：input1 > input2 时返回 1，否则 0。 |
| `greater_equal` | `greater_equal(input1, input2)` | MATRIX→MATRIX | 大于等于判断：input1 >= input2 时返回 1，否则 0。 |
| `if_else` | `if_else(input1, input2, input3)` | MATRIX→MATRIX | 条件分支：input1 为 MATRIX 条件，input2 为条件成立时返回的 |
| `is_finite` | `is_finite(input)` | MATRIX→MATRIX | 有限判断：数值有限（非 NaN/Inf）时返回 1，否则 0。 |
| `is_nan` | `is_nan(input)` | MATRIX→MATRIX | NaN 判断：输入为 NaN 时返回 1，否则 0。 |
| `is_not_finite` | `is_not_finite(input)` | MATRIX→MATRIX | 非有限判断：输入为 NaN 或 Inf 时返回 1，否则 0，是 is_fini |
| `is_not_nan` | `is_not_nan(input)` | MATRIX→MATRIX | 非 NaN 判断：输入不为 NaN 时返回 1，否则 0，是 is_nan 的逻 |
| `less` | `less(input1, input2)` | MATRIX→MATRIX | 小于判断：input1 < input2 时返回 1，否则 0。 |
| `less_equal` | `less_equal(input1, input2)` | MATRIX→MATRIX | 小于等于判断：input1 <= input2 时返回 1，否则 0。 |
| `negate` | `negate(input)` | MATRIX→MATRIX | 逻辑非：先把输入逐元素转换为布尔值；假值返回 1，真值返回 0。数值取负应使用  |
| `not` | `not(x)` | MATRIX→MATRIX | 逻辑非：输入为 0 时返回 1，非 0 时返回 0。 |
| `not_equal` | `not_equal(input1, input2)` | MATRIX→MATRIX | 不等判断：input1 != input2 时返回 1，否则 0。 |
| `or` | `or(input1, input2)` | MATRIX→MATRIX | 逻辑或：两输入任一为真时返回 1，否则 0。 |

## Vector（15）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `vec_avg` | `vec_avg(x)` | VECTOR→MATRIX | 向量均值：对每个标的和日期，将 VECTOR 字段中的全部元素求算术平均，汇总为 |
| `vec_choose` | `vec_choose(x, nth=k)` | VECTOR→MATRIX | 向量元素选择：从每个 VECTOR 中取索引为 nth 的元素；索引从 0 开始 |
| `vec_count` | `vec_count(x)` | VECTOR→MATRIX | 向量元素计数：统计每个 VECTOR 字段中包含的元素个数，结果按标的和日期组成 |
| `vec_filter` | `vec_filter(vec, value=nan)` | VECTOR→VECTOR | 向量过滤：从 VECTOR 中移除等于 value 的元素；可用空格分隔的字符串 |
| `vec_ir` | `vec_ir(x)` | VECTOR→MATRIX | 向量信息比率：对每个 VECTOR 的元素计算算术均值与标准差之比，汇总为一个  |
| `vec_kurtosis` | `vec_kurtosis(x)` | VECTOR→MATRIX | 向量峰度：衡量每个 VECTOR 内元素分布的尖峭程度和尾部厚度，汇总为一个 M |
| `vec_max` | `vec_max(x)` | VECTOR→MATRIX | 向量最大值：从每个 VECTOR 的全部元素中取最大值，结果按标的和日期组成 M |
| `vec_min` | `vec_min(x)` | VECTOR→MATRIX | 向量最小值：从每个 VECTOR 的全部元素中取最小值，结果按标的和日期组成 M |
| `vec_norm` | `vec_norm(x)` | VECTOR→MATRIX | 向量绝对值和：对每个 VECTOR 的所有元素取绝对值后求和，即 L1 范数，汇 |
| `vec_percentage` | `vec_percentage(x, percentage=0.5)` | VECTOR→MATRIX | 向量分位数：返回每个 VECTOR 元素分布中由 percentage 指定的分 |
| `vec_powersum` | `vec_powersum(x, constant=2)` | VECTOR→MATRIX | 向量幂和：将每个 VECTOR 元素提升到 constant 次幂后求和，汇总为 |
| `vec_range` | `vec_range(x)` | VECTOR→MATRIX | 向量极差：用每个 VECTOR 的最大元素减去最小元素，结果按标的和日期组成 M |
| `vec_skewness` | `vec_skewness(x)` | VECTOR→MATRIX | 向量偏度：衡量每个 VECTOR 内元素分布相对于均值的不对称程度，汇总为一个  |
| `vec_stddev` | `vec_stddev(x)` | VECTOR→MATRIX | 向量标准差：衡量每个 VECTOR 内元素相对其均值的离散程度，汇总为一个 MA |
| `vec_sum` | `vec_sum(x)` | VECTOR→MATRIX | 向量求和：将每个 VECTOR 字段中的全部元素相加，汇总为一个 MATRIX  |

## Transformational（8）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `bucket` | `bucket(x, range=…, buckets=…, skipBoth=false, NaNGroup=false)` | MATRIX,GROUP→GROUP | 分桶：将连续值按区间或分位数分桶生成分组。 |
| `clamp` | `clamp(x, lower=…, upper=…, inverse=false, mask=…)` | MATRIX→MATRIX | 区间截断或区间掩码：inverse=false 时把 x 限制在给定上下界内；i |
| `filter` | `filter(x, h=…, t=…)` | MATRIX→MATRIX | 线性递归滤波：h 指定历史输入 x 的权重，t 指定历史输出的反馈权重；两者均为 |
| `keep` | `keep(x, f, period=5)` | MATRIX→MATRIX | 事件后保持：当监控序列 f 发生变化时输出当日 x，并在 f 停止变化后的 pe |
| `left_tail` | `left_tail(x, maximum)` | MATRIX→MATRIX | 保留左尾：返回小于或等于 maximum 的 x；大于 maximum 的值转换 |
| `right_tail` | `right_tail(x, minimum)` | MATRIX→MATRIX | 保留右尾：返回大于或等于 minimum 的 x；小于 minimum 的值转换 |
| `tail` | `tail(x, lower=0, upper=0, newval=0)` | MATRIX→MATRIX | 区间内替换：当 x 严格位于 lower 与 upper 之间时返回 newva |
| `trade_when` | `trade_when(x, y, z)` | MATRIX→MATRIX | 条件交易与持仓保持：x 是入场或更新条件，y 是条件触发时采用的新 Alpha  |

## Special（2）

| 算子 | 签名 | 输入→输出 | 一句话 |
| --- | --- | --- | --- |
| `convert` | `convert(x, mode="dollar2share")` | MATRIX→MATRIX | 换算：按 pv1 收盘价在美元金额与股数之间转换，默认 dollar2share |
| `inst_pnl` | `inst_pnl(x1, [x2, [x3]])` | MATRIX,SCALAR→MATRIX | 单标的损益：根据一个至三个输入信号逐日计算每只股票的 PnL 贡献；计算依赖 p |
