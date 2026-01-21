"""
Isomorphism Service: 同型性判定アルゴリズム

Semantic Hashによる O(1) での同型性判定と、
詳細な構造比較アルゴリズムを提供する。
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING, List, Dict, Optional, Tuple, Set
from enum import Enum, auto

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node


class IsomorphismType(Enum):
    """同型性の種類"""
    IDENTICAL = auto()      # 完全一致（Instance IDも同じ）
    ISOMORPHIC = auto()     # 構造的同型（Semantic Hashが同じ）
    SIMILAR = auto()        # 類似（部分的に一致）
    DIFFERENT = auto()      # 異なる


@dataclass
class IsomorphismResult:
    """同型性判定結果"""
    type: IsomorphismType
    confidence: float  # 0.0 - 1.0
    differences: List[str]  # 差異の説明
    mapping: Optional[Dict[str, str]] = None  # ノードIDのマッピング


class IsomorphismService:
    """
    同型性判定サービス
    
    グラフやノード間の構造的同一性を判定する。
    Semantic Hashを用いた高速判定と、詳細比較を提供。
    """
    
    def check_isomorphism(self, graph1: Graph, graph2: Graph) -> IsomorphismResult:
        """
        2つのグラフの同型性をチェック
        
        Args:
            graph1: 比較対象のグラフ1
            graph2: 比較対象のグラフ2
        
        Returns:
            同型性判定結果
        """
        # 同一インスタンスチェック
        if graph1.instance_id == graph2.instance_id:
            return IsomorphismResult(
                type=IsomorphismType.IDENTICAL,
                confidence=1.0,
                differences=[]
            )
        
        # Semantic Hashによる高速チェック (O(1))
        if graph1.semantic_hash == graph2.semantic_hash:
            return IsomorphismResult(
                type=IsomorphismType.ISOMORPHIC,
                confidence=1.0,
                differences=[]
            )
        
        # 詳細比較
        return self._detailed_comparison(graph1, graph2)
    
    def check_node_isomorphism(self, node1: Node, node2: Node) -> IsomorphismResult:
        """
        2つのノードの同型性をチェック
        
        Args:
            node1: 比較対象のノード1
            node2: 比較対象のノード2
        
        Returns:
            同型性判定結果
        """
        # 同一インスタンスチェック
        if node1.instance_id == node2.instance_id:
            return IsomorphismResult(
                type=IsomorphismType.IDENTICAL,
                confidence=1.0,
                differences=[]
            )
        
        # Semantic Hashによる高速チェック
        if node1.semantic_hash == node2.semantic_hash:
            return IsomorphismResult(
                type=IsomorphismType.ISOMORPHIC,
                confidence=1.0,
                differences=[]
            )
        
        # 詳細比較
        return self._detailed_node_comparison(node1, node2)
    
    def _detailed_comparison(self, graph1: Graph, graph2: Graph) -> IsomorphismResult:
        """詳細なグラフ比較"""
        differences = []
        
        # ノード数の比較
        if graph1.node_count != graph2.node_count:
            differences.append(
                f"ノード数が異なります: {graph1.node_count} vs {graph2.node_count}"
            )
        
        # エッジ数の比較
        if graph1.edge_count != graph2.edge_count:
            differences.append(
                f"エッジ数が異なります: {graph1.edge_count} vs {graph2.edge_count}"
            )
        
        # ノードの構造比較
        node_hashes_1 = set(n.semantic_hash for n in graph1.nodes)
        node_hashes_2 = set(n.semantic_hash for n in graph2.nodes)
        
        only_in_1 = node_hashes_1 - node_hashes_2
        only_in_2 = node_hashes_2 - node_hashes_1
        
        if only_in_1:
            differences.append(f"グラフ1にのみ存在するノード構造: {len(only_in_1)}個")
        if only_in_2:
            differences.append(f"グラフ2にのみ存在するノード構造: {len(only_in_2)}個")
        
        # 類似度を計算
        common = len(node_hashes_1 & node_hashes_2)
        total = len(node_hashes_1 | node_hashes_2)
        confidence = common / total if total > 0 else 0.0
        
        if not differences:
            iso_type = IsomorphismType.ISOMORPHIC
        elif confidence > 0.5:
            iso_type = IsomorphismType.SIMILAR
        else:
            iso_type = IsomorphismType.DIFFERENT
        
        return IsomorphismResult(
            type=iso_type,
            confidence=confidence,
            differences=differences
        )
    
    def _detailed_node_comparison(self, node1: Node, node2: Node) -> IsomorphismResult:
        """詳細なノード比較"""
        differences = []
        
        # 名前の比較
        if node1.name != node2.name:
            differences.append(f"名前が異なります: '{node1.name}' vs '{node2.name}'")
        
        # 役割の比較
        if node1.role != node2.role:
            differences.append(f"役割が異なります: {node1.role.name} vs {node2.role.name}")
        
        # ポート数の比較
        if len(node1.ports) != len(node2.ports):
            differences.append(
                f"ポート数が異なります: {len(node1.ports)} vs {len(node2.ports)}"
            )
        
        # ポートの構造比較
        port_hashes_1 = set(p.semantic_hash for p in node1.ports)
        port_hashes_2 = set(p.semantic_hash for p in node2.ports)
        
        if port_hashes_1 != port_hashes_2:
            differences.append("ポートの構造が異なります")
        
        # 内部グラフの比較
        if node1.inner_graph is not None and node2.inner_graph is not None:
            inner_result = self.check_isomorphism(node1.inner_graph, node2.inner_graph)
            if inner_result.type not in (IsomorphismType.IDENTICAL, IsomorphismType.ISOMORPHIC):
                differences.extend([f"内部: {d}" for d in inner_result.differences])
        elif (node1.inner_graph is None) != (node2.inner_graph is None):
            differences.append("内部グラフの有無が異なります")
        
        # 類似度を計算
        total_items = max(len(node1.ports), len(node2.ports)) + 1  # +1 for name/role
        matching_items = len(port_hashes_1 & port_hashes_2)
        if node1.name == node2.name:
            matching_items += 0.5
        if node1.role == node2.role:
            matching_items += 0.5
        
        confidence = matching_items / total_items if total_items > 0 else 0.0
        
        if not differences:
            iso_type = IsomorphismType.ISOMORPHIC
        elif confidence > 0.5:
            iso_type = IsomorphismType.SIMILAR
        else:
            iso_type = IsomorphismType.DIFFERENT
        
        return IsomorphismResult(
            type=iso_type,
            confidence=confidence,
            differences=differences
        )
    
    def find_matching_nodes(
        self, 
        graph1: Graph, 
        graph2: Graph
    ) -> List[Tuple[Node, Node]]:
        """
        2つのグラフ間で対応するノードを見つける
        
        Args:
            graph1: 比較対象のグラフ1
            graph2: 比較対象のグラフ2
        
        Returns:
            対応するノードのペアのリスト
        """
        matches = []
        
        # Semantic Hashでマッチング
        hash_to_nodes_2: Dict[str, List[Node]] = {}
        for node in graph2.nodes:
            h = node.semantic_hash
            if h not in hash_to_nodes_2:
                hash_to_nodes_2[h] = []
            hash_to_nodes_2[h].append(node)
        
        used_nodes: Set[str] = set()
        
        for node1 in graph1.nodes:
            h = node1.semantic_hash
            if h in hash_to_nodes_2:
                for node2 in hash_to_nodes_2[h]:
                    if node2.instance_id not in used_nodes:
                        matches.append((node1, node2))
                        used_nodes.add(node2.instance_id)
                        break
        
        return matches
    
    def compute_edit_distance(self, graph1: Graph, graph2: Graph) -> int:
        """
        2つのグラフ間の編集距離を計算
        
        Args:
            graph1: 比較対象のグラフ1
            graph2: 比較対象のグラフ2
        
        Returns:
            編集距離（追加・削除・変更の最小回数）
        """
        matches = self.find_matching_nodes(graph1, graph2)
        matched_1 = set(n1.instance_id for n1, _ in matches)
        matched_2 = set(n2.instance_id for _, n2 in matches)
        
        # 追加が必要なノード（graph2にのみ存在）
        additions = sum(1 for n in graph2.nodes if n.instance_id not in matched_2)
        
        # 削除が必要なノード（graph1にのみ存在）
        deletions = sum(1 for n in graph1.nodes if n.instance_id not in matched_1)
        
        # エッジの差分
        edge_hashes_1 = set(e.semantic_hash for e in graph1.edges)
        edge_hashes_2 = set(e.semantic_hash for e in graph2.edges)
        
        edge_additions = len(edge_hashes_2 - edge_hashes_1)
        edge_deletions = len(edge_hashes_1 - edge_hashes_2)
        
        return additions + deletions + edge_additions + edge_deletions
