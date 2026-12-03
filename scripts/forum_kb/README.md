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
| 3 | 建向量库 | `build_index.py [--only …]` | `chunks.jsonl`、`qa/*.qa.md`、本地模型 | LanceDB 双表 | **对应上游产物已生成**；唯一写库步骤 | → 第 5 步重启容器清缓存 |
| 4 | 重启容器 | `docker restart brain-kb-mcp` | — | 清空进程内表缓存 | 第 3 步已跑 | 检索端才能看到新表 |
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
> 切块完成后必须接第 5 节建官方表，再重启容器：
>
> ```powershell
> python scripts/forum_kb/build_index.py --only official
> docker restart brain-kb-mcp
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
> QA 生成后必须接第 5 节建论坛表，再重启容器，否则检索端查不到：
>
> ```powershell
> python scripts/forum_kb/build_index.py --only forum
> docker restart brain-kb-mcp
> ```

---

## 5. 建向量索引（BGE 嵌入 + LanceDB 混合检索）

**这是唯一写 LanceDB 的步骤**；它读上游产物，不重新切块、不调 LLM 生成 QA。

```powershell
# 全量：官方表 + 论坛表一起重建，并跑混合检索自检
python scripts/forum_kb/build_index.py

# 只重建官方表（对应 chunks.jsonl 有更新后）
python scripts/forum_kb/build_index.py --only official

# 只重建论坛表（对应 qa/*.qa.md 有新增/更新后）
python scripts/forum_kb/build_index.py --only forum
```

- **输入**：`chunks.jsonl`（官方表）、`qa/*.qa.md`（论坛表）、本地 BGE 模型。
- **产出**：`data/forum_kb/lancedb_data/` 下 `wqb_official_guides` / `wqb_forum_experiences` 两表。
- **`--only` 语义**：`official` 只重建官方表、不动论坛表；`forum` 反之；不带参数双表全量重建。
- 嵌入：`BAAI/bge-small-zh-v1.5`（512 维，CPU；首次经 `HF_ENDPOINT=https://hf-mirror.com` 下载权重并固化到本地模型目录，之后纯离线）。
- 字段：`doc_id/post_id/kind/title/source/text/vector`。
- 无数据的表会 drop 陈旧表，避免旧索引被误召回。

> **前置提醒**：若某张表的上游产物还没生成（没跑 `ingest_official` / `ingest_forum`），
> 对应表会是空表或被清掉；先补上游切块 / 原子化，再重建该表。

### 5.1 建库后必须重启容器（表缓存坑）

`server.py` 进程内有表缓存：**本地重建、清空或删过表之后，必须重启容器**，否则旧缓存会让表误报“不存在”。

```powershell
docker restart brain-kb-mcp
```

> 只改了 `server.py` 代码、没动表数据时，重启容器同样生效；但单纯重建表而不重启，新表不会被加载。

---

## 6. MCP 服务（server.py）

两个工具：

| 工具 | 定位 | 机制 |
| --- | --- | --- |
| `search_wqb_official_guidelines(query, top_k=15)` | 最高优先级：官方红线 / 参数准则 | 先按 `kind='official_doc'` 检索官方准则，再补管理员帖；官方块始终排在前面；返回注入当日日期 |
| `search_wqb_forum_experience(query, top_k=10)` | 次高优先级：社区经验 | 候选池 `max(top_k*3,30)` 按帖子 ID 去重 → 前 7 篇核心命中 + 其余随机采样 → 按 ID 回读 `reference/forum` 完整原文（6000 字符上限） |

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

每一行都是完整闭环：**上游产物 → 建对应表 → 重启容器**，顺序不可颠倒。

| 新增 / 更新了什么 | 依次执行 |
| --- | --- |
| 新官方指南 md（`docs/official_guides/`） | 放 md → `ingest_official.py` → `build_index.py --only official` → `docker restart brain-kb-mcp` |
| 新管理员帖 md（`reference/forum/admin_posts/`） | 放 md → `ingest_official.py` → `build_index.py --only official` → `docker restart brain-kb-mcp` |
| 新论坛精华帖 md（`reference/forum/top100_2026Q4/`） | 放 md → `ingest_forum.py`（LLM 原子化）→ `build_index.py --only forum` → `docker restart brain-kb-mcp` |
| WebDataScope 导出快照（`staging/forum_import/`） | 见 7.1：文章离线切块 + 帖子 QA 原子化，两条上游都跑完再统一建库 |
| 官方 + 论坛都有更新 | `ingest_official.py` → `ingest_forum.py` → `build_index.py`（全量）→ `docker restart brain-kb-mcp` |

> 只补了论坛 QA 就不要重建官方表（用 `--only forum`），反之亦然；全量 `build_index.py` 会双表一起重建，耗时更长。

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

# 3) 双表一次全量重建
python scripts/forum_kb/build_index.py

# 4) 重启容器清表缓存 + 端到端验收
docker restart brain-kb-mcp
python scripts/forum_kb/verify_mcp.py
```

进度自查：

```powershell
(Get-ChildItem data\forum_kb\qa -File).Count                      # 已生成 QA 数
(Get-Content data\forum_kb\official\chunks.jsonl | Measure-Object).Count  # 官方切块数
```

顺序不可颠倒：先切块 / 原子化 → `build_index` 建表 → 重启容器清缓存 → `verify_mcp` 验收。
全量建库读取当前 `qa/*.qa.md`，必须等帖子原子化全部结束再建，否则论坛表是残缺的，之后还得再重建一次。

> 只有当你想分通道提前用起来（比如文章先进库先查着，帖子慢慢跑），才用
> `--only official` / `--only forum` 分开建、分开重启。

---

## 8. 数据源与覆盖边界（现状对账）

语料不是论坛全站快照，来自三位管理员关系圈的历史抓取：

- 清单 `reference/forum/audit/标题筛选与来源清单.json`：共 **2598** 条候选，标题筛选 `selected=true` **411** 条。
- 实际落盘正文 **518** 篇：管理员自发 `admin_posts` **254** + top100 榜单 **264**。
- **标题过关但正文缺失 339 篇**：L2 引用关联帖 244 + 管理员回复帖 95；清单里有 post_id / 分类 / sha256，但 `reference/` 下无对应 md。
- 爬取入口 `scripts/forum_crawl/run_admin_crawl.py` 复用外部 skill `D:\code\Skills\wq_download_user_skills`；
  **该外部目录当前已不存在、仓库内无副本，入口暂不可运行**。要补抓这 339 篇或扩到全站，需先恢复 / 重写爬虫并配平台凭据，不在本知识库入库链路内。

---

## 9. 排障速查

| 现象 | 处理 |
| --- | --- |
| 工具返回“官方表 / 论坛表不存在” | 先确认上游产物已生成（`chunks.jsonl` / `qa/*.qa.md`）→ 跑对应 `build_index.py` → `docker restart brain-kb-mcp` 清表缓存 |
| 建了表但检索不到新内容 | 多半没重启容器（进程内表缓存）；`docker restart brain-kb-mcp` 后重试 |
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
