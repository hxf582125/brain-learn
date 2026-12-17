# forum_kb —— WQB 本地知识库（设计机制 + 操作手册）

把 `reference/forum` 的 Top100 论坛帖 + `docs/official_guides` 官方准则 + 管理员原创帖，
整理成 **LLM 原子化 QA → BGE 向量 → LanceDB 混合检索 → FastMCP 双工具** 的本地知识库，
供 Agent 在改因子表达式前查官方红线、排障时查社区经验。

本文件是知识库唯一文档：既讲定位、设计机制与已知坑，也列命令、参数、先后依赖与排障清单。
Docker 部署细节另见 [../../deploy/README.md](../../deploy/README.md)。

- 所有命令在项目根目录 `D:\code\brain-learn` 下、激活 conda 环境 `brain-learn` 后执行（PowerShell）。
- 索引 / QA / 模型等运行期产物都在 `data/forum_kb/`（已 gitignore，不入库）。

```
reference/forum/top100_2026Q4/*.md ──atomize.py──▶ data/forum_kb/qa/{post_id}.qa.md ─┐
docs/official_guides/*.md ─┐                                                          ├─build_index.py──▶ LanceDB
reference/forum/admin_posts/*.md ─ingest_official.py──▶ data/forum_kb/official/*.jsonl ─┘   (wqb_official_guides
                                                                                             /wqb_forum_experiences)
                                                                                                   │
                                                                                          server.py (FastMCP stdio)
```

---

## 1. 前置（一次性）

### 1.1 环境与依赖

```powershell
conda create -n brain-learn python=3.12 -y
conda activate brain-learn
cd D:\code\brain-learn

# torch 必须走 CPU index（实测 2.12.0+cpu）
pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
# 其余知识库依赖（st 6.3.0 / transformers 5.24.1 / lancedb 0.41.0，版本已钉）
pip install -r scripts/forum_kb/requirements.txt
```

> 这是所有本地脚本（切块 / 原子化 / 建库 / 验收）的共同前提；不装依赖后面命令无法运行。

### 1.2 LLM 网关配置（仅论坛 QA 原子化需要；官方切块 / 建库 / 服务都不需要）

复制模板并填写三个值（`.env` 已被 gitignore 排除，勿提交）：

```powershell
Copy-Item .env.example .env
```

```ini
WQB_KB_LLM_BASE_URL=http://localhost:8317/v1
WQB_KB_LLM_API_KEY=hxf-wmdsjhjc
WQB_KB_LLM_MODEL=deepseek-v4.1-flash
```

| 变量（`.env` / 环境变量） | 说明 |
| --- | --- |
| `WQB_KB_LLM_BASE_URL` | OpenAI 兼容地址，到 `/v1` 层 |
| `WQB_KB_LLM_API_KEY` | 鉴权 key，本地无鉴权可留空 |
| `WQB_KB_LLM_MODEL` | 模型名 |

> 缺 `WQB_KB_LLM_BASE_URL` 或 `WQB_KB_LLM_MODEL` 时，原子化返回 `llm_error: 未配置 ...`，不会盲目连默认地址。
> 官方切块、`build_index.py`、`server.py` 都不读这三个值，没有网关也能跑。
> 代码内不写死任何地址 / 密钥 / 模型；同名环境变量优先级高于 `.env`。

### 1.3 产物与语料目录对照

| 角色 | 路径 | 由谁生成 / 消费 |
| --- | --- | --- |
| 官方准则原文 | `docs/official_guides/*.md` | 手动放入；`ingest_official.py` 读取 |
| 管理员原创帖原文 | `reference/forum/admin_posts/**/*.md` | 手动放入；`ingest_official.py` 读取 |
| 论坛精华帖原文 | `reference/forum/top100_2026Q4/*.md` | 手动放入；`ingest_forum.py` / `atomize.py` 读取 |
| 官方切块产物 | `data/forum_kb/official/chunks.jsonl` | `ingest_official.py` 生成；`build_index.py` 读取 |
| 论坛 QA 产物 | `data/forum_kb/qa/{post_id}.qa.md` | `ingest_forum.py` / `atomize.py` 生成；`build_index.py` 读取 |
| 原子化断点状态 | `data/forum_kb/ingest_state.json` | `ingest_forum.py` 读写，支持续跑 |
| 向量库 | `data/forum_kb/lancedb_data/` | **仅** `build_index.py` 写入；`server.py` 读取 |
| 本地嵌入模型 | `data/forum_kb/model/bge-small-zh-v1.5/` | 首次建库后固化，纯离线复用 |

---

## 2. 链路与步骤依赖

