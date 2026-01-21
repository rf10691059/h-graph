"""
Merkle Hash Service: ハッシュ計算ロジック

Pythonの hashlib を使用し、決定論的なハッシュ計算を行う。
辞書のキーでソートしてからハッシュ化することで、順序によるハッシュのブレを防ぐ。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, List, Dict, Any, Optional
import hashlib
import json

from h_graph.core.domain.ids import SemanticHash

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node


class MerkleHashService:
    """
    Merkle Hash計算サービス
    
    グラフ構造のハッシュを決定論的に計算する。
    変更があった場合、影響を受けるノードのパス上の全ハッシュを再計算する。
    """
    
    def __init__(self, algorithm: str = "sha256"):
        """
        Args:
            algorithm: ハッシュアルゴリズム（デフォルト: sha256）
        """
        self._algorithm = algorithm
        self._truncate_length = 16  # ハッシュ値の切り詰め長
    
    def compute_hash(self, data: str) -> SemanticHash:
        """
        文字列からハッシュを計算
        
        Args:
            data: ハッシュ対象の文字列
        
        Returns:
            計算されたSemantic Hash
        """
        h = hashlib.new(self._algorithm)
        h.update(data.encode('utf-8'))
        return SemanticHash(h.hexdigest()[:self._truncate_length])
    
    def compute_dict_hash(self, data: Dict[str, Any]) -> SemanticHash:
        """
        辞書からハッシュを計算（キーでソート）
        
        Args:
            data: ハッシュ対象の辞書
        
        Returns:
            計算されたSemantic Hash
        """
        # キーでソートしてJSON化することで決定論的なハッシュを実現
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        return self.compute_hash(json_str)
    
    def compute_list_hash(self, items: List[str]) -> SemanticHash:
        """
        文字列リストからハッシュを計算（ソート済み）
        
        Args:
            items: ハッシュ対象の文字列リスト
        
        Returns:
            計算されたSemantic Hash
        """
        sorted_items = sorted(items)
        combined = "|".join(sorted_items)
        return self.compute_hash(combined)
    
    def compute_node_hash(self, node: Node) -> SemanticHash:
        """
        ノードのハッシュを計算
        
        Args:
            node: ハッシュ対象のノード
        
        Returns:
            計算されたSemantic Hash
        """
        # ポートのハッシュを収集
        port_hashes = sorted([p.semantic_hash for p in node.ports])
        
        # 子ノードのハッシュを収集
        child_hashes = []
        if node.inner_graph is not None:
            child_hashes = sorted([n.semantic_hash for n in node.inner_graph.nodes])
        
        data = {
            "name": node.name,
            "role": node.role.name,
            "ports": port_hashes,
            "children": child_hashes,
        }
        
        return self.compute_dict_hash(data)
    
    def compute_graph_hash(self, graph: Graph) -> SemanticHash:
        """
        グラフのハッシュを計算
        
        Args:
            graph: ハッシュ対象のグラフ
        
        Returns:
            計算されたSemantic Hash
        """
        node_hashes = sorted([n.semantic_hash for n in graph.nodes])
        edge_hashes = sorted([e.semantic_hash for e in graph.edges])
        
        data = {
            "name": graph.name,
            "nodes": node_hashes,
            "edges": edge_hashes,
        }
        
        return self.compute_dict_hash(data)
    
    def update_graph_hashes(self, graph: Graph) -> SemanticHash:
        """
        グラフ全体のハッシュを再計算（Merkle Tree方式）
        
        ボトムアップで全ての要素のハッシュを更新する。
        
        Args:
            graph: ハッシュを更新するグラフ
        
        Returns:
            グラフのルートハッシュ
        """
        return graph.update_hash()
    
    def update_dirty_hashes(self, graph: Graph) -> List[str]:
        """
        ダーティフラグが立っている要素のみハッシュを更新
        
        Args:
            graph: ハッシュを更新するグラフ
        
        Returns:
            更新されたInstance IDのリスト
        """
        updated_ids = []
        
        def update_node(node: Node):
            if node.is_dirty:
                # 子要素を先に更新
                for port in node.ports:
                    if port.is_dirty:
                        port.update_hash()
                        updated_ids.append(port.instance_id)
                
                if node.inner_graph is not None:
                    update_graph(node.inner_graph)
                
                node.update_hash()
                updated_ids.append(node.instance_id)
        
        def update_graph(g: Graph):
            for node in g.nodes:
                update_node(node)
            
            for edge in g.edges:
                if edge.is_dirty:
                    edge.update_hash()
                    updated_ids.append(edge.instance_id)
            
            if g.is_dirty:
                g.update_hash()
                updated_ids.append(g.instance_id)
        
        update_graph(graph)
        return updated_ids
    
    def verify_hash(self, graph: Graph) -> bool:
        """
        グラフのハッシュが正しいかを検証
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            ハッシュが正しければTrue
        """
        # 現在のハッシュを保存
        current_hash = graph.semantic_hash
        
        # 再計算
        computed_hash = self.compute_graph_hash(graph)
        
        return current_hash == computed_hash
    
    def get_hash_tree(self, graph: Graph) -> Dict[str, Any]:
        """
        グラフのハッシュツリーを取得
        
        Args:
            graph: 対象のグラフ
        
        Returns:
            ハッシュツリーの辞書表現
        """
        def node_to_tree(node: Node) -> Dict[str, Any]:
            tree = {
                "id": node.instance_id,
                "name": node.name,
                "hash": node.semantic_hash,
                "ports": [
                    {"id": p.instance_id, "name": p.name, "hash": p.semantic_hash}
                    for p in node.ports
                ],
            }
            
            if node.inner_graph is not None:
                tree["inner_graph"] = graph_to_tree(node.inner_graph)
            
            return tree
        
        def graph_to_tree(g: Graph) -> Dict[str, Any]:
            return {
                "id": g.instance_id,
                "name": g.name,
                "hash": g.semantic_hash,
                "nodes": [node_to_tree(n) for n in g.nodes],
                "edges": [
                    {"id": e.instance_id, "hash": e.semantic_hash}
                    for e in g.edges
                ],
            }
        
        return graph_to_tree(graph)
