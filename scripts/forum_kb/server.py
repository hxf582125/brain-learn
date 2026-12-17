# -*- coding: utf-8 -*-
"""WQB-Knowledge-Base MCP 服务（FastMCP stdio）。

两个工具（对齐论坛帖《本地知识库MCP构建》）：
  1. search_wqb_official_guidelines —— 官方准则/管理员帖（最高优先级）
  2. search_wqb_forum_experience   —— 社区论坛经验（次高优先级，全文反查）

极致懒加载：进程启动只导入 stdlib + mcp，`torch`/`sentence-transformers`/`lancedb`
全部推迟到工具首次被调用时才加载，冷启动握手 <50ms，避免 IDE 端 10s 超时断开。

挂载示例（antigravity.json / claude_desktop_config.json）:
  {"mcpServers": {"wqb-knowledge-base": {
      "command": "python",
      "args": ["C:/Wq/WorldQuant Brain/scripts/forum_kb/server.py"],
      "env": {"PYTHONUNBUFFERED": "1"}}}}
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import random
import re
import sys
from pathlib import Path

# Windows 实证坑（2026-11-28）：MCP stdio 服务进入 anyio 事件循环后，工具线程/预热线程
# 再 import numpy / scipy / torch 会永久卡死在扩展 DLL 加载（faulthandler 栈停在
# importlib create_module，实测 >300s 无返回；纯 asyncio 循环下无此问题）。
# 因此 Windows 上必须「拿到事件循环前」把重型库导入完；numpy/torch 等库导入 ~12s，
# 属可接受的冷启动代价（仍不加载模型权重与建表，那部分保持懒加载）。
# Linux/macOS（原帖环境）无此限制，可用 WQB_KB_PRELOAD=0 走纯懒加载。
PLATFORM_PRELOAD = os.name == "nt" and os.environ.get("WQB_KB_PRELOAD", "1") != "0"

if PLATFORM_PRELOAD:
    import importlib as _importlib

    for _mod in ("numpy", "scipy.special", "sklearn", "torch", "sentence_transformers", "lancedb"):
        try:
            _importlib.import_module(_mod)
        except Exception:  # pragma: no cover - 缺依赖时保持懒加载失败可见
            pass

try:  # 兼容 `python server.py` 与 `import scripts.forum_kb.server`
    from .kb_common import (
        DB_DIR,
        FORUM_TABLE,
        OFFICIAL_TABLE,
        QUERY_INSTRUCTION,
        find_original_md,
        get_embedding_model,
        row_text_header,
    )
except ImportError:  # pragma: no cover
    from kb_common import (
        DB_DIR,
        FORUM_TABLE,
        OFFICIAL_TABLE,
        QUERY_INSTRUCTION,
        find_original_md,
        get_embedding_model,
        row_text_header,
    )

from mcp.server.fastmcp import FastMCP

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = str(DB_DIR)

# --- 传输 / 监听配置（环境变量覆盖，默认 stdio 子进程形态）---
# MCP_TRANSPORT: stdio | sse | streamable-http（容器常驻接 Agent 用 streamable-http）
# MCP_HOST / MCP_PORT / MCP_STREAMABLE_HTTP_PATH: 仅 HTTP/SSE 传输生效；
# 容器内必须绑 0.0.0.0，否则端口映射失效（参照 brain_docker MCP 实证坑）。
def _read_mcp_config(environ: dict[str, str] | None = None) -> dict[str, object]:
    env = environ if environ is not None else os.environ
    transport = (env.get("MCP_TRANSPORT", "stdio") or "stdio").strip() or "stdio"
    host = (env.get("MCP_HOST", "127.0.0.1") or "127.0.0.1").strip() or "127.0.0.1"
    try:
        port = int(env.get("MCP_PORT", "8000"))
    except ValueError:
        port = 8000
    path = (env.get("MCP_STREAMABLE_HTTP_PATH", "/mcp") or "/mcp").strip() or "/mcp"
    return {"transport": transport, "host": host, "port": port, "path": path}


_cfg = _read_mcp_config()
MCP_TRANSPORT = str(_cfg["transport"])
MCP_HOST = str(_cfg["host"])
MCP_PORT = int(_cfg["port"])
MCP_HTTP_PATH = str(_cfg["path"])

mcp = FastMCP(
    "WQB-Knowledge-Base",
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path=MCP_HTTP_PATH,
)

# ==========================================
# 极致懒加载器：只有工具被调用时才导入重型库并连接
# ==========================================
_db_tables = None
_tables_sig = None
_original_md_cache: dict[str, str] = {}

MAX_ORIGINAL_CHARS = 6000


def _index_meta_sig():
    """索引版本签名：index_meta.json 的 built_at + 文件 mtime_ns。

    build_index.py 每次重建 / 增量更新都会重写 index_meta.json；签名变化即重载表。
    文件缺失返回哨兵（先起服务、后建索引时，首次出现 meta 也能触发重载）。
    """
    meta = DB_DIR / "index_meta.json"
    try:
        st = meta.stat()
        data = json.loads(meta.read_text(encoding="utf-8"))
        return (data.get("built_at"), st.st_mtime_ns)
    except Exception:  # noqa: BLE001 - 缺失 / 损坏都按无 meta 处理
        return ("missing",)


def get_tables() -> dict:
    """延迟加载 LanceDB 数据库与两张表；index_meta.json 变化时自动重载。

    旧实现缓存 _db_tables 后永不重开：build_index 重建表后必须重启容器，否则
    旧表句柄指向被 drop 的旧表（README 5.1 表缓存坑）。现在按 index_meta.json
    签名（built_at + mtime）检测，重建 / 增量建库后下次调用自动重载。
    _tables_sig 只在 get_tables 自己加载时写入：测试直接注入 _db_tables 时保持
    None，跳过签名检查，不覆盖注入的 fake 表。
    """
    global _db_tables, _tables_sig
    sig = _index_meta_sig()
    if _db_tables is None or (_tables_sig is not None and sig != _tables_sig):
        import lancedb

        db = lancedb.connect(DB_PATH)
        names = set(db.list_tables())
        tables = {}
        if OFFICIAL_TABLE in names:
            tables["official"] = db.open_table(OFFICIAL_TABLE)
        if FORUM_TABLE in names:
            tables["forum"] = db.open_table(FORUM_TABLE)
        _db_tables = tables
        _tables_sig = sig
    return _db_tables


# get_embedding_model 由 kb_common 提供（进程级 BGE 单例，template_kb 共用同一实例）；
# 延迟加载 PyTorch/BGE 的语义不变：首次调用才导入重型库并加载权重。
def _encode_query(query: str) -> list[float]:
    model = get_embedding_model()
    return model.encode(QUERY_INSTRUCTION + query, normalize_embeddings=True).tolist()


def _log(msg: str) -> None:
    """诊断日志：只写 stderr。stdio 传输下 stdout 归 MCP 协议，写入即污染。"""
    print(f"[wqb-kb] {msg}", file=sys.stderr, flush=True)


def _hybrid(table, query: str, qv: list[float], limit: int, where: str | None = None) -> list[dict]:
    def _apply(qb):
        return qb.where(where) if where else qb

    try:
        return _apply(table.search(query_type="hybrid").text(query).vector(qv)).limit(limit).to_list()
    except Exception as exc:  # noqa: BLE001
        # 以前这里静默 pass：FTS 挂了只会表现为"结果变差"，没有任何信号可查。
        _log(f"hybrid 检索失败，降级为纯向量：{type(exc).__name__}: {exc}")
    try:
        rows = _apply(table.search(qv)).limit(limit).to_list()
        _log("已降级为纯向量检索（无词法通道），本次召回质量可能下降")
        return rows
    except Exception as exc:  # noqa: BLE001
        _log(f"向量检索同样失败，返回空结果：{type(exc).__name__}: {exc}")
        return []


def _chunk_body(text: str) -> str:
    """去掉 QA 块首行的 `posts/{id} 标题/作者/点赞` 溯源头，只留 Q/A 正文。"""
    _, _, rest = (text or "").partition("\n")
    return rest.strip()


def _merge_with_quota(official_rows: list[dict], admin_rows: list[dict], top_k: int) -> list[dict]:
    """官方准则与管理员帖按配额合并，官方恒排前但给管理员帖保留保底席位。

    历史缺陷：两侧各取 top_k 后按 kind 稳定排序再截断，官方块（784 块，远多于
    top_k）必然填满名额，管理员帖（1,745 块）100% 被切掉，"补管理员帖"形同虚设。
    改为配额制：官方 ceil(2/3)，管理员补足剩余；任一侧不足时由另一侧回填。
    """
    top_k = max(1, int(top_k))
    official_quota = min(top_k, max(1, (top_k * 2 + 2) // 3))
    picked_official = list(official_rows[:official_quota])
    picked_admin = list(admin_rows[: max(0, top_k - official_quota)])

    shortfall = top_k - len(picked_official) - len(picked_admin)
    if shortfall > 0:
        extra = official_rows[len(picked_official): len(picked_official) + shortfall]
        picked_official.extend(extra)
        shortfall = top_k - len(picked_official) - len(picked_admin)
    if shortfall > 0:
        extra = admin_rows[len(picked_admin): len(picked_admin) + shortfall]
        picked_admin.extend(extra)

    return picked_official + picked_admin


def _fallback_snippet(bodies: list[str]) -> str:
    """命中片段：已检索到的 QA 正文，按原文同一上限截断。"""
    text = "\n\n".join(b for b in bodies if b).strip()
    cap = _original_cap()
    if len(text) > cap:
        text = text[:cap] + "\n\n……（片段过长，已截断）"
    return text


def _query_seed(query: str) -> int:
    """稳定的 query 种子。

    不能用内置 hash()：str 的 hash 受 PYTHONHASHSEED 随机盐影响，进程重启就变，
    等于没种子。这里用 md5 前 8 字节，跨进程、跨平台一致。
    """
    return int.from_bytes(hashlib.md5(query.encode("utf-8")).digest()[:8], "big")


def _forum_random_enabled() -> bool:
    """WQB_KB_FORUM_RANDOM=0 关闭随机补充，改取排序靠前的候选（排查 / A/B 用）。

    每次调用实时读环境变量，便于测试与运行期切换。
    """
    return (os.environ.get("WQB_KB_FORUM_RANDOM", "1") or "1").strip() != "0"


def _dedupe(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in rows:
        key = r.get("doc_id") or id(r)
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def _original_cap() -> int:
    """原文截断长度。可用 WQB_KB_ORIGINAL_CHARS 调整，便于在不改代码的前提下试预算。"""
    try:
        return max(100, int(os.environ.get("WQB_KB_ORIGINAL_CHARS", str(MAX_ORIGINAL_CHARS))))
    except (TypeError, ValueError):
        return MAX_ORIGINAL_CHARS


def _truncate_original(text: str) -> str:
    cap = _original_cap()
    if len(text) <= cap:
        return text
    return text[:cap] + "\n\n……（原文过长，已截断，完整原文见 reference/forum 或 staging/forum_import）"


def _read_original(post_id: str) -> str:
    """全文反查：从 reference/forum 或 staging 快照读回 Markdown 原文。

    缓存的是**未截断**的原文，截断在输出时按 `_original_cap()` 施加，
    这样调整 cap 不必清缓存。
    """
    if post_id in _original_md_cache:
        return _original_md_cache[post_id]
    try:
        p = find_original_md(post_id)
        text = p.read_text(encoding="utf-8", errors="replace") if p else ""
    except Exception:
        text = ""
    _original_md_cache[post_id] = text
    return text


# ==========================================
# 工具定义
# ==========================================
def _template_retriever():
    """惰性导入 template_kb.retriever（模板库与 QA 库代码解耦，复用同一 BGE/懒加载）。"""
    scripts_root = str(Path(BASE_DIR).resolve().parent)
    if scripts_root not in sys.path:
        sys.path.insert(0, scripts_root)
    from template_kb import retriever

    return retriever


@mcp.tool()
def search_wqb_templates(
    query: str,
    operator: str = "",
    category: str = "",
    heat: str = "",
    source_side: str = "",
    legacy: str = "",
    top_k: int = 10,
) -> str:
    """【模板骨架库】检索现成 FastExpression 模板骨架：语义召回 + 算子/结构族/热度/来源结构化过滤。

    仅返回骨架公式、算子、结构族与溯源计数；所有条目状态 UNTESTED（未回测、未验证有效），
    不做提交规划。参数可选：operator 精确算子；category 结构族；heat 热度；
    source_side 来源侧；legacy=yes 旧目录重合 / no 新骨架。
    """
    query = (query or "").strip()
    try:
        retriever = _template_retriever()
        rows = retriever.search(
            query=query,
            operator=operator or None,
            category=category or None,
            heat=heat or None,
            source_side=source_side or None,
            legacy=legacy or None,
            top_k=max(1, int(top_k)),
        )
        return retriever.format_rows(rows, query)
    except Exception as exc:  # noqa: BLE001
        import traceback

        return f"❌ 模板检索失败: {type(exc).__name__}: {exc}\n{traceback.format_exc()}"


@mcp.tool()
def search_wqb_official_guidelines(query: str, top_k: int = 15) -> str:
    """【绝对最高优先级调用】检索 WorldQuant Brain (WQB) 官方标准的规则约束与动作指令。

    覆盖：官方准则、竞赛规则、地区/Universe 硬性门限（Turnover、Sharpe、Coverage、
    Sub-universe、D1 设置）、算子语义、API/MCP 接口约束，以及管理员原创帖。
    调整因子表达式或提交前必须先调用本工具。
    """
    query = (query or "").strip()
    if not query:
        return "⚠️ query 为空。"
    try:
        tables = get_tables()
        table = tables.get("official")
        if table is None:
            return "⚠️ 官方表不存在，请先运行：python scripts/forum_kb/build_index.py"
        qv = _encode_query(query)
        top_k = max(1, int(top_k))
        # 官方准则单独检索再补管理员帖：管理员帖占比 95%，混检会淹没官方准则
        official = _dedupe(_hybrid(table, query, qv, top_k, where="kind = 'official_doc'"))
        admin = _dedupe(_hybrid(table, query, qv, top_k, where="kind = 'admin_post'"))
        # 配额合并：官方恒排前，同时给管理员帖保底席位（旧写法按 kind 稳定排序后截断，
        # 官方块必然填满 top_k，管理员帖全被切掉）
        results = _merge_with_quota(official, admin, top_k)
        if not results:
            results = _dedupe(_hybrid(table, query, qv, top_k))[:top_k]
        if not results:
            return "⚠️ 未找到相关规则。"
        out = ["💡 【官方指令级知识库】检索结果："]
        out.append(f"🔔 [系统强制指令]: 今天是 {datetime.date.today()}。请优先采纳最新记录。\n")
        for idx, row in enumerate(results):
            kind = "官方准则" if row.get("kind") == "official_doc" else "管理员帖"
            out.append(f"【官方规则 {idx + 1} | {kind} | {row.get('source', '')}】")
            out.append(row.get("text", ""))
            out.append("=" * 40)
        return "\n".join(out)
    except Exception as exc:  # noqa: BLE001
        import traceback

        return f"❌ 官方检索失败: {type(exc).__name__}: {exc}\n{traceback.format_exc()}"


@mcp.tool()
def search_wqb_forum_experience(query: str, top_k: int = 10) -> str:
    """【次高优先级 / 辅助补充调用】检索 WorldQuant Brain (WQB) 社区论坛经验。

    动态采样：多倍候选池去重后保留最相关 min(7, top_k) 篇，其余按 query 种子化
    采样（防信息茧房且同 query 可复现；WQB_KB_FORUM_RANDOM=0 关闭）；
    全文反查：每篇先给【检索片段】（命中的 QA，必然相关），再给【文章正文内容】
    （reference/forum 或 staging 原文，按 WQB_KB_ORIGINAL_CHARS 截断，默认 6000 字符）。
    保留代码、算子参数与上下文。
    """
    query = (query or "").strip()
    if not query:
        return "💬 query 为空。"
    top_k = max(1, int(top_k))
    try:
        tables = get_tables()
        table = tables.get("forum")
        if table is None:
            return "⚠️ 论坛经验表不存在，请先运行：python scripts/forum_kb/ingest_forum.py 与 build_index.py"
        qv = _encode_query(query)

        # 候选池：目标 max(top_k*3, 30)，检索窗口逐级翻倍直到凑够或触顶
        target_pool = max(top_k * 3, 30)
        limit = max(target_pool * 10, 300)
        order: list[str] = []          # 帖子 ID，按首次命中顺序
        headers: dict[str, str] = {}   # 溯源头（标题/作者/点赞）
        bodies: dict[str, list[str]] = {}  # 已检索到的 QA 片段，供原文缺失时兜底
        while len(order) < target_pool and limit <= 5000:
            rows = _hybrid(table, query, qv, limit)
            if not rows:
                break
            order, headers, bodies = [], {}, {}
            for row in rows:
                text = row.get("text", "") or ""
                pid = row.get("post_id") or ""
                if not pid:
                    m = re.search(r"posts/(\d+)", text)
                    pid = m.group(1) if m else ""
                if not pid:
                    continue
                if pid not in headers:
                    order.append(pid)
                    headers[pid] = row_text_header(row)
                    bodies[pid] = []
                body = _chunk_body(text)
                if body and body not in bodies[pid]:
                    bodies[pid].append(body)
            if len(order) >= target_pool or len(rows) < limit:
                break
            limit *= 2

        if not order:
            return "未能从检索结果中提取到有效的文章ID链接。"

        # 动态补充：前 min(7, top_k) 篇核心命中 + 其余从候选池补充
        # 种子化采样（不是无种子随机）：同一 query 结果稳定、可复现、可 A/B；
        # 不同 query 种子不同，仍能跳出固定 7 篇。core 上限必须跟着 top_k 走，
        # 否则 top_k<7 时恒返回 7 篇（旧实现的实际行为）。
        core_n = min(7, top_k)
        core = order[:core_n]
        rest = order[core_n:]
        need = max(0, top_k - len(core))
        if need == 0 or not rest:
            final = core
        elif _forum_random_enabled():
            rng = random.Random(_query_seed(query))
            final = core + rng.sample(rest, min(need, len(rest)))
        else:
            final = core + rest[:need]

        out = [f"💬 【社区高纯度经验长文原文】检索结果（共关联 {len(final)} 篇文章）：", ""]
        for idx, pid in enumerate(final):
            mark = "核心命中" if idx < 7 else "随机扩充"
            out.append(f"==================== 【社区经验文档 {idx + 1} ({mark}) | 文章ID: {pid}】 ====================")
            out.append(headers.get(pid) or f"posts/{pid}")
            # 顺序不可反：命中片段是唯一保证与 query 相关的部分，必须先出。
            # 原文可能超过 cap 被截断，答案不一定落在返回的前缀里；旧实现只返回
            # 原文前缀、把已检索到的 chunk 丢掉，等于用"整篇的开头"赌"答案在前面"。
            snippet = _fallback_snippet(bodies.get(pid, []))
            original = _read_original(pid)
            if snippet:
                out.append("【检索片段（命中 QA，与本次查询直接相关）】")
                out.append(snippet)
            if original:
                out.append("【文章正文内容】")
                out.append(_truncate_original(original))
            elif not snippet:
                out.append("（未找到原文，且本次无可用检索片段）")
            out.append("")
        return "\n".join(out)
    except Exception as exc:  # noqa: BLE001
        return f"❌ 社区检索失败: {type(exc).__name__}: {exc}"


def _deferred_warmup(delay: float = 0.0) -> None:
    """后台预热：MCP 事件循环起来后，在独立线程里把重型 C 扩展导入并连库/加载模型。

    Windows 实证：事件循环已运行时，工具线程里 import numpy/scipy/torch 会卡死在
    扩展 DLL 加载；因此把整条重依赖链放到预热线程里，工具调用只等待预热完成。
    """
    import importlib
    import time

    time.sleep(delay)
    for mod in ("scipy.special", "sklearn", "torch", "sentence_transformers", "lancedb"):
        try:
            importlib.import_module(mod)
        except Exception:
            pass
    try:
        get_tables()
    except Exception:
        pass
    try:
        get_embedding_model()
    except Exception:
        pass


if __name__ == "__main__":
    # 排障用：WQB_KB_FAULTHANDLER=20 时每 20s 往 stderr 打一次全线程栈
    if os.environ.get("WQB_KB_FAULTHANDLER"):
        import faulthandler

        faulthandler.dump_traceback_later(int(os.environ["WQB_KB_FAULTHANDLER"]), repeat=True)
    if os.environ.get("WQB_KB_PRELOAD", "1") != "0":
        import threading

        threading.Thread(target=_deferred_warmup, daemon=True).start()
    mcp.run(transport=MCP_TRANSPORT)