### 2.1 步骤依赖表（谁读谁、谁产出谁）

| # | 步骤 | 命令 | 输入 | 产出 | 前置依赖 | 下游衔接 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 官方切块 | `ingest_official.py` | `docs/official_guides`、`admin_posts` 的 md | `chunks.jsonl` | 环境已装；**不需** `.env`/网关/平台凭据 | → 第 4 步 `build_index --only official` |
| 2 | 论坛 QA 原子化 | `ingest_forum.py` / `atomize.py` | `top100_2026Q4` 的 md + `.env` 网关 | `qa/*.qa.md`、`ingest_state.json` | 环境已装 + `.env` 三值 + 网关在线 | → 第 4 步 `build_index --only forum` |
| 3 | 建向量库 | `build_index.py [--only …] [--full]` | `chunks.jsonl`、`qa/*.qa.md`、本地模型 | LanceDB 双表（增量：只重嵌变更行） | **对应上游产物已生成**；唯一写库步骤 | 检索端按 `index_meta.json` 自动重载（见 5.1） |
| 4 | 重启容器（可选） | `docker restart brain-kb-mcp` | — | 清空进程内表缓存 | 仅**改 `server.py` 代码**后需要；表更新已自动检测 | 代码变更才需重启 |
| 5 | 验收 | `verify_mcp.py` | 本地 LanceDB 表 | 验收结果 | 表已建；stdio 形态不需要容器 | 排查 / 确认命中 |
| 6 | 常驻服务 | `docker compose … up -d --build` | 本地 `data/` 索引 | `localhost:8877/mcp` | **索引已在本地建好** | 客户端 HTTP 接入 |

> 关键边界：**切块脚本和原子化脚本都不碰向量库，`build_index.py` 是唯一写 LanceDB 的步骤。**
> 只跑 `ingest_official` 或 `ingest_forum` 而不跑 `build_index`，检索端什么都查不到。

### 2.2 从零开始的完整顺序（首次搭建）

```powershell
# 1) 环境与依赖（1.1）
conda activate brain-learn

# 2) 配置 LLM 网关（只有要跑论坛 QA 才必须；纯官方库可跳过）
#    已在 .env 填好三值则无需操作

# 3) 语料落盘到对应目录（手动）：docs/official_guides、admin_posts、top100_2026Q4

# 4) 官方层切块（离线）
python scripts/forum_kb/ingest_official.py

# 5) 论坛 QA 原子化（走本地网关；可先 --limit 3 试点）
python scripts/forum_kb/ingest_forum.py --workers 3 --retries 1 --timeout 180

# 6) 建双表（嵌入 + 混合检索）
python scripts/forum_kb/build_index.py

# 7) 起常驻服务（首次 / 镜像变更用 --build）
docker compose -f deploy/docker-compose.yml up -d --build

# 8) 验收
python scripts/forum_kb/verify_mcp.py
```

---

## 3. 官方层切块（离线，不调 LLM）

把 `docs/official_guides` 与 `reference/forum/admin_posts` 的 Markdown 切成带溯源头的块，
写入 `data/forum_kb/official/chunks.jsonl`。

```powershell
python scripts/forum_kb/ingest_official.py
# 额外目录（如 staging 帮助文章）：可重复指定 --extra-dir，按官方文档切块
python scripts/forum_kb/ingest_official.py --extra-dir staging/forum_import/articles
```

- **输入**：`docs/official_guides/*.md`、`reference/forum/admin_posts/**/*.md`、`--extra-dir` 指定的目录。
- **产出**：`data/forum_kb/official/chunks.jsonl`。
- **不读**：`qa/` 目录、LanceDB；**不需要** `.env`、LLM 网关、平台凭据。

规则（代码保护型切块，详见 `kb_common.py`）：

- 优先在二 / 三级标题处切；围栏代码块与连续缩进代码簇内不打散，行是最小单位，不劈进行内；`\xa0` 缩进归一为空格。
- 管理员帖**单帖最多取 10 块**；**单篇 >300KB 整帖跳过**（合辑 / 日记季帖），避免稀释官方层精度。
- 运行结束打印各来源块数与总 rows；以实际输出为准。

> **⚠️ 下游衔接（缺一不可）**：本步骤只写 `chunks.jsonl`，**不会自动建向量表**。
> 切块完成后必须接第 5 节建官方表（增量更新，server 自动重载，无需重启）：
>
> ```powershell
> python scripts/forum_kb/build_index.py --only official
> ```

---

## 4. 论坛帖 QA 原子化（走本地 LLM 网关）

