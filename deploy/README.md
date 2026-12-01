# forum_kb 知识库 MCP —— 本地初始化 + Docker 常驻部署

只部署知识库检索服务；RA 回测 daemon、CLI 工具不进容器。

## 架构

```
本地 conda env `brain-learn`（Windows）
  ├─ 依赖安装、索引初始化（ingest_official / build_index）
  └─ 产物落盘 data/forum_kb/（gitignore，不入库）
                │ 同一目录挂载进容器
                ▼
Docker 容器 brain-kb-mcp（Linux/amd64, CPU）
  └─ FastMCP streamable-http，监听 8000 → 宿主机 8877
       Agent MCP 客户端 ──HTTP──▶ http://localhost:8877/mcp
```

## 1. 本地 conda 环境（一次性）

```powershell
conda create -n brain-learn python=3.12 -y
conda activate brain-learn

# torch 必须走 CPU index（实测 2.12.0+cpu）
pip install torch==2.12.0 --index-url https://download.pytorch.org/whl/cpu
# 其余知识库依赖（st 6.3.0 / transformers 5.24.1 / lancedb 0.41.0，版本已钉）
pip install -r scripts/forum_kb/requirements.txt
```

实测跑通组合（2026-11-30，Windows CPU）：torch 2.12.0+cpu、sentence-transformers 6.3.0、transformers 5.24.1、huggingface-hub 2.5.0、tokenizers 0.23.3、lancedb 0.41.0、mcp 1.30.0。

> 模型权重在首次 `build_index` 时经 `HF_ENDPOINT=https://hf-mirror.com` 下载；本地目录
> `data/forum_kb/model/bge-small-zh-v1.5/` 缺失时会由 `model.save(...)` 自动固化。之后
> `resolve_model_path()` 优先读本地目录，彻底离线，不再向 hub 发联网探测；容器通过绑定挂载复用这份本地模型目录。

## 2. 本地初始化索引（在 conda 环境内执行）

```powershell
# 官方层切块（离线，无需 LLM / 平台凭据）
python scripts/forum_kb/ingest_official.py

# 论坛 QA 原子化：走本地 OpenAI 兼容网关（openai SDK），地址/密钥/模型写在项目根 .env。
# 详见 scripts/forum_kb/README.md「论坛帖 QA 原子化」一节。
python scripts/forum_kb/ingest_forum.py --workers 4

# 建双表 + 混合检索自检（首次会下载 BGE bge-small-zh-v1.5 权重）
python scripts/forum_kb/build_index.py

# stdio 端到端验收（本地直连形态）
python scripts/forum_kb/verify_mcp.py
```

产物：`data/forum_kb/official/chunks.jsonl`、`data/forum_kb/qa/*.qa.md`、`data/forum_kb/lancedb_data/`。

## 3. 启动 Docker 常驻服务

```powershell
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml logs -f brain-kb-mcp
```

- 端口：宿主机 `8877` → 容器 `8000`（`8876` 已被现有 `brain_docker` 占用）。
- 挂载：项目根 `..:/app`（代码、`reference/`、`docs/`、`data/` 同源）；HF 权重缓存命名卷 `hf_cache`。
- 重启策略：`restart: unless-stopped`，开机/掉线自动拉起。
- 运维：`docker compose -f deploy/docker-compose.yml stop` / `restart` / `logs -f brain-kb-mcp`。
- 实测（2026-11-30）：容器 `healthy`，经 `http://localhost:8877/mcp` 完成 MCP `initialize` → `tools/list` → `call_tool` 往返；官方表返回真实命中，论坛空表返回友好提示。

## 4. Agent MCP 客户端接入

在客户端 MCP 配置里加一条 HTTP 条目（与现有 `brain_docker` 同形态）：

```json
{
  "mcpServers": {
    "brain-kb": {
      "type": "http",
      "url": "http://localhost:8877/mcp"
    }
  }
}
```

现有配置文件位置（三处均已写入 `brain-kb` 条目，改动前已备份 `.bak-20261130`）：

- `C:\Users\Administrator\.codebuddy\mcp.json`
- `C:\Users\Administrator\.qoderworkcn\mcp.json`
- `C:\Users\Administrator\.workbuddy\mcp.json`

## 5. 环境变量（容器侧，compose 已给默认值）

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `MCP_TRANSPORT` | `streamable-http` | `stdio` / `sse` / `streamable-http` |
| `MCP_HOST` | `0.0.0.0` | 容器内必须绑 `0.0.0.0`，否则端口映射失效 |
| `MCP_PORT` | `8000` | 容器内监听端口 |
| `MCP_STREAMABLE_HTTP_PATH` | `/mcp` | HTTP 端点路径 |
| `WQB_KB_PRELOAD` | `0` | Linux 纯懒加载；Windows 本地排障可置 `1` 预导入重库绕 DLL 死锁 |
| `HF_ENDPOINT` | `https://hf-mirror.com` | 国内镜像；模型已走本地目录后仅兜底 |
| `HF_HUB_OFFLINE` | `0` | 权重进 `hf_cache` 卷后可置 `1` 纯离线 |

## 注意

- 索引数据在本地 conda 环境初始化；容器只负责常驻检索，不在容器内跑建库/原子化。
- 若容器启动后工具返回「表不存在」，说明 `data/forum_kb/lancedb_data/` 尚未在本地建好，回到第 2 步。
- 知识库服务不需要 BRAIN 平台凭据；`Password/` 不挂载进容器。
