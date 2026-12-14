# -*- coding: utf-8 -*-
"""检索质量评测：算 forum 表的 Recall@k 与 MRR@10。

用法（仓库根目录、brain-learn 环境）:

    # 1) 从 qa/*.qa.md 抽样生成评测集（纯离线，不调 LLM）
    python scripts/forum_kb/eval_retrieval.py --build --n 80

    # 2) 跑评测
    python scripts/forum_kb/eval_retrieval.py

    # 3) 关掉论坛随机补充，只评排序（对照用）
    WQB_KB_FORUM_RANDOM=0 python scripts/forum_kb/eval_retrieval.py

评测口径
--------
- **目标粒度是「帖子」**：工具最终返回整篇原文或 QA 片段，不是 chunk，所以金标是 post_id。
- 金标 = 该 Q 所属的 post_id；命中即算对，MRR@10 取首次命中的倒数排名。
- 检索路径复用 `server._hybrid` / `server._encode_query`，与线上工具完全一致。

**基线性质**：当前评测集的 query 直接取自 QA 块的 `Q:` 文本，与索引内容同源，
所以分数是**上界**，主要用途是抓回归（索引坏掉、FTS 挂掉会立刻掉分）。
真实 Agent 查询是改写版，需要另做 paraphrase 集才能测出改写鲁棒性。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import kb_common as kb  # noqa: E402

EVAL_PATH = kb.QA_DIR.parent / "eval_set.jsonl"
PARA_PATH = kb.QA_DIR.parent / "eval_set_para.jsonl"
POOL_LIMIT = 300      # 与 server 论坛工具的首轮候选池一致
RANK_CAP = 30         # 只关心前 30 名（工具候选池上限）

PARAPHRASE_PROMPT = """把下面这个知识库检索问题，改写成一位量化研究员在 Agent 里会真实输入的一句话查询。

要求：
1. 保留核心术语、指标名、报错关键词与关键约束，不要换掉专业名词（SA/RA/PC/SC/Turnover/Sharpe/算子名等原样保留）。
2. 改变措辞、语序和句式，不要照抄原句，也不要补充原文没有的信息。
3. 语气像真实提问：可以更口语、更短、更像搜索框里敲的词。
4. 只输出改写后的查询本身，不要引号、不要解释、不要编号。

原问题：{query}