把长帖整理成「痛点 Q + 答案 A」原子对。LLM 走本地 OpenAI 兼容网关（官方
`openai` SDK 调 `chat.completions`），不依赖任何本地 CLI。

### 4.1 单篇

```powershell
python scripts/forum_kb/atomize.py <md_path> <post_id> --out data/forum_kb/qa/<post_id>.qa.md
```

可选参数：`--model <模型名>`（默认读 `.env` 的 `WQB_KB_LLM_MODEL`）、`--retries 2`、`--timeout 600`。

### 4.2 批量（默认目录 `reference/forum/top100_2026Q4`）

```powershell
# 先小批量试点（低并发），看 QA 格式/速度后再放量
python scripts/forum_kb/ingest_forum.py --workers 2 --limit 3 --retries 1 --timeout 180

# 放量（并发按本机内存调，建议 2~4）
python scripts/forum_kb/ingest_forum.py --workers 3 --retries 1 --timeout 180
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--posts-dir` | `reference/forum/top100_2026Q4` | 待原子化的 md 目录 |
| `--out-dir` | `data/forum_kb/qa` | QA 输出目录 |
| `--workers` | `4` | 并发线程，本地网关勿开高 |
| `--limit` | 不限 | 只处理前 N 篇（试点用） |
| `--model` | `.env` 模型 | 覆盖默认模型 |
| `--retries` | `1` | 单篇重试次数 |
| `--timeout` | `600` | 单次调用超时秒数 |

- **输入**：`top100_2026Q4/*.md` + `.env` 里的网关三值。
- **产出**：`data/forum_kb/qa/{post_id}.qa.md`；状态写 `ingest_state.json`。
- **不读**：`chunks.jsonl`、LanceDB；本步骤不建任何向量表。

机制要点：

- 输出格式对齐检索端：`posts/{id} 标题/作者/点赞` 头 + 成对 `Q:`/`A:`（BM25 词法 + 向量双通道）。
- **长帖切段**：超过 `MAX_INPUT_CHARS=18_000` 的帖子按段落切段分别原子化，再按 Q 文本去重合并（上限 30 对 / 篇），控制单次生成长度与延迟。
- **断点续跑**：已存在且 `validate_qa_text` 校验通过的 QA 自动跳过；失败记进 `ingest_state.json`。
- **日志双写**：终端照常实时输出，同时自动落盘到 `logs/ingest_forum_<时间戳>.log`，无需手动重定向；逐篇 `[ok]/[fail]/[retry]` 都在日志里。`ingest_official.py` 同理写 `logs/ingest_official_<时间戳>.log`。

> 本机曾被长任务压崩过：放量前务必先跑 `--limit 3` 试点，观察内存与单篇耗时，不要一上来全量高并发。

> **⚠️ 下游衔接（缺一不可）**：`ingest_forum.py` / `atomize.py` 只落盘 QA 文本，**不会自动建向量表**。
> QA 生成后必须接第 5 节建论坛表（增量更新，server 自动重载，无需重启），否则检索端查不到：
>
> ```powershell
> python scripts/forum_kb/build_index.py --only forum
> ```

---

## 5. 建向量索引（BGE 嵌入 + LanceDB 混合检索）

**这是唯一写 LanceDB 的步骤**；它读上游产物，不重新切块、不调 LLM 生成 QA。

```powershell
# 增量：官方表 + 论坛表一起更新（只重嵌变更行），并跑混合检索自检
python scripts/forum_kb/build_index.py

# 只更新官方表（对应 chunks.jsonl 有更新后）
python scripts/forum_kb/build_index.py --only official

# 只更新论坛表（对应 qa/*.qa.md 有新增/更新后）
python scripts/forum_kb/build_index.py --only forum

# 强制全量重嵌（忽略 content_hash 增量）
python scripts/forum_kb/build_index.py --full
```

- **输入**：`chunks.jsonl`（官方表）、`qa/*.qa.md`（论坛表）、本地 BGE 模型。
- **产出**：`data/forum_kb/lancedb_data/` 下 `wqb_official_guides` / `wqb_forum_experiences` 两表。
- **`--only` 语义**：`official` 只更新官方表、不动论坛表；`forum` 反之；不带参数双表更新。
- **增量语义**：表内每行带 `content_hash`（`doc_id/post_id/kind/title/source/text` 指纹）。重建时对比旧表 hash：
  未变行复用旧向量（不重嵌）、新增/变更行只重嵌该行、上游已消失的行从表中删除（`merge_insert` + `delete`），最后重建 FTS 索引。
  无变化时直接跳过（0 嵌入）。旧表没有 `content_hash` 列（增量改造前建的）或显式 `--full` 时退化为全量重建，完成一次性迁移。
