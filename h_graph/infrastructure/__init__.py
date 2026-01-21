"""
Infrastructure Layer: 入出力・変換

永続化、外部ライブラリへのアダプタ、差分検出などを提供。
"""

from h_graph.infrastructure.persistence.json_serializer import JsonSerializer
from h_graph.infrastructure.adapters.networkx_adapter import NetworkXAdapter
from h_graph.infrastructure.diffing.structural_diff import StructuralDiff, DiffResult

__all__ = [
    "JsonSerializer",
    "NetworkXAdapter",
    "StructuralDiff",
    "DiffResult",
]
