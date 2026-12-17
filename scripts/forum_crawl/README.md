# forum_crawl —— 社区帖 / 帮助文章抓取与导入

把浏览器插件导出的 `WQP_CommunityState_<时间戳>.json`（chrome.storage.local 键
`WQP_CommunityState`）离线渲染成与 `reference/forum` 既有语料同格式的 Markdown，
先落 **staging 豁免区**，再由知识库链路消费（入库命令见
[`../forum_kb/README.md`](../forum_kb/README.md) 第 7.1 节）。

- 转换脚本：`import_webdatascope.py`
- 单测：`tests/test_import_webdatascope.py`（26 例全绿；`forum_kb` 既有 25 例回归全绿）
- 依赖：纯标准库（`html.parser`），**不引入** beautifulsoup4 / Playwright / 网络请求 /
  LLM / 向量库；元数据解析复用 `../forum_kb/kb_common.py`。
- ⚠️ `run_admin_crawl.py` 是旧的在线管理员帖爬取入口，依赖本机已缺失的外部 skill
  `D:\code\Skills\wq_download_user_skills`，当前**不可运行**；本目录其余脚本均为纯离线渲染，
  不发起平台网络请求。

## 1. 用法与参数示例

**输入 JSON 放置位置**：插件导出的原始快照统一放 `staging/forum_import/raw/`
（目录内附 `README.md`），不要回写插件目录、不要直接放 `reference/` 或 `docs/`。

在仓库根目录 `D:\code\brain-learn`、conda 环境 `brain-learn` 下执行：

```powershell
# 全量转换（帖子 + 帮助文章），产物落 staging/forum_import/
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py --input "staging\forum_import\raw\WQP_CommunityState_20261201_120000.json"

# 只看帖子计划，不落盘
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py `
  --input "WQP_CommunityState_....json" --only posts --dry-run

# 只导文章、限 50 条、覆盖重写 staging 已有同 id 条目
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py `
  --input "WQP_CommunityState_....json" --only articles --limit 50 --force

# 临时更换输出目录 / 覆盖管理员作者名单（逗号分隔）
conda run -n brain-learn python scripts\forum_crawl\import_webdatascope.py `
  --input "WQP_CommunityState_....json" --out-dir "staging\forum_import" `
  --admin-authors "WL13229,KH94146,OTHERADMIN"
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--input` | 必填 | `WQP_CommunityState_*.json` 路径；兼容外层包 `{"state": {...}}` 的导出 |
| `--out-dir` | `staging/forum_import` | 产物根目录，**不写** `reference/` 或 `docs/official_guides/` |
| `--only` | `all` | `posts` / `articles` / `all` |
| `--limit N` | 不限 | 按处理顺序最多渲染 N 条 |
| `--force` | 关 | 默认对 reference 与 staging 已有同 id 条目跳过；加 `--force` 覆盖重写 |
| `--dry-run` | 关 | 只打印计划、分类与自检结果，不落盘 |
| `--admin-authors` | 脚本顶部 `ADMIN_AUTHORS` | 覆盖管理员作者名单 |

## 2. 产物布局与计数口径

```
staging/forum_import/
├── raw/                                    # 插件导出的原始 JSON（不手工编辑）
├── posts/
│   ├── admin/<作者>/<slug>_<post_id>.md   # 命中管理员名单
│   └── regular/<slug>_<post_id>.md         # 其余普通论坛帖
└── articles/<slug>_<article_id>.md        # 帮助文章
```

日志统计口径：

- **帖子 / 评论 / 文章**：成功渲染落盘的条数；评论数为剔除空正文后保留的楼层数。
- **跳过（空正文 / 无 id）**：主帖正文与评论正文**都**为空、条目缺 id；逐条打印 `kind / id / reason`。
  主帖正文缺失但评论有实质内容的问答帖**不跳过**（答案在评论里），正文段写占位
  `（原帖正文缺失，以下为评论内容）`，评论照常渲染。
