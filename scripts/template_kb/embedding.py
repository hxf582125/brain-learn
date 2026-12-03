# -*- coding: utf-8 -*-
"""Stage3b · BGE 嵌入懒加载与编码（复用 QA 本地权重，纯离线）。"""
from __future__ import annotations

import os
import warnings
from typing import TYPE_CHECKING

try:
    from .kb import QUERY_INSTRUCTION, resolve_model_path
except ImportError:  # pragma: no cover
    from kb import QUERY_INSTRUCTION, resolve_model_path

if TYPE_CHECKING:  # pragma: no cover
    from sentence_transformers import SentenceTransformer

_model_instance: "SentenceTransformer | None" = None


def get_model() -> "SentenceTransformer":
    """延迟加载 PyTorch 与 BGE 模型；首次调用才导入重型库。"""
    global _model_instance
    if _model_instance is None:
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        warnings.filterwarnings("ignore")
        from sentence_transformers import SentenceTransformer

        _model_instance = SentenceTransformer(resolve_model_path())
    return _model_instance


def encode_texts(model, texts: list[str], batch_size: int = 64):
    return model.encode(
        texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
    )


def encode_query(model, query: str) -> list[float]:
    """查询侧：统一加检索指令前缀，与建库嵌入保持同一空间。"""
    return model.encode(QUERY_INSTRUCTION + query, normalize_embeddings=True).tolist()