- 嵌入：`BAAI/bge-small-zh-v1.5`（512 维，CPU；首次经 `HF_ENDPOINT=https://hf-mirror.com` 下载权重并固化到本地模型目录，之后纯离线）。
- 字段：`doc_id/post_id/kind/title/source/text/content_hash/vector`。
- 无数据的表会 drop 陈旧表，避免旧索引被误召回。

> **前置提醒**：若某张表的上游产物还没生成（没跑 `ingest_official` / `ingest_forum`），
> 对应表会是空表或被清掉；先补上游切块 / 原子化，再重建该表。

### 5.1 表缓存自动失效（index_meta 签名）

`server.py` 的 `get_tables()` 缓存表句柄，但会按 `index_meta.json` 的签名（`built_at` + 文件 mtime_ns）检测变化：
**本地重建 / 增量更新索引后，下次工具调用自动重载新表，无需重启容器**。文件缺失时按哨兵处理——
先起服务、后建索引（meta 从无到有）也能触发重载。

> **改 `server.py` 代码仍须重启容器**：容器里的 Python 进程在启动时就把模块导入内存了，
> 不会热加载磁盘上的新文件——`docker ps` 显示 `Up 6 days` 就意味着它跑的是 6 天前的代码。
> 走 stdio 形态（本地 IDE 直接拉起 `python server.py`）每次会话都是新进程，不受影响。

---

## 6. MCP 服务（server.py）

两个工具：

| 工具 | 定位 | 机制 |
| --- | --- | --- |
| `search_wqb_official_guidelines(query, top_k=15)` | 最高优先级：官方红线 / 参数准则 | 先按 `kind='official_doc'` 检索官方准则，再补管理员帖；**配额制合并：官方 `ceil(2/3)`、管理员补足剩余，任一侧不足由另一侧回填**，官方块始终排在前面；返回注入当日日期 |
| `search_wqb_forum_experience(query, top_k=10)` | 次高优先级：社区经验 | 候选池 `max(top_k*3,30)` 按帖子 ID 去重 → 前 `min(7, top_k)` 篇核心命中 + 其余按 **query 稳定种子**采样（`WQB_KB_FORUM_RANDOM=0` 关闭，改取排序靠前候选）→ 每篇**先出【检索片段】**（命中的 QA，必然相关）**再出【文章正文内容】**（`reference/forum` 或 staging 快照原文，按 `WQB_KB_ORIGINAL_CHARS` 截断，默认 6000 字符） |

> 四条不变量（改代码时勿破）：
> 1. **官方块恒排管理员帖之前**，但管理员帖必须拿到保底席位——旧实现按 `kind` 稳定排序后 `[:top_k]` 截断，官方块填满名额导致管理员帖 100% 被切掉。
> 2. **返回内容不得少于已检索到的内容**——`find_original_md` 按目录索引同时扫 `reference/forum` 与 `staging/forum_import/posts/regular`（全量 11,409 篇原文均可反查，见 8.1）；原文确实缺失（如 staging 未渲染）时必须回退到 chunk 里的 QA 片段。
> 3. **`top_k` 必须被遵守**——核心命中数取 `min(7, top_k)`；旧实现 core 恒为 7，`top_k=3` 也会返回 7 篇。
> 4. **命中片段排在原文之前**——原文 55.6% 超过 6000 字符会被截断（见 12.1），只给原文前缀等于赌"答案在前面"；片段是唯一保证与 query 相关的部分。
>
> `_hybrid` 的 hybrid→纯向量降级会写 stderr（`[wqb-kb]` 前缀）；容器里 `docker compose logs -f` 可见，不再是静默降级。
>
> 补充采样用 md5 前 8 字节做种子（不能用内置 `hash()`：str 哈希受 `PYTHONHASHSEED` 影响，进程重启即变），
> 保证同一 query 结果稳定、可复现、可做 A/B。`WQB_KB_FORUM_RANDOM=0` 时改为取排序靠前的候选。

### 6.1 两种传输形态

- **stdio（默认，本地 IDE / Agent 子进程）**：`python scripts/forum_kb/server.py`，由 MCP 客户端拉起。
- **Streamable HTTP（Docker 常驻，Agent 经 URL 接入）**：环境变量 `MCP_TRANSPORT=streamable-http`、`MCP_HOST=0.0.0.0`、`MCP_PORT=8000`、`MCP_STREAMABLE_HTTP_PATH=/mcp`；容器部署见 [deploy/README.md](../../deploy/README.md)。

stdio 挂载示例（`antigravity.json` / `claude_desktop_config.json`，路径按本机实际改）：

