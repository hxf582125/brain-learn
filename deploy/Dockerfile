# syntax=docker/dockerfile:1
# forum_kb 本地知识库 MCP —— Streamable HTTP 常驻服务镜像（Linux/amd64, CPU）。
# 依赖分层：先装重依赖（torch CPU + requirements），再拷代码，利用层缓存。
FROM python:3.12-slim-bookworm

ARG APT_MIRROR=mirrors.tuna.tsinghua.edu.cn
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
ARG PYTORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
    PIP_INDEX_URL=${PIP_INDEX_URL} \
    DEBIAN_FRONTEND=noninteractive \
    PYTHONPATH=/app/scripts/forum_kb

WORKDIR /app

# libgomp1: torch CPU 运行所需的 OpenMP 运行时；ca-certificates: HTTPS 拉权重/索引。
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
      sed -i "s|http://deb.debian.org/debian|https://${APT_MIRROR}/debian|g; s|http://deb.debian.org/debian-security|https://${APT_MIRROR}/debian-security|g" /etc/apt/sources.list.d/debian.sources; \
    else \
      sed -i "s|http://deb.debian.org/debian|https://${APT_MIRROR}/debian|g; s|http://deb.debian.org/debian-security|https://${APT_MIRROR}/debian-security|g" /etc/apt/sources.list; \
    fi \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# 1) torch CPU（独立 index，不走 PyPI 镜像）；版本与本地实测组合对齐 2.12.0+cpu
RUN pip install --no-cache-dir torch==2.12.0 --index-url ${PYTORCH_INDEX_URL}

# 2) 知识库其余依赖
COPY scripts/forum_kb/requirements.txt /app/scripts/forum_kb/requirements.txt
RUN pip install --no-cache-dir -r /app/scripts/forum_kb/requirements.txt

# 3) 代码兜底拷贝（compose 把项目根挂载到 /app，运行时代码/语料/索引以挂载卷为准；
#    reference/docs/data 不进镜像，避免上下文臃肿）
COPY scripts/forum_kb /app/scripts/forum_kb

EXPOSE 8000

# 容器内常驻 Streamable HTTP；host 必须 0.0.0.0，否则端口映射失效。
ENV MCP_TRANSPORT=streamable-http \
    MCP_HOST=0.0.0.0 \
    MCP_PORT=8000 \
    MCP_STREAMABLE_HTTP_PATH=/mcp \
    # Linux 无 Windows DLL 加载死锁，关闭事件循环前预导入，保持纯懒加载。
    WQB_KB_PRELOAD=0

CMD ["python", "/app/scripts/forum_kb/server.py"]
