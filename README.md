# WorldQuant BRAIN 本地知识库（brain-learn）

本仓库是 BRAIN 平台的**纯知识库**：沉淀官方指南、社区精选经验、表达式模板骨架与规则语料，
供 Agent 在改表达式前查官方红线、排障时查社区经验、参考模板骨架。
**本仓库不做 alpha 挖掘、回测、提交或标签管理**，也不含挖掘运行引擎。

## 知识库代码（`scripts/`）

| 目录 | 定位 | 手册 |
| --- | --- | --- |
| `scripts/forum_kb/` | QA 原子化 → BGE 向量 → LanceDB 混合检索 → FastMCP 双工具（官方准则 + 社区经验） | [`scripts/forum_kb/README.md`](scripts/forum_kb/README.md) |
| `scripts/forum_crawl/` | 浏览器插件导出的 `WQP_CommunityState_*.json` 离线渲染为同格式 Markdown，落 staging 供知识库消费 | [`scripts/forum_crawl/README.md`](scripts/forum_crawl/README.md) |
| `scripts/template_kb/` | 从原始帖文抽取 FastExpression 模板骨架，归一去重形成可结构化检索的目录（与 QA 库分离） | [`scripts/template_kb/README.md`](scripts/template_kb/README.md) |

## 语料与参考

| 路径 | 定位 |
| --- | --- |
| `reference/` | **永久只读参考库**：前百榜单、管理员原创帖、前百精华帖与审计账本 |
| `docs/official_guides/` | 官方总结、平台 API/算子目录、官方术语表、课件与笔记 |
| `docs/顾问课堂视频总结/` | 顾问课堂视频原始转录、逐课纪要与主题知识 |
| `docs/整理与研究/` | 研究规则、四关筛选标准、算子分类、术语表与历史研究归档 |
| `docs/template_kb/` | 模板知识库方案基线与筛选规格（设计留档） |
| `docs/memory/` | 高确定性实证复盘归档 |
| `doc/` | 单篇论坛原料与知识库建设分析 |
| `staging/` | 待入库暂存：论坛专著总结、模板分类指南、`forum_import/` 转换原料 |

## 规则配置

| 路径 | 定位 |
| --- | --- |
| `config/standards/` | RA / PPA 本地标准与禁用字段 JSON |
| `config/rules/` | 门槛阈值、Gold 算子白名单、缺陷模板黑名单、可复用经验规则、50/50 模板池 |

## 运行期数据（gitignore，不入库）

- `data/forum_kb/`：QA 文本、官方切块、LanceDB 向量库、本地嵌入模型、模板库产物。
- `staging/forum_import/`：插件导出转换后的文章 / 帖子 / 原始 JSON 原料。

## 测试

```powershell
$env:PYTHONPATH="scripts;scripts/forum_kb;scripts/forum_crawl;scripts/template_kb"
python -m pytest tests/unit scripts/forum_kb/tests scripts/forum_crawl/tests -q
```

## 部署

`deploy/`：知识库 MCP 服务的 Docker 常驻镜像（Streamable HTTP）。本地索引初始化在 conda 环境完成，
容器只负责常驻检索，不跑建库 / 原子化。详见 [`deploy/README.md`](deploy/README.md)。

## 红线（摘要，详见 `AGENTS.md`）

- `reference/` 为只读保护资产；平台凭据（`Password/`、`config.yaml`、`.env`）严禁入库或泄露。
- 算子名单 / 存在性 / 可调用性只认官方实时 `get_operators`，知识库算子内容仅作语义参考。
- 本仓库不调用平台提交、仿真写入或标签变更。