```json
{"mcpServers": {"wqb-knowledge-base": {
  "command": "python",
  "args": ["D:/code/brain-learn/scripts/forum_kb/server.py"],
  "env": {"PYTHONUNBUFFERED": "1"}}}}
```

HTTP 客户端条目：

```json
{"mcpServers": {"brain-kb": {"type": "http", "url": "http://localhost:8877/mcp"}}}
```

### 6.2 Docker 常驻命令

```powershell
# 构建并启动（首次 / 依赖或镜像变更后）
docker compose -f deploy/docker-compose.yml up -d --build

# 看实时日志
docker compose -f deploy/docker-compose.yml logs -f brain-kb-mcp

# 停止 / 重启
docker compose -f deploy/docker-compose.yml stop
docker compose -f deploy/docker-compose.yml restart
```

- **前置**：本地 `data/forum_kb/lancedb_data/` 索引已建好；容器挂载项目根，只负责常驻检索，**不在容器内跑建库 / 原子化**。
- 端口：宿主机 `8877` → 容器 `8000`；`8876` 已被现有 `brain_docker` 占用，勿复用。
- 重启策略 `unless-stopped`；知识库服务不需要 BRAIN 平台凭据；`Password/` 不挂载进容器。

> **客户端缓存**：WorkBuddy 会把工具列表缓存到 `C:\Users\Administrator\.workbuddy\mcp-tool-list.json`；
> 改完服务端或重启容器后工具列表没刷新时，在连接器面板重连 `brain-kb`，或重启 WorkBuddy；
> 仍旧就删掉该缓存文件让其重建。

### 6.3 本地验收

```powershell
# stdio 端到端验收：握手 + 两个工具 + 原文反查；空表按 SKIP 不判失败
python scripts/forum_kb/verify_mcp.py
```

- **前置**：对应表已在 `lancedb_data/` 建好；stdio 形态直连本地表，不依赖容器是否启动。
- **HTTP 形态**（容器已起时）：`http://localhost:8877/mcp` 走 MCP `initialize` → `tools/list` → `call_tool` 实测命中。
- 验收不过先查第 9 节排障；表不存在就回到第 3 / 4 / 5 节补上游并重建。

---

## 7. 增量补充知识库（按语料来源对号入座）

每一行都是完整闭环：**上游产物 → 建对应表**（`build_index.py` 增量更新后 server 按 `index_meta.json` 自动重载，无需重启容器）。

| 新增 / 更新了什么 | 依次执行 |
| --- | --- |
| 新官方指南 md（`docs/official_guides/`） | 放 md → `ingest_official.py` → `build_index.py --only official` |
| 新管理员帖 md（`reference/forum/admin_posts/`） | 放 md → `ingest_official.py` → `build_index.py --only official` |
| 新论坛精华帖 md（`reference/forum/top100_2026Q4/`） | 放 md → `ingest_forum.py`（LLM 原子化）→ `build_index.py --only forum` |
| WebDataScope 导出快照（`staging/forum_import/`） | 见 7.1：文章离线切块 + 帖子 QA 原子化，两条上游都跑完再统一建库 |
| 官方 + 论坛都有更新 | `ingest_official.py` → `ingest_forum.py` → `build_index.py`（双表增量） |

> 只补了论坛 QA 就不要更新官方表（用 `--only forum`），反之亦然；增量建库只重嵌变更行，未变行复用旧向量，无变化时零嵌入直接跳过。

### 7.1 WebDataScope 导出快照入库（staging，不手工搬目录）

插件导出的 JSON 经 `scripts/forum_crawl/import_webdatascope.py` 渲染后落在
`staging/forum_import/`（转换用法与产物口径见 `../forum_crawl/README.md`）。入库脚本直接读
staging 目录，不复制进 `reference/` 或 `docs/official_guides/`。两条上游都跑完，再统一建库：

```powershell
# 1) 文章离线切块（不调网关）
python scripts/forum_kb/ingest_official.py --extra-dir staging/forum_import/articles

# 2) 帖子 QA 原子化（网关在线；断点续跑，重复执行自动跳过已完成 QA）
#    放量前可先加 --limit 3 --workers 2 试点，看 QA 格式、单篇耗时与内存
python scripts/forum_kb/ingest_forum.py --posts-dir staging/forum_import/posts/regular --workers 3 --retries 1 --timeout 180

# 3) 双表增量更新（只重嵌变更行）
python scripts/forum_kb/build_index.py

# 4) 端到端验收（表更新已自动重载，无需重启容器；改过 server.py 代码才需 docker restart）
python scripts/forum_kb/verify_mcp.py
```