- **跳过（已存在）**：reference/forum（top100 平铺 + admin_posts 作者子目录递归）或
  staging 中已存在同 id md，且未加 `--force`。
- **WARN**：单篇 >300KB（管理员帖 ingest 侧超过 300KB 会跳过）；作者字段缺失且无法按
  reference 索引回退的帖子聚合成一条「分类未命中」WARN，计数列出，不归入逐条刷屏。
- **自检失败清单**：头部三行无法被 `kb_common.extract_meta` 解析，或文件名尾部 id 与条目
  id 不一致 / 无法解析；该条目**不落盘**，记入 `failures` 并打印原因。

### 2.1 20261201 批次实测计数（`WQP_CommunityState_20261201_131249.json`，约 216MB）

输入规模：11,521 帖子 / 94,254 评论 / 470 帮助文章。修复分类与去重后实跑结果：

| 口径 | 数量 |
| --- | --- |
| 帖子落盘（`posts/regular/`） | 10,905（含保留评论 72,169 条） |
| 帮助文章落盘（`articles/`） | 468 |
| 跳过（空正文 / 无 id） | 152 |
| 跳过（reference / staging 已存在同 id） | 466 |
| 自检失败 | 0 |
| 落盘产物 >300KB | 0（历史 14 篇超长管理员日记合辑均已在 reference 中，本次被去重跳过） |
| 分类未命中（作者缺失暂归 regular） | 10,905 |

**重要限制**：本批导出在话题列表层未带帖子 `author / authorId / datetime / voteNum`
（详情层字段未抓取），因此全新帖子无法从 JSON 判定是否管理员；脚本仅能用 reference
`admin_posts/<作者>/` 的旧帖 id 索引回退分类（命中即落 `admin/<作者>/`），索引未命中的
帖子全部暂归 `regular`，**归置前必须人工复核**是否存在漏判的管理员帖。评论与文章的
`author` 字段在本批数据里存的是类 id 字符串（如 `1532005543462`），第一版原样保留在
头部，不做反查。

重跑幂等：无外部状态，默认去重，可反复执行；清理旧产物时只删 `staging/forum_import/posts/`
与 `articles/`，`raw/` 原始快照保留不动。

## 3. 与既有语料格式的对齐情况

对齐样板：`reference/forum/top100_2026Q4/*.md` 与 `reference/forum/admin_posts/**/*.md`。

### 3.1 头部三行（`kb_common.extract_meta` 三条正则）

```markdown
# {标题}

- **链接**: {url}
- **作者**: {author}
- **发布时间/热度**: {datetime}, 得票: {voteNum}
```

- `^# (.+)$` → 标题；`**作者**: (.+)` → 作者；`得票: (\d+)` → 得票，三条正则均命中。
- 字段容错：作者缺失填 `Unknown`；时间缺失填 `Unknown Date`；得票缺失填 `0`。
- 文章额外一行 `- **分类路径**: {category} / {section}`，便于归置溯源，不影响上述正则。

### 3.2 文件名与 id 反查（`kb_common.article_id_from_path`）

- 文件名：`{标题清洗 slug}_{条目 id}.md`；slug 保留中英文、数字、空格、`-_[]【】`，
  剔除 Windows 非法字符 `\/:*?"<>|`，标题为空时用 id 兜底。
- 文件名尾部 `_(\d{8,})\.md` 必须与条目 id 一致；自检不通过的条目进失败清单。
- 正文头部链接行保留 `posts/{id}` / `articles/{id}` URL，作为 id 解析兜底。

### 3.3 帖子正文与评论楼层

```markdown
## 帖子正文

{HTML 转 Markdown 正文}

---

## 讨论与评论 ({保留评论条数})

### 评论 #1 (作者: {作者}, 时间: {时间})

{评论正文}

---
```

