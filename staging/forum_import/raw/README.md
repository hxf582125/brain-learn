# raw/ — 插件导出的原始 JSON 暂存区

把 WebDataScope 侧栏「Community → 社区数据 → 导出 JSON」得到的
`WQP_CommunityState_<时间戳>.json` 放在本目录（纯原始快照，不做手工编辑）。

- 转换产物（Markdown）写在上一级 `../posts/`、`../articles/`，不要回写到本目录。
- 本目录属于 staging 豁免区：产物不复制进 `reference/`、`docs/official_guides/`；
  入库命令见 `scripts/forum_kb/README.md` 第 7.1 节。
- 运行示例（仓库根目录、`brain-learn` 环境）：

```powershell
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py `
  --input "staging\forum_import\raw\WQP_CommunityState_<时间戳>.json"
```