进度自查：

```powershell
(Get-ChildItem data\forum_kb\qa -File).Count                      # 已生成 QA 数
(Get-Content data\forum_kb\official\chunks.jsonl | Measure-Object).Count  # 官方切块数
```

顺序不可颠倒：先切块 / 原子化 → `build_index` 建表 → `verify_mcp` 验收（server 自动重载新表）。
建库读取当前 `qa/*.qa.md`，建议等帖子原子化全部结束再建，避免论坛表长时间残缺（增量模式下补齐后再跑一次只会重嵌新增部分）。

> 只有当你想分通道提前用起来（比如文章先进库先查着，帖子慢慢跑），才用
> `--only official` / `--only forum` 分开建。

---

## 8. 数据源与覆盖边界（现状对账）

语料不是论坛全站快照，来自三位管理员关系圈的历史抓取：

- 清单 `reference/forum/audit/标题筛选与来源清单.json`：共 **2598** 条候选，标题筛选 `selected=true` **411** 条。
- 实际落盘正文 **518** 篇：管理员自发 `admin_posts` **254** + top100 榜单 **264**。
- **标题过关但正文缺失 339 篇**：L2 引用关联帖 244 + 管理员回复帖 95；清单里有 post_id / 分类 / sha256，但 `reference/` 下无对应 md。
- 爬取入口 `scripts/forum_crawl/run_admin_crawl.py` 复用外部 skill `D:\code\Skills\wq_download_user_skills`；
  **该外部目录当前已不存在、仓库内无副本，入口暂不可运行**。要补抓这 339 篇或扩到全站，需先恢复 / 重写爬虫并配平台凭据，不在本知识库入库链路内。

> 上面这几条是 **`reference/` 受控语料**的账（518 篇，全部入库 git）。
> 检索索引实际覆盖 **11,409 篇**，多出来的部分来自 staging 插件快照，见 8.1。

### 8.1 全量语料血缘：11,409 篇是怎么来的

两条互不相交的链路，最终汇进同一个 LanceDB：

```
【论坛链路】staging（不入库，可重跑）
  插件导出 WQP_CommunityState_<时间戳>.json        ← 唯一真源头，见 8.2
    └─ import_webdatascope.py ─▶ staging/forum_import/posts/regular/*.md   11,145 篇
         └─ ingest_forum.py（LLM 原子化，需网关）─▶ data/forum_kb/qa/*.qa.md
              └─ build_index.py --only forum ─▶ 表 wqb_forum_experiences

【官方链路】reference / docs（入库，git clone 即有）
  docs/official_guides/*.md（12 篇）
  reference/forum/admin_posts/**/*.md（254 篇）
  staging/forum_import/articles/*.md（468 篇，经 --extra-dir 按官方文档切块）
    └─ ingest_official.py（纯离线切块）─▶ data/forum_kb/official/chunks.jsonl
         └─ build_index.py --only official ─▶ 表 wqb_official_guides
```

对账（实测，2026-12-17）：

| 口径 | 数量 | 说明 |
| --- | --- | --- |
| QA 文件总数 | 11,409 篇 | `ls data/forum_kb/qa \| wc -l` |
| = staging 帖子 + top100 榜单 | 11,145 + 264 | 两者相加恰好等于总数，post_id 互斥（import 跳过已在 reference 的条目） |
| QA 原子对 | 118,877 对 | 均 10.4 / 篇，中位 10，上限 30 |
| 官方切块 | 2,529 块 | `official_doc` 784 + `admin_post` 1,745 |
| **可反查原文的帖子** | **11,409 篇（100%）** | `find_original_md` 扫 `reference/forum` + `staging/forum_import/posts/regular`：top100 264 篇 + staging 11,145 篇 |

`264 + 11,145 = 11,409`，即论坛表每篇帖子都能反查到原文（旧实现只扫 `reference/forum` 两个目录，
反查率仅 2.32%，97.7% 的帖子退化成只有 QA 片段）。原文反查失败时仍回退到 QA 片段（见第 6 节不变量 2），
不会退化成只剩标题。staging 目录被 gitignore，换设备未重跑 staging 时自动回落为仅 reference 可反查。

> 批次来源：`20261201` 快照落盘 10,905 篇（实测见
> [`scripts/forum_crawl/README.md` §2.1](../forum_crawl/README.md)），`20261203` 快照增量补齐至 11,131 篇，
> `20261210` 快照补齐至 11,145 篇。

### 8.2 换设备从零重建：哪些要自带、哪些能重跑

`data/` 与 `staging/forum_import/{posts,articles,raw}` 全部被 gitignore。
下表按"新设备上要做什么"排，**从上到下依次是丢失代价从高到低**：