- 评论按对象遍历顺序编号；每条评论正文后留 `---` 分隔。
- 空正文评论跳过并在日志记录评论 id（及其所属 post id）。
- 主帖正文为空但有有效评论时，`## 帖子正文` 段写占位 `（原帖正文缺失，以下为评论内容）`，
  整帖照常落盘（2026-12-17 起；旧实现正文空即整帖 SKIP，连评论一起丢弃）。

### 3.4 HTML → Markdown 清洗

- 保留：段落、加粗 / 斜体、行内 code、`pre` 代码块（保留围栏，识别 `language-*` 语言标记）、
  链接 `[text](href)`、引用块、有序 / 无序列表、标题层级、基础表格。
- 丢弃：`<script>` / `<style>` / `<noscript>` / `<template>` 子树、空标签、表单控件；
  连续空行压成一个；`\xa0` 归一为空格。
- 链接相对路径补全 `https://support.worldquantbrain.com` 前缀；`http(s) / mailto / # / javascript` 原样保留。
- 图片第一版**只保留外链** `![alt](src)`，不下载图片、不内联 base64（`data:` URI 直接丢弃）。

## 4. 插件 JSON 结构核对结果

以 `D:\code\WebDataScope\src\background\services\supportCommunityService.js` 中
`normalizeCommunityPost / normalizePostComment / normalizeArticle` 为准逐项核对，
**与任务描述一致**，未发现结构性差异：

- `byCommunity[commId].topics[postId]`：帖子字段 `id / url / title / author / authorId /
  datetime / createdAt / updatedAt / voteNum / commentNum / topicId / postContent / status /
  apiUrl / comments{commentId: comment} / lastCrawledAt` 全部按名读取。
- 评论字段 `id / postId / url / author / authorId / commentTimeDatetime / createdAt /
  updatedAt / commentContent / voteNum / apiUrl` 全部按名读取。
- `byCategory[catId].sections[secId].articles[articleId]`：文章字段 `id / url / title /
  author / authorId / datetime / createdAt / updatedAt / sectionId / categoryId / voteNum /
  commentNum / articleContent / apiUrl / lastCrawledAt` 全部按名读取。

两处口径提示（非结构差异）：

1. 插件 `author` 为空时会回退成 `authorId` 字符串；本脚本按任务契约统一兜底为 `Unknown`。
2. 插件 `datetime` 取 `updatedAt || createdAt`；两者皆空时本脚本填 `Unknown Date`。
3. 本批真实导出观测：话题列表层帖子的 `author / authorId / datetime / voteNum` 均为空串
   （详情层未抓取）；评论、文章的 `author` 存 id 字符串。字段读取仍按插件 normalize 契约，
   空值走上述兜底。

## 5. 默认决策（请 owner 复核）

以下三项为任务提示词中的默认值，如与实际口径不符可调整后重跑：

1. **管理员作者名单**：`ADMIN_AUTHORS = {"WL13229", "KH94146"}`。作者命中 →
   `posts/admin/<作者>/`（后续走 `ingest_official.py`，`kind=admin_post`）；作者缺失但 id
   已在 reference `admin_posts/` 子目录中 → 按旧目录名回退到 `admin/<作者>/`；其余 →
   `posts/regular/`（后续走 `ingest_forum.py` LLM 原子化）。可用 `--admin-authors` 覆盖。
2. **帮助文章通道**：全部进 `articles/`，由 `ingest_official.py --extra-dir` 按官方文档切块
   （`kind=official_doc`），**不参与**论坛 QA 原子化；不复制进 `docs/official_guides/`。
3. **图片处理**：第一版只保留外链 `![](src)`，不下载、不本地化；base64 内联图丢弃。

## 6. 红线遵守情况

- 未修改 `D:\code\WebDataScope` 插件任何文件；未删除 / 改写 `reference/`、`reference/forum` 既有 md。
- 新产物只写 staging；不调用任何 BRAIN 平台提交接口；不提交凭据 / `.env`。
- 新模块配有 `tests/` 单测与 AST 解析检查；无本地 Web GUI。
