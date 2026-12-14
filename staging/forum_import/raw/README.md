# raw/ — 插件导出的原始 JSON 暂存区

把 WebDataScope 侧栏「Community → 社区数据 → 导出 JSON」得到的
`WQP_CommunityState_<时间戳>.json` 放在本目录（纯原始快照，不做手工编辑）。

- 转换产物（Markdown）写在上一级 `../posts/`、`../articles/`，不要回写到本目录。
- 本目录属于 staging 豁免区：产物不复制进 `reference/`、`docs/official_guides/`；
  入库命令见 `scripts/forum_kb/README.md` 第 7.1 节。

> **⚠️ 本目录是整条论坛语料链路的唯一不可再生环节。**
> `posts/`、`qa/`、`lancedb_data/` 都能从这里的 JSON 重算出来；这里丢了，下游全部无法重建。
> 换设备 / 备份时优先保住本目录，血缘与重建顺序见
> [`scripts/forum_kb/README.md` §8.1 / §8.2](../../../scripts/forum_kb/README.md)。

当前已入库的两份快照（按时间顺序，脚本按 id 去重，可增量叠加）：

| 快照 | 作用 | 累计帖子 |
| --- | --- | --- |
| `WQP_CommunityState_20261201_131249.json` | 首批全量导出 | 10,905 篇落盘 |
| `WQP_CommunityState_20261203_164815.json` | 增量补齐 | 11,131 篇（现索引口径） |

- 运行示例（仓库根目录、`brain-learn` 环境）：

```powershell
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py --input "staging\forum_import\raw\WQP_CommunityState_<时间戳>.json"
```
