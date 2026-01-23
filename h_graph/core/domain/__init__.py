"""
Domain Layer: エンティティとValue Objectsの定義

このモジュールはグラフ構造のコアドメインモデルを提供する。

- ids: 3層ID体系 (InstanceID, SourceID, SemanticHash)
- models: エンティティ (Node, Edge, Port, Graph)
- values: Value Objects (幾何学的型, 列挙型)
"""

from h_graph.core.domain.ids import (
    Identity,
    InstanceID,
    SemanticHash,
    SourceID,
    compute_hash,
    generate_instance_id,
    generate_source_id,
)
from h_graph.core.domain.models import (
    Edge,
    Graph,
    GraphElement,
    Identifiable,
    Node,
    Port,
)
from h_graph.core.domain.values import (
    EdgeType,
    NodeRole,
    Point,
    PortDirection,
    PortType,
    Rect,
    Size,
    ValidationLevel,
)

__all__ = [
    # IDs
    "Identity",
    "InstanceID",
    "SemanticHash",
    "SourceID",
    "compute_hash",
    "generate_instance_id",
    "generate_source_id",
    # Models
    "Edge",
    "Graph",
    "GraphElement",
    "Identifiable",
    "Node",
    "Port",
    # Values - Types
    "EdgeType",
    "NodeRole",
    "PortDirection",
    "PortType",
    "ValidationLevel",
    # Values - Geometry
    "Point",
    "Rect",
    "Size",
]
