# -*- coding: utf-8 -*-
"""Stage3b · BGE 嵌入懒加载与编码（复用 QA 本地权重与进程级单例，纯离线）。

模型实例的唯一真源在 forum_kb.kb_common.get_embedding_model()；本模块只做
入口转发，保证同一进程内 QA 检索与模板检索共用同一份模型（不各持一份）。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

try:
    from .kb import QUERY_INSTRUCTION, load_kb_common
except ImportError:  # pragma: no cover
    from kb import QUERY_INSTRUCTION, load_kb_common

if TYPE_CHECKING:  # pragma: no cover
    from sentence_transformers import SentenceTransformer


def get_model() -> "SentenceTransformer":
    """延迟加载 BGE 模型：复用 kb_common 的进程级单例（首次调用才导入重型库）。

    load_kb_common() 负责路径引导与模块名归一（兼容 CLI 直跑与 MCP 进程内
    复用两种入口），避免同一文件被加载成两个模块对象、各持一份模型。
    """
    return load_kb_common().get_embedding_model()


def encode_texts(model, texts: list[str], batch_size: int = 64):
    return model.encode(
        texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
    )


def encode_query(model, query: str) -> list[float]:
    """查询侧：统一加检索指令前缀，与建库嵌入保持同一空间。"""
    return model.encode(QUERY_INSTRUCTION + query, normalize_embeddings=True).tolist()
