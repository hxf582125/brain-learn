# WorldQuant BRAIN Research Context & Domain Language

本文件定义本仓库（纯知识库）使用的规范域术语。七层次等核心词汇见 [`GLOSSARY.md`](GLOSSARY.md)；
平台官方定义见 `docs/official_guides/BRAIN_OFFICIAL_GLOSSARY.md`。

## 平台操作概念

- **Formal Alpha Submission**：调用 `POST /alphas/{id}/submit`。所有自动化脚本与 Agent 永久禁止；提交只能由用户在 BRAIN 平台手动完成。
- **Alpha Pre-Submission Check**：调用只读的 `GET /alphas/{id}/check` 与 `GET /alphas/{id}/correlations/prod` 评估就绪度，不提交。不可简称为 "submit"。
- **Alpha Labeling**：离线 / 本地分类（`RA`、`PPA`、`ATOM`、`GATE4_CANDIDATE_FOR_MANUAL_REVIEW`）。
- **Remote Rename Application**：调用 `PATCH /alphas/{id}`（`set_alpha_properties`）更新名称 / 标签 / 描述。默认禁用，需逐次明确的用户确认。
- **WorldQuant Credential**：存于 `Password/config.yaml`（gitignore）或环境变量 `WQ_USERNAME` / `WQ_PASSWORD` 的平台账号密钥。绝不记录、展示或提交。

## 知识库边界

- 本仓库代码只做语料切块、QA 原子化、向量检索与模板骨架抽取；不仿真、不提交、不打标签、不维护挖掘批次台账状态机。
- 算子存在性 / 可调用性只认官方实时 `get_operators`；知识库内的算子说明仅作语义与用法参考。
