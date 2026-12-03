# `data/` — 知识库运行期产物目录（Git-Ignored）

本目录存放本地知识库的运行期产物，除本说明与 `.gitkeep` 外均被根 `.gitignore` 屏蔽，不进入 Git 仓库：

- `forum_kb/qa/`：论坛帖 QA 原子化文本
- `forum_kb/official/`：官方 / 管理员帖切块 JSONL
- `forum_kb/lancedb_data/`：LanceDB 向量库（官方表 + 论坛表）
- `forum_kb/model/`：本地嵌入模型权重
- `forum_kb/templates/`：模板骨架目录产物（catalog / quarantine / classified / fragments）

这些产物由 `scripts/forum_kb`、`scripts/template_kb` 生成，可从语料重新构建，不入库。
