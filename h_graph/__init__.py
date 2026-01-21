"""
H-Graph: 階層型グラフ編集エンジン

構成管理と数学的追跡可能性を両立したグラフ編集フレームワーク。
"""

__version__ = "0.1.0"

# Core Domain - IDs
from h_graph.core.domain.ids import (
    Identity,
    InstanceID,
    SourceID,
    SemanticHash,
)

# Core Domain - Value Objects
from h_graph.core.domain.values.types import (
    PortDirection,
    PortType,
    NodeRole,
    EdgeType,
    ValidationLevel,
)
from h_graph.core.domain.values.geometry import Point, Size, Rect

# Core Domain - Models
from h_graph.core.domain.models.port import Port
from h_graph.core.domain.models.edge import Edge
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.models.graph import Graph

# Core Services
from h_graph.core.services.merkle import MerkleHashService
from h_graph.core.services.validation import ValidationService, ValidationResult, ValidationIssue
from h_graph.core.services.isomorphism import IsomorphismService, IsomorphismResult

# Core Events
from h_graph.core.events.signals import Signal, GraphEvent, GraphEventEmitter

# Application Layer
from h_graph.application.commands.base import Command, CompositeCommand
from h_graph.application.commands.node_ops import (
    AddNodeCommand,
    RemoveNodeCommand,
    ModifyNodeCommand,
    GroupNodesCommand,
    UngroupNodeCommand,
)
from h_graph.application.commands.conn_ops import (
    ConnectCommand,
    DisconnectCommand,
    ReconnectCommand,
)
from h_graph.application.history import UndoStack, HistoryEntry, LineageTracker
from h_graph.application.registry import TemplateRegistry, TemplateEntry

# Infrastructure Layer
from h_graph.infrastructure.persistence.json_serializer import JsonSerializer
from h_graph.infrastructure.adapters.networkx_adapter import NetworkXAdapter
from h_graph.infrastructure.diffing.structural_diff import (
    StructuralDiff,
    DiffResult,
    DiffEntry,
    DiffType,
)

__all__ = [
    # Version
    "__version__",
    
    # IDs
    "Identity",
    "InstanceID",
    "SourceID",
    "SemanticHash",
    
    # Types
    "PortDirection",
    "PortType",
    "NodeRole",
    "EdgeType",
    "ValidationLevel",
    
    # Geometry
    "Point",
    "Size",
    "Rect",
    
    # Models
    "Port",
    "Edge",
    "Node",
    "Graph",
    
    # Services
    "MerkleHashService",
    "ValidationService",
    "ValidationResult",
    "ValidationIssue",
    "IsomorphismService",
    "IsomorphismResult",
    
    # Events
    "Signal",
    "GraphEvent",
    "GraphEventEmitter",
    
    # Commands
    "Command",
    "CompositeCommand",
    "AddNodeCommand",
    "RemoveNodeCommand",
    "ModifyNodeCommand",
    "GroupNodesCommand",
    "UngroupNodeCommand",
    "ConnectCommand",
    "DisconnectCommand",
    "ReconnectCommand",
    
    # History
    "UndoStack",
    "HistoryEntry",
    "LineageTracker",
    
    # Registry
    "TemplateRegistry",
    "TemplateEntry",
    
    # Infrastructure
    "JsonSerializer",
    "NetworkXAdapter",
    "StructuralDiff",
    "DiffResult",
    "DiffEntry",
    "DiffType",
]
