"""
Structural Diff: ハッシュ不一致時の詳細差分検出

変更前後の Semantic Hash 比較により変更有無を即座に判定し、
構造差分比較により論理的な変更箇所を抽出・可視化する。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Dict, Any, Optional, Set, Tuple
from enum import Enum, auto

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node


class DiffType(Enum):
    """差分の種類"""
    ADDED = auto()      # 追加
    REMOVED = auto()    # 削除
    MODIFIED = auto()   # 変更
    UNCHANGED = auto()  # 変更なし


@dataclass
class DiffEntry:
    """差分エントリ"""
    diff_type: DiffType
    element_type: str  # "node", "edge", "port"
    element_id: str
    element_name: str
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    changes: List[str] = field(default_factory=list)  # 変更内容の説明
    
    @property
    def is_structural(self) -> bool:
        """構造的な変更かどうか"""
        return self.diff_type in {DiffType.ADDED, DiffType.REMOVED}


@dataclass
class DiffResult:
    """差分結果"""
    has_changes: bool
    old_hash: str
    new_hash: str
    entries: List[DiffEntry] = field(default_factory=list)
    summary: str = ""
    
    @property
    def added_count(self) -> int:
        """追加された要素数"""
        return sum(1 for e in self.entries if e.diff_type == DiffType.ADDED)
    
    @property
    def removed_count(self) -> int:
        """削除された要素数"""
        return sum(1 for e in self.entries if e.diff_type == DiffType.REMOVED)
    
    @property
    def modified_count(self) -> int:
        """変更された要素数"""
        return sum(1 for e in self.entries if e.diff_type == DiffType.MODIFIED)
    
    @property
    def node_changes(self) -> List[DiffEntry]:
        """ノードの変更のみ"""
        return [e for e in self.entries if e.element_type == "node"]
    
    @property
    def edge_changes(self) -> List[DiffEntry]:
        """エッジの変更のみ"""
        return [e for e in self.entries if e.element_type == "edge"]
    
    @property
    def port_changes(self) -> List[DiffEntry]:
        """ポートの変更のみ"""
        return [e for e in self.entries if e.element_type == "port"]


class StructuralDiff:
    """
    構造差分検出サービス
    
    2つのグラフ間の構造的な差分を検出し、
    論理的な変更箇所を特定する。
    """
    
    def __init__(self, ignore_position: bool = True, ignore_metadata: bool = False):
        """
        Args:
            ignore_position: 位置の変更を無視するか
            ignore_metadata: メタデータの変更を無視するか
        """
        self._ignore_position = ignore_position
        self._ignore_metadata = ignore_metadata
    
    def diff(self, old_graph: Graph, new_graph: Graph) -> DiffResult:
        """
        2つのグラフの差分を計算
        
        Args:
            old_graph: 変更前のグラフ
            new_graph: 変更後のグラフ
        
        Returns:
            差分結果
        """
        old_hash = old_graph.semantic_hash
        new_hash = new_graph.semantic_hash
        
        # ハッシュが同じなら変更なし
        if old_hash == new_hash:
            return DiffResult(
                has_changes=False,
                old_hash=old_hash,
                new_hash=new_hash,
                summary="変更なし"
            )
        
        entries: List[DiffEntry] = []
        
        # ノードの差分
        entries.extend(self._diff_nodes(old_graph, new_graph))
        
        # エッジの差分
        entries.extend(self._diff_edges(old_graph, new_graph))
        
        # サマリーを生成
        summary = self._generate_summary(entries)
        
        return DiffResult(
            has_changes=True,
            old_hash=old_hash,
            new_hash=new_hash,
            entries=entries,
            summary=summary
        )
    
    def _diff_nodes(self, old_graph: Graph, new_graph: Graph) -> List[DiffEntry]:
        """ノードの差分を計算"""
        entries = []
        
        old_nodes = {n.instance_id: n for n in old_graph.nodes}
        new_nodes = {n.instance_id: n for n in new_graph.nodes}
        
        old_ids = set(old_nodes.keys())
        new_ids = set(new_nodes.keys())
        
        # 追加されたノード
        for node_id in new_ids - old_ids:
            node = new_nodes[node_id]
            entries.append(DiffEntry(
                diff_type=DiffType.ADDED,
                element_type="node",
                element_id=node_id,
                element_name=node.name,
                new_value=self._node_to_dict(node),
                changes=[f"ノード '{node.name}' を追加"]
            ))
        
        # 削除されたノード
        for node_id in old_ids - new_ids:
            node = old_nodes[node_id]
            entries.append(DiffEntry(
                diff_type=DiffType.REMOVED,
                element_type="node",
                element_id=node_id,
                element_name=node.name,
                old_value=self._node_to_dict(node),
                changes=[f"ノード '{node.name}' を削除"]
            ))
        
        # 変更されたノード
        for node_id in old_ids & new_ids:
            old_node = old_nodes[node_id]
            new_node = new_nodes[node_id]
            
            if old_node.semantic_hash != new_node.semantic_hash:
                changes = self._detect_node_changes(old_node, new_node)
                if changes:
                    entries.append(DiffEntry(
                        diff_type=DiffType.MODIFIED,
                        element_type="node",
                        element_id=node_id,
                        element_name=new_node.name,
                        old_value=self._node_to_dict(old_node),
                        new_value=self._node_to_dict(new_node),
                        changes=changes
                    ))
        
        return entries
    
    def _diff_edges(self, old_graph: Graph, new_graph: Graph) -> List[DiffEntry]:
        """エッジの差分を計算"""
        entries = []
        
        old_edges = {e.instance_id: e for e in old_graph.edges}
        new_edges = {e.instance_id: e for e in new_graph.edges}
        
        old_ids = set(old_edges.keys())
        new_ids = set(new_edges.keys())
        
        # 追加されたエッジ
        for edge_id in new_ids - old_ids:
            edge = new_edges[edge_id]
            entries.append(DiffEntry(
                diff_type=DiffType.ADDED,
                element_type="edge",
                element_id=edge_id,
                element_name=f"{edge.source_port.name} -> {edge.target_port.name}",
                new_value=self._edge_to_dict(edge),
                changes=["接続を追加"]
            ))
        
        # 削除されたエッジ
        for edge_id in old_ids - new_ids:
            edge = old_edges[edge_id]
            entries.append(DiffEntry(
                diff_type=DiffType.REMOVED,
                element_type="edge",
                element_id=edge_id,
                element_name=f"{edge.source_port.name} -> {edge.target_port.name}",
                old_value=self._edge_to_dict(edge),
                changes=["接続を削除"]
            ))
        
        # 変更されたエッジ
        for edge_id in old_ids & new_ids:
            old_edge = old_edges[edge_id]
            new_edge = new_edges[edge_id]
            
            if old_edge.semantic_hash != new_edge.semantic_hash:
                changes = self._detect_edge_changes(old_edge, new_edge)
                if changes:
                    entries.append(DiffEntry(
                        diff_type=DiffType.MODIFIED,
                        element_type="edge",
                        element_id=edge_id,
                        element_name=f"{new_edge.source_port.name} -> {new_edge.target_port.name}",
                        old_value=self._edge_to_dict(old_edge),
                        new_value=self._edge_to_dict(new_edge),
                        changes=changes
                    ))
        
        return entries
    
    def _detect_node_changes(self, old_node: Node, new_node: Node) -> List[str]:
        """ノードの変更内容を検出"""
        changes = []
        
        if old_node.name != new_node.name:
            changes.append(f"名前: '{old_node.name}' → '{new_node.name}'")
        
        if old_node.role != new_node.role:
            changes.append(f"役割: {old_node.role.name} → {new_node.role.name}")
        
        if not self._ignore_position:
            if old_node.position != new_node.position:
                changes.append(f"位置を変更")
        
        # ポートの変更
        old_ports = {p.name for p in old_node.ports}
        new_ports = {p.name for p in new_node.ports}
        
        added_ports = new_ports - old_ports
        removed_ports = old_ports - new_ports
        
        if added_ports:
            changes.append(f"ポート追加: {', '.join(added_ports)}")
        if removed_ports:
            changes.append(f"ポート削除: {', '.join(removed_ports)}")
        
        # 内部グラフの変更
        if (old_node.inner_graph is None) != (new_node.inner_graph is None):
            if new_node.inner_graph is not None:
                changes.append("内部グラフを追加")
            else:
                changes.append("内部グラフを削除")
        elif old_node.inner_graph is not None and new_node.inner_graph is not None:
            if old_node.inner_graph.semantic_hash != new_node.inner_graph.semantic_hash:
                changes.append("内部グラフを変更")
        
        return changes
    
    def _detect_edge_changes(self, old_edge, new_edge) -> List[str]:
        """エッジの変更内容を検出"""
        changes = []
        
        if old_edge.edge_type != new_edge.edge_type:
            changes.append(f"タイプ: {old_edge.edge_type.name} → {new_edge.edge_type.name}")
        
        if old_edge.weight != new_edge.weight:
            changes.append(f"重み: {old_edge.weight} → {new_edge.weight}")
        
        if old_edge.delay != new_edge.delay:
            changes.append(f"遅延: {old_edge.delay} → {new_edge.delay}")
        
        if old_edge.phase != new_edge.phase:
            changes.append(f"位相: {old_edge.phase} → {new_edge.phase}")
        
        if old_edge.clock_domain != new_edge.clock_domain:
            changes.append(f"クロック: {old_edge.clock_domain} → {new_edge.clock_domain}")
        
        return changes
    
    def _node_to_dict(self, node: Node) -> Dict[str, Any]:
        """ノードを辞書に変換（差分表示用）"""
        return {
            "name": node.name,
            "role": node.role.name,
            "ports": [p.name for p in node.ports],
            "semantic_hash": node.semantic_hash,
        }
    
    def _edge_to_dict(self, edge) -> Dict[str, Any]:
        """エッジを辞書に変換（差分表示用）"""
        return {
            "source": edge.source_port.name,
            "target": edge.target_port.name,
            "type": edge.edge_type.name,
            "weight": edge.weight,
            "delay": edge.delay,
        }
    
    def _generate_summary(self, entries: List[DiffEntry]) -> str:
        """サマリーを生成"""
        added = sum(1 for e in entries if e.diff_type == DiffType.ADDED)
        removed = sum(1 for e in entries if e.diff_type == DiffType.REMOVED)
        modified = sum(1 for e in entries if e.diff_type == DiffType.MODIFIED)
        
        parts = []
        if added:
            parts.append(f"{added}件追加")
        if removed:
            parts.append(f"{removed}件削除")
        if modified:
            parts.append(f"{modified}件変更")
        
        return ", ".join(parts) if parts else "変更なし"
    
    def format_diff(self, result: DiffResult, verbose: bool = False) -> str:
        """
        差分結果をテキスト形式でフォーマット
        
        Args:
            result: 差分結果
            verbose: 詳細表示するか
        
        Returns:
            フォーマットされたテキスト
        """
        if not result.has_changes:
            return "変更なし"
        
        lines = [
            f"=== 構造差分 ===",
            f"ハッシュ: {result.old_hash[:8]}... → {result.new_hash[:8]}...",
            f"サマリー: {result.summary}",
            ""
        ]
        
        for entry in result.entries:
            symbol = {
                DiffType.ADDED: "+",
                DiffType.REMOVED: "-",
                DiffType.MODIFIED: "~",
                DiffType.UNCHANGED: " "
            }[entry.diff_type]
            
            lines.append(f"[{symbol}] {entry.element_type}: {entry.element_name}")
            
            if verbose:
                for change in entry.changes:
                    lines.append(f"    {change}")
        
        return "\n".join(lines)