改写："""


def _title_of(first_line: str) -> str:
    m = re.search(r"标题:(.*?)\s*作者:", first_line)
    return m.group(1).strip() if m else ""


def build_eval_set(n: int, seed: int) -> int:
    """从 qa/*.qa.md 抽样，每条取第一个 Q 作为 query，post_id 作为金标。"""
    files = sorted(kb.QA_DIR.glob("*.qa.md"))
    if not files:
        print(f"❌ 未找到 QA 文件：{kb.QA_DIR}")
        return 1
    rng = random.Random(seed)
    picked = rng.sample(files, min(n, len(files)))

    rows = []
    for f in picked:
        post_id = f.name[: -len(".qa.md")]
        text = f.read_text(encoding="utf-8", errors="replace")
        first_line = text.split("\n", 1)[0]
        m = re.search(r"^Q:\s*(.+)$", text, re.M)
        if not m:
            continue
        query = m.group(1).strip()
        if len(query) < 8:
            continue
        rows.append({
            "query": query,
            "post_id": post_id,
            "title": _title_of(first_line),
            "mode": "verbatim",
        })

    EVAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EVAL_PATH.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[build] {len(rows)} 条 → {EVAL_PATH}")
    return 0


def build_paraphrase_set(model: str = "", timeout: int = 60, limit: int = 0, workers: int = 4) -> int:
    """用本地网关把评测集 query 改写成更接近真实 Agent 输入的版本。

    原 query 是照抄索引里的 Q 文本（上界基线），改写版才能测出「换个说法还找得到吗」。
    """
    from openai import OpenAI

    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    base_url = (os.environ.get("WQB_KB_LLM_BASE_URL") or "").rstrip("/")
    api_key = os.environ.get("WQB_KB_LLM_API_KEY") or ""
    model = model or (os.environ.get("WQB_KB_LLM_MODEL") or "")
    if not base_url or not model:
        print("❌ 未配置 WQB_KB_LLM_BASE_URL / WQB_KB_LLM_MODEL（模板见 .env.example）")
        return 1
    if not EVAL_PATH.exists():
        print(f"❌ 评测集不存在：{EVAL_PATH}\n先跑 --build")
        return 1

    cases = [json.loads(x) for x in EVAL_PATH.read_text(encoding="utf-8").splitlines() if x.strip()]
    if limit > 0:
        cases = cases[:limit]
    client = OpenAI(base_url=base_url, api_key=api_key or "not-required", timeout=timeout)

    rows, failed = [], 0

    def _one(case: dict) -> tuple[dict, str, str]:
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": PARAPHRASE_PROMPT.format(query=case["query"])}],
                temperature=0.3,
            )
            lines = (resp.choices[0].message.content or "").strip().splitlines()
            return case, (lines[0].strip().strip("「」\"'") if lines else ""), ""
        except Exception as exc:  # noqa: BLE001
            return case, "", f"{type(exc).__name__}: {str(exc)[:120]}"

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for i, (case, new_q, err) in enumerate(pool.map(_one, cases), 1):
            if err or len(new_q) < 6:
                print(f"  [{i}/{len(cases)}] 改写失败：{err or '输出过短'}", flush=True)
                failed += 1
                continue
            rows.append({**case, "query_verbatim": case["query"], "query": new_q, "mode": "paraphrase"})
            print(f"  [{i}/{len(cases)}] {new_q[:60]}", flush=True)

    with PARA_PATH.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[paraphrase] {len(rows)} 条 → {PARA_PATH}（失败 {failed}）")
    return 0 if rows else 1


def _rank_posts(rows: list[dict], cap: int = RANK_CAP) -> list[str]:
    """按 chunk 排名折叠成帖子排名（同一帖子只取首次出现）。"""
    order: list[str] = []
    seen: set[str] = set()
    for row in rows:
        pid = row.get("post_id") or ""
        if not pid:
            m = re.search(r"posts/(\d+)", row.get("text") or "")
            pid = m.group(1) if m else ""
        if not pid or pid in seen:
            continue
        seen.add(pid)
        order.append(pid)
        if len(order) >= cap:
            break
    return order


def run_eval(top_k: int, verbose: bool, set_name: str = "verbatim") -> int:
    import server  # 延迟导入：触发 Windows 预导入，约 8~13s

    path = PARA_PATH if set_name == "para" else EVAL_PATH
    if not path.exists():
        print(f"❌ 评测集不存在：{path}\n先跑 --build 或 --paraphrase")
        return 1
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not cases:
        print("❌ 评测集为空")
        return 1

    tables = server.get_tables()
    table = tables.get("forum")
    if table is None:
        print("❌ 论坛表不存在，先跑 build_index.py --only forum")
        return 1

    hits = {1: 0, 3: 0, 5: 0, 10: 0}
    mrr_sum = 0.0
    out_of_pool = 0
    beyond_cap = 0
    misses: list[tuple[str, str, int]] = []

    for case in cases:
        query, gold = case["query"], case["post_id"]
        qv = server._encode_query(query)
        # 排名不截断到 30：要区分「第 31 名」和「根本没召回」两件事
        ranked = _rank_posts(server._hybrid(table, query, qv, POOL_LIMIT), cap=POOL_LIMIT)
        rank = ranked.index(gold) + 1 if gold in ranked else 0

        if rank == 0:
            out_of_pool += 1
            misses.append((query, gold, 0))
        else:
            if rank > RANK_CAP:
                beyond_cap += 1
            for k in hits:
                if rank <= k:
                    hits[k] += 1
            if rank <= 10:
                mrr_sum += 1.0 / rank
            if rank > top_k:
                misses.append((query, gold, rank))

    total = len(cases)
    print(f"\n评测集 {total} 条（{set_name}）· 候选池 {POOL_LIMIT} · 排名上限 {RANK_CAP}")
    print("-" * 58)
    print(f"{'指标':<12}{'命中':>8}{'得分':>10}")
    for k in (1, 3, 5, 10):
        print(f"Recall@{k:<4}{hits[k]:>8}{hits[k] / total:>10.3f}")
    print(f"{'MRR@10':<12}{'-':>8}{mrr_sum / total:>10.3f}")
    print("-" * 58)
    print(f"金标未进候选池（完全没召回）：{out_of_pool}/{total}")
    print(f"金标排在第 {RANK_CAP} 名之后：{beyond_cap}/{total}")

    if misses and verbose:
        print("\n未命中明细（query → 金标排名）：")
        for q, gold, rank in misses[:20]:
            print(f"  [{rank or 'POOL-MISS'}] {gold}  {q[:70]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="forum 表检索质量评测")
    ap.add_argument("--build", action="store_true", help="从 qa/*.qa.md 重新生成评测集")
    ap.add_argument("--paraphrase", action="store_true", help="用网关把 query 改写成真实提问版本")
    ap.add_argument("--set", choices=("verbatim", "para"), default="verbatim", help="评测哪一份集")
    ap.add_argument("--model", default="", help="改写用模型（默认读 .env）")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 条（--paraphrase 试点用）")
    ap.add_argument("--workers", type=int, default=4, help="改写并发数（--paraphrase 生效）")
    ap.add_argument("--n", type=int, default=80, help="评测集条数（--build 生效）")
    ap.add_argument("--seed", type=int, default=42, help="抽样种子（--build 生效）")
    ap.add_argument("--top-k", type=int, default=10, help="明细里判为 miss 的阈值")
    ap.add_argument("--verbose", action="store_true", help="打印未命中明细")
    args = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.build:
        return build_eval_set(args.n, args.seed)
    if args.paraphrase:
        return build_paraphrase_set(args.model, limit=args.limit, workers=args.workers)
    return run_eval(args.top_k, args.verbose, args.set)


if __name__ == "__main__":
    raise SystemExit(main())
