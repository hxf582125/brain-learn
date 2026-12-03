# -*- coding: utf-8 -*-
"""Stage3a · 生成自包含骨架浏览看板（本地静态 HTML）。

读 catalog.jsonl（可选 quarantine），精简字段后内联进单文件 HTML；
数据更新后重跑本脚本即可重建页面。不回测、不提交。

用法:
  python scripts/template_kb/build_html.py
  python scripts/template_kb/build_html.py --include-quarantine
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

try:
    from .kb import TEMPLATE_KB_DIR
except ImportError:  # pragma: no cover
    from kb import TEMPLATE_KB_DIR


def slim(tpl: dict) -> dict:
    flags = tpl.get("flags", {})
    return {
        "id": tpl["template_id"],
        "skel": tpl["skeleton"],
        "ops": tpl["operator_list"],
        "side": tpl["source_side"],
        "ft": tpl["field_type"],
        "nOrig": len(tpl["origins"]),
        "raw": tpl["raw_expression"],
        "origins": [
            {
                "pid": o.get("post_id"),
                "bucket": o.get("bucket"),
                "path": o.get("source_path"),
                "line": o.get("source_line"),
                "fmt": o.get("extraction_format"),
            }
            for o in tpl["origins"]
        ],
        "flags": {
            "mc": bool(flags.get("market_constant")),
            "ds": bool(flags.get("domain_sensitive")),
            "wo": bool(flags.get("window_overflow")),
            "blocked": bool(flags.get("blocklist_match")),
        },
        "cat": tpl.get("category"),
        "cls": tpl.get("template_class"),
        "heat": tpl.get("heat"),
        "legacy": bool(tpl.get("legacy_overlap")),
        "risk": tpl.get("risk_review", []),
        "slots": {
            "g": tpl["slots"].get("group_slots", 0),
            "n": tpl["slots"].get("numeric_slots", 0),
        },
        "status": tpl.get("status"),
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alpha 模板骨架看板</title>
<style>
:root{
  --bg:#f5f6f8; --card:#fff; --ink:#1a2230; --sub:#5b6577; --line:#e5e8ee;
  --accent:#2563eb; --accent-soft:#e8f0fe; --warn:#b45309; --warn-soft:#fef3e2;
  --ok:#15803d; --ok-soft:#e7f4ec; --chip:#eef1f6; --mono:"SFMono-Regular",Consolas,"Liberation Mono",Menlo,monospace;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,"Segoe UI","Noto Sans SC",Roboto,sans-serif}
header{position:sticky;top:0;z-index:20;background:var(--card);border-bottom:1px solid var(--line);padding:16px 24px}
.hd-title{font-size:18px;font-weight:700}
.hd-sub{font-size:13px;color:var(--sub);margin-top:4px}
.bar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:14px}
.bar label{font-size:12px;color:var(--sub)}
input[type=text]{padding:8px 12px;border:1px solid var(--line);border-radius:8px;font-size:13px;min-width:220px}
select{padding:8px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px;background:#fff}
.chk{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink)}
.stats{font-size:13px;color:var(--sub);margin-left:auto}
.wrap{max-width:1180px;margin:0 auto;padding:20px 24px 60px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-bottom:12px}
.card-top{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.badge{font-size:11px;padding:3px 9px;border-radius:999px;background:var(--chip);color:var(--sub)}
.badge.side{background:var(--accent-soft);color:var(--accent)}
.badge.ds{background:var(--warn-soft);color:var(--warn)}
.badge.ok{background:var(--ok-soft);color:var(--ok)}
.skel{font-family:var(--mono);font-size:14px;margin:10px 0;word-break:break-all}
.ops{display:flex;flex-wrap:wrap;gap:6px}
.op{font-family:var(--mono);font-size:11px;padding:2px 8px;border-radius:6px;background:var(--chip)}
.card-body{margin-top:12px;border-top:1px dashed var(--line);padding-top:12px;display:none}
.card.open .card-body{display:block}
.raw-item{font-family:var(--mono);font-size:12px;color:var(--ink);margin:6px 0;word-break:break-all}
.origin{font-size:12px;color:var(--sub);margin:4px 0}
.origin code{font-family:var(--mono)}
.toggle{font-size:12px;color:var(--accent);cursor:pointer;margin-left:auto}
.pager{display:flex;gap:8px;align-items:center;justify-content:center;margin-top:20px}
.pager button{border:1px solid var(--line);background:#fff;border-radius:8px;padding:7px 13px;font-size:13px;cursor:pointer}
.pager button:disabled{opacity:.4;cursor:default}
.pager .cur{font-size:13px;color:var(--sub)}
.empty{text-align:center;color:var(--sub);padding:40px 0}
</style>
</head>
<body>
<header>
  <div class="hd-title">Alpha 模板骨架看板</div>
  <div class="hd-sub" id="subline"></div>
  <div class="bar">
    <input type="text" id="q" placeholder="搜索骨架 / 原始表达式…">
    <select id="side"><option value="">全部来源</option></select>
    <select id="cat"><option value="">全部结构族</option></select>
    <select id="heat"><option value="">全部热度</option></select>
    <select id="sort">
      <option value="origins">按来源数 ↓</option>
      <option value="ops">按算子数 ↓</option>
      <option value="id">按编号</option>
    </select>
    <label class="chk"><input type="checkbox" id="onlyGroup"> 含分组槽</label>
    <label class="chk"><input type="checkbox" id="onlyNew"> 仅新骨架</label>
    <label class="chk"><input type="checkbox" id="fDs"> 仅域敏感(log/sqrt/inverse)</label>
    <label class="chk"><input type="checkbox" id="fMc"> 仅市场常数标记</label>
    <span class="stats" id="stats"></span>
  </div>
</header>
<div class="wrap" id="list"></div>
<div class="pager">
  <button id="prev">上一页</button><span class="cur" id="pageInfo"></span><button id="next">下一页</button>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('data').textContent);
const PAGE = 20;
let page = 1;
const state = { q:'', side:'', cat:'', heat:'', sort:'origins', onlyGroup:false, onlyNew:false, fDs:false, fMc:false };

const CAT={cross_sectional:'截面排名',time_series:'时序',composite:'复合',group_relative:'组内基准',unary_transform:'一元变换',other:'其他'};
const HEAT={consensus:'高共识',shared:'共享',single_source:'长尾'};

const sides = [...new Set(DATA.map(d=>d.side))].sort();
const sideSel = document.getElementById('side');
sides.forEach(s=>{const o=document.createElement('option');o.value=s;o.textContent=s;sideSel.appendChild(o)});
const cats = [...new Set(DATA.map(d=>d.cat).filter(Boolean))].sort();
const catSel = document.getElementById('cat');
cats.forEach(s=>{const o=document.createElement('option');o.value=s;o.textContent=CAT[s]||s;catSel.appendChild(o)});
const heats = [...new Set(DATA.map(d=>d.heat).filter(Boolean))].sort();
const heatSel = document.getElementById('heat');
heats.forEach(s=>{const o=document.createElement('option');o.value=s;o.textContent=HEAT[s]||s;heatSel.appendChild(o)});

function escape(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}

function filtered(){
  let rows = DATA.filter(d=>{
    if(state.side && d.side!==state.side) return false;
    if(state.cat && d.cat!==state.cat) return false;
    if(state.heat && d.heat!==state.heat) return false;
    if(state.onlyNew && d.legacy) return false;
    if(state.onlyGroup && d.slots.g<1) return false;
    if(state.fDs && !d.flags.ds) return false;
    if(state.fMc && !d.flags.mc) return false;
    if(state.q){ const blob=(d.skel+' '+d.raw.join(' ')).toLowerCase(); if(!blob.includes(state.q.toLowerCase())) return false; }
    return true;
  });
  if(state.sort==='origins') rows.sort((a,b)=>b.nOrig-a.nOrig);
  else if(state.sort==='ops') rows.sort((a,b)=>b.ops.length-a.ops.length);
  else rows.sort((a,b)=>a.id.localeCompare(b.id));
  return rows;
}

function card(d, i){
  const flags=[];
  if(d.flags.ds) flags.push('<span class="badge ds">域敏感</span>');
  if(d.flags.mc) flags.push('<span class="badge ds">市场常数</span>');
  if(d.flags.wo) flags.push('<span class="badge ds">窗口超限</span>');
  if(d.flags.blocked) flags.push('<span class="badge ds">黑名单</span>');
  const meta=[];
  if(d.cat) meta.push(`<span class="badge side">${escape(CAT[d.cat]||d.cat)}</span>`);
  if(d.heat) meta.push(`<span class="badge">${escape(HEAT[d.heat]||d.heat)}</span>`);
  meta.push(d.legacy ? '<span class="badge">旧目录重合</span>' : '<span class="badge ok">新骨架</span>');
  const origins = d.origins.map(o=>`<div class="origin"><code>${escape(o.pid||'-')}</code> · ${escape(o.bucket)} · ${escape(o.fmt)} · 行 ${escape(o.line)}<br><code>${escape(o.path)}</code></div>`).join('');
  const raw = d.raw.map(r=>`<div class="raw-item">${escape(r)}</div>`).join('');
  return `<div class="card" data-i="${i}">
    <div class="card-top">
      <span class="badge">${escape(d.id)}</span>
      <span class="badge side">${escape(d.side)}</span>
      ${meta.join('')}
      <span class="badge ok">来源 ${d.nOrig}</span>
      ${flags.join('')}
      <span class="toggle">展开 ▾</span>
    </div>
    <div class="skel">${escape(d.skel)}</div>
    <div class="ops">${d.ops.map(o=>`<span class="op">${escape(o)}</span>`).join('')}</div>
    <div class="card-body">
      <div class="ops" style="margin-bottom:10px">${raw}</div>
      <div style="font-size:12px;color:var(--sub);margin-bottom:6px">溯源</div>
      ${origins}
    </div>
  </div>`;
}

function render(){
  const rows=filtered();
  const pages=Math.max(1,Math.ceil(rows.length/PAGE));
  if(page>pages) page=pages;
  const slice=rows.slice((page-1)*PAGE,page*PAGE);
  document.getElementById('list').innerHTML = slice.length? slice.map((d,i)=>card(d,(page-1)*PAGE+i)).join('') : '<div class="empty">无匹配骨架</div>';
  document.getElementById('stats').textContent = `命中 ${rows.length} / ${DATA.length}`;
  document.getElementById('pageInfo').textContent = `${page} / ${pages}`;
  document.getElementById('prev').disabled = page<=1;
  document.getElementById('next').disabled = page>=pages;
  document.querySelectorAll('.card').forEach(c=>{
    c.querySelector('.toggle').onclick=()=>{c.classList.toggle('open');c.querySelector('.toggle').textContent=c.classList.contains('open')?'收起 ▴':'展开 ▾'};
  });
}

document.getElementById('q').oninput=e=>{state.q=e.target.value;page=1;render()};
document.getElementById('side').onchange=e=>{state.side=e.target.value;page=1;render()};
document.getElementById('cat').onchange=e=>{state.cat=e.target.value;page=1;render()};
document.getElementById('heat').onchange=e=>{state.heat=e.target.value;page=1;render()};
document.getElementById('sort').onchange=e=>{state.sort=e.target.value;render()};
document.getElementById('onlyGroup').onchange=e=>{state.onlyGroup=e.target.checked;page=1;render()};
document.getElementById('onlyNew').onchange=e=>{state.onlyNew=e.target.checked;page=1;render()};
document.getElementById('fDs').onchange=e=>{state.fDs=e.target.checked;page=1;render()};
document.getElementById('fMc').onchange=e=>{state.fMc=e.target.checked;page=1;render()};
document.getElementById('prev').onclick=()=>{if(page>1){page--;render()}};
document.getElementById('next').onclick=()=>{const p=Math.max(1,Math.ceil(filtered().length/PAGE));if(page<p){page++;render()}};
document.getElementById('subline').textContent = `共 ${DATA.length} 条干净骨架 · 状态 UNTESTED（未回测，仅结构与溯源）`;
render();
</script>
</body>
</html>"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    classified = TEMPLATE_KB_DIR / "catalog_classified.jsonl"
    legacy_catalog = TEMPLATE_KB_DIR / "catalog.jsonl"
    default_src = classified if classified.exists() else legacy_catalog
    ap.add_argument("--catalog", default=str(default_src))
    ap.add_argument("--include-quarantine", action="store_true")
    ap.add_argument("--include-degenerate", action="store_true")
    ap.add_argument("--out", default=str(TEMPLATE_KB_DIR / "templates_viewer.html"))
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = [json.loads(l) for l in Path(a.catalog).open(encoding="utf-8") if l.strip()]
    base = Path(a.catalog).parent
    if a.include_quarantine:
        q = base / "catalog_quarantine.jsonl"
        if q.exists():
            rows += [json.loads(l) for l in q.open(encoding="utf-8") if l.strip()]
    if a.include_degenerate:
        d = base / "catalog_degenerate.jsonl"
        if d.exists():
            rows += [json.loads(l) for l in d.open(encoding="utf-8") if l.strip()]

    data = [slim(t) for t in rows]
    # 内联进 <script>：转义 `<`，防止外部表达式里的 `</script>` 提前闭合脚本块
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    out = HTML_TEMPLATE.replace("__DATA__", payload)
    Path(a.out).write_text(out, encoding="utf-8")
    print(f"[done] skeletons={len(data)} html={a.out} bytes={len(out.encode('utf-8'))}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
