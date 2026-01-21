"""
Connection Operations: 接続操作コマンド

エッジの追加、削除などの接続操作。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, Dict, Any

from h_graph.application.commands.base import Command, CommandResult
from h_graph.core.domain.models.edge import Edge
from h_graph.core.domain.models.port import Port

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph


class ConnectCommand(Command):
    """接続コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        source_port: Port,
        target_port: Port,
        edge_kwargs: Optional[Dict[str, Any]] = None,
        description: str = "ポートを接続"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            source_port: 接続元ポート
            target_port: 接続先ポート
            edge_kwargs: エッジの追加パラメータ
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._source_port = source_port
        self._target_port = target_port
        self._edge_kwargs = edge_kwargs or {}
        self._created_edge: Optional[Edge] = None
    
    @property
    def source_port(self) -> Port:
        """接続元ポート"""
        return self._source_port
    
    @property
    def target_port(self) -> Port:
        """接続先ポート"""
        return self._target_port
    
    @property
    def created_edge(self) -> Optional[Edge]:
        """作成されたエッジ"""
        return self._created_edge
    
    def _do_execute(self) -> CommandResult:
        """ポートを接続"""
        # 互換性チェック
        if not self._source_port.is_compatible_with(self._target_port):
            return CommandResult.fail("ポート間に互換性がありません")
        
        # 接続可能かチェック
        if not self._source_port.can_connect():
            return CommandResult.fail(
                f"ポート '{self._source_port.name}' は接続上限に達しています"
            )
        
        if not self._target_port.can_connect():
            return CommandResult.fail(
                f"ポート '{self._target_port.name}' は接続上限に達しています"
            )
        
        # 接続を作成
        self._created_edge = self._graph.connect(
            self._source_port,
            self._target_port,
            **self._edge_kwargs
        )
        
        if self._created_edge is not None:
            src_name = self._source_port.name
            tgt_name = self._target_port.name
            return CommandResult.ok(
                f"'{src_name}' と '{tgt_name}' を接続しました",
                data={"edge_id": self._created_edge.instance_id}
            )
        return CommandResult.fail("接続の作成に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """接続を解除"""
        if self._created_edge is None:
            return CommandResult.fail("接続が存在しません")
        
        if self._graph.remove_edge(self._created_edge):
            edge = self._created_edge
            self._created_edge = None
            return CommandResult.ok("接続を解除しました")
        return CommandResult.fail("接続の解除に失敗しました")


class DisconnectCommand(Command):
    """切断コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        edge: Edge,
        description: str = "接続を解除"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            edge: 削除するエッジ
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._edge = edge
        self._edge_snapshot: Optional[Dict[str, Any]] = None
    
    @property
    def edge(self) -> Edge:
        """削除されるエッジ"""
        return self._edge
    
    def _save_snapshot(self) -> None:
        """エッジの情報を保存"""
        self._edge_snapshot = {
            "source_port": self._edge.source_port,
            "target_port": self._edge.target_port,
            "edge_type": self._edge.edge_type,
            "weight": self._edge.weight,
            "delay": self._edge.delay,
            "phase": self._edge.phase,
            "clock_domain": self._edge.clock_domain,
            "identity": self._edge.identity,
            "metadata": dict(self._edge.metadata),
        }
    
    def _do_execute(self) -> CommandResult:
        """接続を解除"""
        if self._graph.remove_edge(self._edge):
            return CommandResult.ok("接続を解除しました")
        return CommandResult.fail("接続の解除に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """接続を復元"""
        if self._edge_snapshot is None:
            return CommandResult.fail("スナップショットがありません")
        
        # エッジを再作成
        from h_graph.core.domain.ids import Identity
        
        restored_edge = Edge(
            source_port=self._edge_snapshot["source_port"],
            target_port=self._edge_snapshot["target_port"],
            edge_type=self._edge_snapshot["edge_type"],
            weight=self._edge_snapshot["weight"],
            delay=self._edge_snapshot["delay"],
            phase=self._edge_snapshot["phase"],
            clock_domain=self._edge_snapshot["clock_domain"],
            identity=Identity.from_copy(self._edge_snapshot["identity"]),
            metadata=self._edge_snapshot["metadata"],
        )
        
        self._graph.add_edge(restored_edge)
        self._edge = restored_edge
        
        return CommandResult.ok("接続を復元しました")


class ReconnectCommand(Command):
    """再接続コマンド"""
    
    def __init__(
        self,
        graph: Graph,
        edge: Edge,
        new_source: Optional[Port] = None,
        new_target: Optional[Port] = None,
        description: str = "接続を変更"
    ):
        """
        Args:
            graph: 操作対象のグラフ
            edge: 再接続するエッジ
            new_source: 新しい接続元ポート（省略時は変更なし）
            new_target: 新しい接続先ポート（省略時は変更なし）
            description: コマンドの説明
        """
        super().__init__(graph, description)
        self._edge = edge
        self._new_source = new_source
        self._new_target = new_target
        self._old_source: Optional[Port] = None
        self._old_target: Optional[Port] = None
    
    def _save_snapshot(self) -> None:
        """元の接続を保存"""
        self._old_source = self._edge.source_port
        self._old_target = self._edge.target_port
    
    def _do_execute(self) -> CommandResult:
        """接続を変更"""
        if self._edge.reconnect(self._new_source, self._new_target):
            return CommandResult.ok("接続を変更しました")
        return CommandResult.fail("接続の変更に失敗しました")
    
    def _do_undo(self) -> CommandResult:
        """接続を元に戻す"""
        if self._edge.reconnect(self._old_source, self._old_target):
            return CommandResult.ok("接続の変更を取り消しました")
        return CommandResult.fail("接続の復元に失敗しました")