| 内容 | 位置 | 在 git | 换设备怎么恢复 |
| --- | --- | --- | --- |
| 原始 JSON 快照 | `staging/forum_import/raw/*.json` | ❌ | **必须自带**：插件重新导出，或从旧机器拷。**丢了整条论坛链路都重建不出来** |
| 帖子 Markdown | `staging/forum_import/posts/regular/` | ❌ | `import_webdatascope.py` 重跑（依赖上一行） |
| QA 原子化 | `data/forum_kb/qa/` | ❌ | `ingest_forum.py` 重跑（依赖上一行 + LLM 网关） |
| 向量索引 | `data/forum_kb/lancedb_data/` | ❌ | `build_index.py` 重跑（依赖上两行） |
| 本地嵌入模型 | `data/forum_kb/model/` | ❌ | 首次建库自动下载（HF 镜像），无需自带 |
| 官方准则 / 管理员帖 / 榜单 | `docs/official_guides/`、`reference/forum/` | ✅ | `git clone` 即有 |

**结论：备份的第一优先级是 `staging/forum_import/raw/` 这一个目录，不是 `data/`。**
`data/` 里的一切都能从它重算；它本身没有上游可退。

新设备完整顺序（每步都可单独重跑，幂等）：

```powershell
# 0) 环境（见 1.1）+ 网关三值（见 1.2）
conda activate brain-learn

# 1) 把 raw/*.json 拷进来，渲染 Markdown（~11,131 篇）
python scripts/forum_crawl/import_webdatascope.py --input staging/forum_import/raw/WQP_CommunityState_<时间戳>.json

# 2) 官方层切块（离线，含 staging 帮助文章）
python scripts/forum_kb/ingest_official.py --extra-dir staging/forum_import/articles

# 3) 论坛 QA 原子化（需网关；断点续跑，先 --limit 3 试点）
python scripts/forum_kb/ingest_forum.py --posts-dir staging/forum_import/posts/regular --workers 3 --retries 1 --timeout 180

# 4) 建双表 + 起服务
python scripts/forum_kb/build_index.py
docker compose -f deploy/docker-compose.yml up -d --build
python scripts/forum_kb/verify_mcp.py
```

> 多个快照按时间顺序逐个 `import_webdatascope.py` 即可，脚本默认按 id 去重，不加 `--force` 不会覆盖已有条目。

---

## 9. 排障速查

| 现象 | 处理 |
| --- | --- |
| 工具返回“官方表 / 论坛表不存在” | 先确认上游产物已生成（`chunks.jsonl` / `qa/*.qa.md`）→ 跑对应 `build_index.py`；表更新后 server 按 `index_meta.json` 自动重载，仍报错再 `docker restart brain-kb-mcp` |
| 建了表但检索不到新内容 | 先确认 `index_meta.json` 的 `built_at` 已更新（build_index 每次都会重写）→ 若仍旧数据，`docker restart brain-kb-mcp` 清表缓存 |
| 原子化报 `llm_error: 未配置 ...` | 检查项目根 `.env` 三值是否非空；确认本地网关 `http://localhost:8317/v1` 在线 |
| 中文查询 BM25 零命中 | 已用 ngram(2,3) 字符级索引；重建后仍零命中，确认 FTS 索引创建成功（日志有 `WARN FTS unavailable` 则退回纯向量） |
| Windows 本地 stdio 握手超时 / 卡死 | 属已知扩展 DLL 懒加载死锁；保持默认预导入（`WQB_KB_PRELOAD=1`），Linux 容器可 `WQB_KB_PRELOAD=0` |
| 客户端看不到新工具 | 重连该 MCP 连接器 / 重启客户端；WorkBuddy 删 `mcp-tool-list.json` 缓存重建 |
| 批量原子化积压 / 失败 | 查 `ingest_state.json`；降 `--workers`、提高 `--timeout`，续跑会自动跳过已完成篇 |

---

## 10. 三个实证坑（都已在代码里绕开）

1. **LanceDB 0.41 API**：`db.table_names()` → `db.list_tables()`；hybrid 检索必须
   `table.search(query_type="hybrid").text(q).vector(qv)`（勿传位置参数）；FTS 用
   `create_index("text", config=FTS(...))`，`create_fts_index` 已弃用。
2. **中文 BM25 零命中**：LanceDB 默认 `simple` 分词器把整句中文当一个 token，中文查询 FTS 直接 0 结果。
   改 `FTS(base_tokenizer="ngram", ngram_min_length=2, ngram_max_length=3)` 后中文可召回；`jieba`/`ngram`
   传 `tokenizer_name=` 会报 `Invalid tokenizer name`，必须走 `FTS(base_tokenizer=...)`。
