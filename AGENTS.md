# WorldQuant BRAIN 知识库 — AGENTS.md

本仓库定位为**纯知识库**：沉淀官方指南、社区精选经验、表达式模板骨架与规则语料，供检索与参考。
不做 alpha 挖掘、回测、提交或标签管理，仓库内不含挖掘运行引擎。本文件只记录不可逾越的红线、
关键真源路径与域概念；目录导航见 [README.md](README.md)。

## 1. 硬红线（严禁违反）

1. **`reference/` 只读保护**：永久只读参考库（前百榜单、管理员原创、前百精华与审计账本），严禁删除、改写或搬移。
2. **凭据不入库、不泄露**：`Password/`、`**/config.yaml`、`.env`、`*secret*`、`*.key`、`*.pem` 严禁读取、打印或提交；平台账号密钥只由本地配置加载。
3. **算子真源以官方实时接口为准**：算子名单 / 存在性 / 可调用性只认实时 `get_operators(/operators)`；知识库内的算子说明仅作语义、用法、签名参考，不在实时清单的算子直接不用。
4. **不触发平台写入**：本仓库代码不调用提交、仿真写入、标签 / 别名变更；不建挖掘守护进程、本地 Web GUI 或调度队列。
5. **离线与测试纪律**：知识库脚本纯离线、不引入平台网络写入；新增 / 改动模块须配 `tests/` 单测并通过回归。

## 2. 域概念（七层，严禁混为一谈）

官方术语表：[BRAIN_OFFICIAL_GLOSSARY.md](docs/official_guides/BRAIN_OFFICIAL_GLOSSARY.md)；本地词汇表：[GLOSSARY.md](GLOSSARY.md)、[CONTEXT.md](CONTEXT.md)。

`Dataset（数据集）` ≠ `Data Field（数据字段）` ≠ `Operator（算子）` ≠ `Template（模板）` ≠ `Expression（表达式）` ≠ `Simulation Settings（设置）` ≠ `Alpha`。

## 3. 资料检索优先级（8:2）

遇到提效 / 降相关 / 排障问题：

- **80% 优先**查阅「管理员原创发帖（WL13229/KH94146）+ 顾问课堂 53 课 + 本地 MCP 知识库（official / forum 表）」；
- 前三者无法解决时，才用 **20%** 查阅普通论坛资料。

原「王哥 skill（`worldquant-brain-cyber-game-king`）」「Top100 黄金顾问（`wq-top-advisors-skill`）」两个外部包已于 2026-12-03 核实缺失，其经验摘要固化在
[reusable_experience_rules.json](config/rules/reusable_experience_rules.json) 的 `key_rules`，作为溯源署名保留，不再作为可查阅入口。

## 4. 规则语料真源

| 类别 | 路径 |
| --- | --- |
| 门槛阈值 / Gold 算子白名单 / 缺陷模板黑名单 / 经验规则 / 模板池 | `config/rules/*.json` |
| RA / PPA 本地标准与禁用字段 | `config/standards/` |
| 可复用经验 playbook | [REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md](docs/整理与研究/records/rules/REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md) |

## 5. 目录与产物边界

- **运行期产物**：`data/`、`staging/forum_import/` 均被 gitignore，可从语料重新构建，不入库。
- **历史研究归档**：`docs/整理与研究/`、`docs/memory/` 为只读参考，其中挖掘批次台账、区域档、复盘结论按归档口径引用，不作为当前可运行流程。
- **模板骨架库**：`scripts/template_kb/` 产物落在 `data/forum_kb/templates/`；QA 经验库产物落在 `data/forum_kb/`。
