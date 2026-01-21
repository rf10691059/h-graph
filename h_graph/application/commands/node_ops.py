"""
Node Operations: ノード操作コマンド

ノードの追加、削除、変更、グループ化などの操作。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Any

from h_graph.application.commands.base import Command, CommandResult
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.ids import Identity

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph


class AddNodeCommand(Command):
    """ノード追加コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        node: Node,
        description: str = "ノードを追加"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            node: 追加するノード
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._node = node
    
    @property
    def node(self) -> Node:
        """追加されるノード"""
        return self._node
    
    def _do_execute(self) -> CommandResult:
        """ノードを追加"""
        self._graph.add_node(self._node)
        return CommandResult.ok(
            f"ノード '{self._node.name}' を追加しました",
            data={"node_id": self._node.instance_id}
        )
    
    def _do_undo(self) -> CommandResult:
        """ノードを削除（追加を取り消し）"""
        if self._graph.remove_node(self._node):
            return CommandResult.ok(f"ノード '{self._node.name}' の追加を取り消しました")
        return CommandResult.fail("ノードの削除に失敗しました")


class RemoveNodeCommand(Command):
    """ノード削除コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        node: Node,
        description: str = "ノードを削除"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            node: 削除するノード
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._node = node
        self._connected_edges: List[Any] = []
        self._node_index: int = -1
    
    @property
    def node(self) -> Node:
        """削除されるノード"""
        return self._node
    
    def _save_snapshot(self) -> None:
        """削除前の状態を保存"""
        # ノードのインデックスを保存
        try:
            self._node_index = self._graph.nodes.index(self._node)
        except ValueError:
            self._node_index = -1
        
        # 接続されているエッジを保存
        self._connected_edges = self._graph.get_edges_for_node(self._node)
    
    def _do_execute(self) -> CommandResult:
        """ノードを削除"""
        if self._graph.remove_node(self._node):
            return CommandResult.ok(
                f"ノード '{self._node.name}' を削除しました",
                data={"node_id": self._node.instance_id}
            )
        return CommandResult.fail("ノードの削除に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """ノードを復元（削除を取り消し）"""
        # ノードを復元
        self._graph.add_node(self._node)
        
        # エッジを復元
        for edge in self._connected_edges:
            self._graph.add_edge(edge)
        
        return CommandResult.ok(f"ノード '{self._node.name}' を復元しました")


class ModifyNodeCommand(Command):
    """ノード属性変更コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        node: Node,
        changes: Dict[str, Any],
        description: str = "ノードを変更"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            node: 変更するノード
            changes: 変更内容（属性名: 新しい値）
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._node = node
        self._changes = changes
        self._old_values: Dict[str, Any] = {}
    
    @property
    def node(self) -> Node:
        """変更されるノード"""
        return self._node
    
    def _save_snapshot(self) -> None:
        """変更前の値を保存"""
        for key in self._changes:
            if hasattr(self._node, key):
                self._old_values[key] = getattr(self._node, key)
    
    def _do_execute(self) -> CommandResult:
        """ノードの属性を変更"""
        for key, value in self._changes.items():
            if hasattr(self._node, key):
                setattr(self._node, key, value)
            else:
                return CommandResult.fail(f"不明な属性: {key}")
        
        return CommandResult.ok(
            f"ノード '{self._node.name}' を変更しました",
            data={"changes": self._changes}
        )
    
    def _do_undo(self) -> CommandResult:
        """属性を元に戻す"""
        for key, value in self._old_values.items():
            setattr(self._node, key, value)
        
        return CommandResult.ok(f"ノード '{self._node.name}' の変更を取り消しました")
    
    def can_merge(self, other: Command) -> bool:
        """同じノードへの連続した変更はマージ可能"""
        if isinstance(other, ModifyNodeCommand):
            return other._node == self._node
        return False
    
    def merge(self, other: Command) -> Optional[Command]:
        """変更をマージ"""
        if not self.can_merge(other):
            return None
        
        assert isinstance(other, ModifyNodeCommand)
        
        # 変更内容をマージ
        merged_changes = dict(self._changes)
        merged_changes.update(other._changes)
        
        return ModifyNodeCommand(
            self._graph,
            self._node,
            merged_changes,
            description=f"ノード '{self._node.name}' を変更"
        )


class GroupNodesCommand(Command):
    """ノードグループ化コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        nodes: List[Node],
        group_name: str = "Group",
        description: str = "ノードをグループ化"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            nodes: グループ化するノード群
            group_name: グループノードの名前
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._nodes = list(nodes)
        self._group_name = group_name
        self._group_node: Optional[Node] = None
        self._original_positions: Dict[str, Any] = {}
    
    @property
    def nodes(self) -> List[Node]:
        """グループ化されるノード群"""
        return list(self._nodes)
    
    @property
    def group_node(self) -> Optional[Node]:
        """作成されたグループノード"""
        return self._group_node
    
    def _save_snapshot(self) -> None:
        """元の位置を保存"""
        for node in self._nodes:
            self._original_positions[node.instance_id] = {
                "position": node.position,
                "parent": node.parent
            }
    
    def _do_execute(self) -> CommandResult:
        """ノードをグループ化"""
        self._group_node = self._graph.group(self._nodes, self._group_name)
        
        if self._group_node is not None:
            return CommandResult.ok(
                f"{len(self._nodes)}個のノードをグループ化しました",
                data={"group_id": self._group_node.instance_id}
            )
        return CommandResult.fail("グループ化に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """グループを解除"""
        if self._group_node is None:
            return CommandResult.fail("グループノードが存在しません")
        
        if self._graph.ungroup(self._group_node):
            self._group_node = None
            return CommandResult.ok("グループ化を取り消しました")
        return CommandResult.fail("グループ解除に失敗しました")


class UngroupNodeCommand(Command):
    """ノードグループ解除コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        group_node: Node,
        description: str = "グループを解除"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            group_node: 解除するグループノード
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._group_node = group_node
        self._inner_nodes: List[Node] = []
        self._group_snapshot: Optional[Node] = None
    
    @property
    def group_node(self) -> Node:
        """解除されるグループノード"""
        return self._group_node
    
    def _save_snapshot(self) -> None:
        """グループの状態を保存"""
        if self._group_node.inner_graph is not None:
            self._inner_nodes = list(self._group_node.inner_graph.nodes)
        self._group_snapshot = self._group_node.clone()
    
    def _do_execute(self) -> CommandResult:
        """グループを解除"""
        if self._graph.ungroup(self._group_node):
            return CommandResult.ok(
                f"グループ '{self._group_node.name}' を解除しました"
            )
        return CommandResult.fail("グループ解除に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """グループを復元"""
        if self._group_snapshot is None:
            return CommandResult.fail("スナップショットがありません")
        
        # グループを再作成
        new_group = self._graph.group(self._inner_nodes, self._group_node.name)
        if new_group is not None:
            return CommandResult.ok("グループを復元しました")
        return CommandResult.fail("グループ復元に失敗しました")
