"""
Application Layer: ユースケース制御

Command Pattern によるUndo/Redo、履歴管理、テンプレートレジストリを提供。
"""

from h_graph.application.commands.base import Command, CommandResult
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
)
from h_graph.application.history import UndoStack, HistoryEntry
from h_graph.application.registry import TemplateRegistry

__all__ = [
    "Command",
    "CommandResult",
    "AddNodeCommand",
    "RemoveNodeCommand",
    "ModifyNodeCommand",
    "GroupNodesCommand",
    "UngroupNodeCommand",
    "ConnectCommand",
    "DisconnectCommand",
    "UndoStack",
    "HistoryEntry",
    "TemplateRegistry",
]
