# -*- coding: utf-8 -*-
"""pytest 引导：把 scripts/forum_crawl 与 scripts/forum_kb 加入 sys.path。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FORUM_CRAWL = HERE.parents[1]
FORUM_KB = HERE.parents[2] / "forum_kb"
ROOT = HERE.parents[3]
for p in (str(FORUM_CRAWL), str(FORUM_KB), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