3. **Windows MCP 懒加载死锁（本机实测）**：进入 anyio 事件循环后，工具线程 / 预热线程再 `import numpy/scipy/torch`
   会永久卡在扩展 DLL 加载（faulthandler 栈停在 `importlib create_module`，>300s 无返回）。
   Windows 上因此在**进入事件循环前**预导入 `numpy/scipy.sklearn/torch/sentence-transformers/lancedb`
   （冷启动 ≈13s），模型权重与建表仍保持懒加载；Linux/macOS 可 `WQB_KB_PRELOAD=0` 恢复纯懒加载（原帖环境即如此）。

---

## 11. 测试

```powershell
python -m pytest scripts/forum_kb/tests -q
```

覆盖：切块（围栏 / 缩进代码保护、碎片合并）、QA 校验、批量计划、LLM openai 通道与配置校验、MCP 装配、AST 懒加载红线。测试独立运行，不依赖索引、网关或容器。

---

## 12. 检索质量评测（`eval_retrieval.py`）

没有基线就无法判断改动是改善还是恶化。本脚本算 **帖级** Recall@k 与 MRR@10——
粒度是 `post_id` 而不是 chunk，因为工具最终返回的是整篇原文/片段。

```powershell
# 1) 生成评测集（纯离线，从 qa/*.qa.md 抽样取首条 Q）
python scripts/forum_kb/eval_retrieval.py --build --n 80

# 2) 跑 verbatim 基线
python scripts/forum_kb/eval_retrieval.py --verbose

# 3) 用网关改写成真实提问版本（并发受网关限制，80 条约 13 分钟）
python scripts/forum_kb/eval_retrieval.py --paraphrase --workers 4
python scripts/forum_kb/eval_retrieval.py --set para --verbose
```

两套集的定位不同，不能混着看：

| 集 | 来源 | 用途 |
| --- | --- | --- |
| `verbatim`（`eval_set.jsonl`） | 直接取 QA 块的 `Q:` 文本 | **上界基线**：query 与索引同源，只适合抓回归（索引/FTS 坏掉会立刻掉分） |
| `paraphrase`（`eval_set_para.jsonl`） | 网关改写，保留术语、改变措辞 | **真实估计**：Agent 不会照抄原文，这套才反映改写鲁棒性 |

产物都在 `data/forum_kb/`（gitignore），可随时重建。

### 12.1 基线记录（2026-12-09）

| 集 | 条数 | R@1 | R@3 | R@5 | R@10 | MRR@10 |
| --- | --- | --- | --- | --- | --- | --- |
| `verbatim` | 80 | 0.938 | 0.988 | 0.988 | **1.000** | 0.960 |
| `paraphrase` | 78 | 0.923 | 0.949 | 0.974 | **0.974** | 0.940 |

未进候选池 0 条；金标排到 30 名之后的 0 条。仅 2 条 paraphrase 落在第 17、18 名。

**三条结论：**

1. **混合检索对改写不敏感**：改写成真实提问后 R@10 只掉 2.6 个点，鲁棒性够用。
2. **cross-encoder 精排不值得做**——帖级召回已饱和，精排最多修 2/78 条、MRR 抬 0.03，
   代价是新增 ~2GB 模型、每查询数百毫秒、外加一个新的失败模式。**决定放弃精排。**
3. **真正的瓶颈在「返回什么」，不在「找不找得到」**：有原文的 518 篇里
   **55.6%（288 篇）超过 6000 字符**（中位 7295，P90 46408），会被 `MAX_ORIGINAL_CHARS`
   截断；而旧实现返回的是整篇开头、把已检索到的 chunk 丢掉，命中的 QA 片段可能正好
   落在被切掉的后半段。这是**静默失效**——帖子找对了，答案却没给出去。

**已实施**：论坛工具改为「先【检索片段】、后【文章正文内容】」，原文预算可用
`WQB_KB_ORIGINAL_CHARS` 调整（默认 6000）。实测 `top_k=5` 一次调用 9,298 字符，
其中 5 段命中片段 + 1 段原文（仅金标帖有原文）。体积增量主要来自片段，
单篇约 400~600 字符，可接受。

> 注：曾计划测量「命中片段在原文中的字符位置分布」，但 QA 是 LLM 改写的，
> 与原文之间没有偏移映射，该指标不可计算。改为用不变量约束（片段必先出）替代。

> 改动检索链路后请重跑两套集并在此记录，形成可对比的历史。
