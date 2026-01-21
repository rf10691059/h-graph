"""
Graph: ルートアグリゲート

ノードとエッジを管理するグラフ構造。
階層構造を持ち、各ノードは内部にグラフを持つことができる。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, Dict, Any, List, Iterator, Set, Tuple
import json

from h_graph.core.domain.ids import Identity, SemanticHash, compute_hash
from h_graph.core.domain.models.base import GraphElement
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.models.edge import Edge
from h_graph.core.domain.models.port import Port

if TYPE_CHECKING:
    pass


class Graph(GraphElement):
    """
    グラフ（ルートアグリゲート）
    
    ノードとエッジを管理するグラフ構造。
    階層構造のルートとして機能し、全ての変更を追跡する。
    
    Attributes:
        name: グラフ名
        nodes: ノードのリスト
        edges: エッジのリスト
    """
    
    def __init__(
        self,
        name: str = "",
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            name: グラフ名
            identity: Identity（省略時は自動生成）
            metadata: 追加のメタデータ
        """
        super().__init__(identity=identity, metadata=metadata)
        self._name = name
        self._nodes: List[Node] = []
        self._edges: List[Edge] = []
        self._owner_node: Optional[Node] = None  # このグラフを内包するノード
    
    @property
    def name(self) -> str:
        """グラフ名を取得"""
        return self._name
    
    @name.setter
    def name(self, value: str) -> None:
        """グラフ名を設定"""
        self._name = value
        self._mark_dirty()
    
    @property
    def nodes(self) -> List[Node]:
        """ノードのリストを取得"""
        return list(self._nodes)
    
    @property
    def edges(self) -> List[Edge]:
        """エッジのリストを取得"""
        return list(self._edges)
    
    @property
    def owner_node(self) -> Optional[Node]:
        """このグラフを内包するノードを取得"""
        return self._owner_node
    
    @property
    def node_count(self) -> int:
        """ノード数を取得"""
        return len(self._nodes)
    
    @property
    def edge_count(self) -> int:
        """エッジ数を取得"""
        return len(self._edges)
    
    @property
    def is_empty(self) -> bool:
        """空かどうか"""
        return len(self._nodes) == 0 and len(self._edges) == 0
    
    # ==================== ノード操作 ====================
    
    def add_node(self, node: Node) -> None:
        """
        ノードを追加
        
        Args:
            node: 追加するノード
        """
        if node not in self._nodes:
            self._nodes.append(node)
            node._parent = self._owner_node
            self._mark_dirty()
    
    def remove_node(self, node: Node) -> bool:
        """
        ノードを削除（関連するエッジも削除）
        
        Args:
            node: 削除するノード
        
        Returns:
            削除に成功したかどうか
        """
        if node not in self._nodes:
            return False
        
        # ノードのポートに接続されているエッジを削除
        for port in node.ports:
            for edge in list(port.connected_edges):
                self.remove_edge(edge)
        
        self._nodes.remove(node)
        node._parent = None
        self._mark_dirty()
        return True
    
    def get_node(self, name: str) -> Optional[Node]:
        """
        名前でノードを取得
        
        Args:
            name: ノード名
        
        Returns:
            ノード（見つからない場合はNone）
        """
        for node in self._nodes:
            if node.name == name:
                return node
        return None
    
    def get_node_by_id(self, instance_id: str) -> Optional[Node]:
        """
        Instance IDでノードを取得
        
        Args:
            instance_id: Instance ID
        
        Returns:
            ノード（見つからない場合はNone）
        """
        for node in self._nodes:
            if node.instance_id == instance_id:
                return node
        return None
    
    def find_nodes(self, predicate) -> List[Node]:
        """
        条件に一致するノードを検索
        
        Args:
            predicate: 条件関数
        
        Returns:
            条件に一致するノードのリスト
        """
        return [node for node in self._nodes if predicate(node)]
    
    # ==================== エッジ操作 ====================
    
    def add_edge(self, edge: Edge) -> None:
        """
        エッジを追加
        
        Args:
            edge: 追加するエッジ
        """
        if edge not in self._edges:
            self._edges.append(edge)
            edge.owner_graph = self
            self._mark_dirty()
    
    def remove_edge(self, edge: Edge) -> bool:
        """
        エッジを削除
        
        Args:
            edge: 削除するエッジ
        
        Returns:
            削除に成功したかどうか
        """
        if edge in self._edges:
            edge.source_port.remove_edge(edge)
            edge.target_port.remove_edge(edge)
            self._edges.remove(edge)
            edge.owner_graph = None
            self._mark_dirty()
            return True
        return False
    
    def connect(self, source_port: Port, target_port: Port, **kwargs) -> Optional[Edge]:
        """
        2つのポートを接続
        
        Args:
            source_port: 接続元ポート
            target_port: 接続先ポート
            **kwargs: エッジのパラメータ
        
        Returns:
            作成されたエッジ（接続不可の場合はNone）
        """
        if not source_port.is_compatible_with(target_port):
            return None
        
        if not source_port.can_connect() or not target_port.can_connect():
            return None
        
        edge = Edge(source_port=source_port, target_port=target_port, **kwargs)
        self.add_edge(edge)
        return edge
    
    def disconnect(self, source_port: Port, target_port: Port) -> bool:
        """
        2つのポート間のエッジを削除
        
        Args:
            source_port: 接続元ポート
            target_port: 接続先ポート
        
        Returns:
            削除に成功したかどうか
        """
        for edge in list(self._edges):
            if edge.source_port == source_port and edge.target_port == target_port:
                return self.remove_edge(edge)
        return False
    
    def get_edges_for_node(self, node: Node) -> List[Edge]:
        """
        ノードに接続されているエッジを取得
        
        Args:
            node: ノード
        
        Returns:
            エッジのリスト
        """
        result = []
        for port in node.ports:
            result.extend(port.connected_edges)
        return list(set(result))  # 重複を除去
    
    def get_incoming_edges(self, node: Node) -> List[Edge]:
        """
        ノードへの入力エッジを取得
        
        Args:
            node: ノード
        
        Returns:
            入力エッジのリスト
        """
        result = []
        for port in node.input_ports:
            result.extend(port.connected_edges)
        return result
    
    def get_outgoing_edges(self, node: Node) -> List[Edge]:
        """
        ノードからの出力エッジを取得
        
        Args:
            node: ノード
        
        Returns:
            出力エッジのリスト
        """
        result = []
        for port in node.output_ports:
            result.extend(port.connected_edges)
        return result
    
    # ==================== グラフ解析 ====================
    
    def get_neighbors(self, node: Node) -> List[Node]:
        """
        隣接ノードを取得
        
        Args:
            node: ノード
        
        Returns:
            隣接ノードのリスト
        """
        neighbors: Set[Node] = set()
        for edge in self.get_edges_for_node(node):
            if edge.source_port.owner != node:
                if edge.source_port.owner:
                    neighbors.add(edge.source_port.owner)
            if edge.target_port.owner != node:
                if edge.target_port.owner:
                    neighbors.add(edge.target_port.owner)
        return list(neighbors)
    
    def get_source_nodes(self) -> List[Node]:
        """
        ソースノード（入力エッジを持たないノード）を取得
        
        Returns:
            ソースノードのリスト
        """
        return [n for n in self._nodes if len(self.get_incoming_edges(n)) == 0]
    
    def get_sink_nodes(self) -> List[Node]:
        """
        シンクノード（出力エッジを持たないノード）を取得
        
        Returns:
            シンクノードのリスト
        """
        return [n for n in self._nodes if len(self.get_outgoing_edges(n)) == 0]
    
    def topological_sort(self) -> Optional[List[Node]]:
        """
        トポロジカルソート
        
        Returns:
            ソートされたノードのリスト（循環がある場合はNone）
        """
        in_degree: Dict[Node, int] = {n: 0 for n in self._nodes}
        
        for edge in self._edges:
            target_owner = edge.target_port.owner
            if target_owner in in_degree:
                in_degree[target_owner] += 1
        
        queue = [n for n in self._nodes if in_degree[n] == 0]
        result = []
        
        while queue:
            node = queue.pop(0)
            result.append(node)
            
            for edge in self.get_outgoing_edges(node):
                target_owner = edge.target_port.owner
                if target_owner:
                    in_degree[target_owner] -= 1
                    if in_degree[target_owner] == 0:
                        queue.append(target_owner)
        
        if len(result) != len(self._nodes):
            return None  # 循環が存在
        
        return result
    
    def has_cycle(self) -> bool:
        """
        循環が存在するかチェック
        
        Returns:
            循環が存在すればTrue
        """
        return self.topological_sort() is None
    
    # ==================== 階層操作 ====================
    
    def group(self, nodes: List[Node], name: str = "Group") -> Optional[Node]:
        """
        ノード群を新たな親ノードへ統合（Grouping）
        
        Args:
            nodes: 統合するノード群
            name: 新しい親ノードの名前
        
        Returns:
            作成された親ノード（失敗時はNone）
        """
        if not nodes:
            return None
        
        # 全てのノードがこのグラフに属しているかチェック
        for node in nodes:
            if node not in self._nodes:
                return None
        
        # 新しい親ノードを作成
        from h_graph.core.domain.values.types import NodeRole
        parent_node = Node(name=name, role=NodeRole.COMPOSITE)
        inner_graph = Graph(name=f"{name}_inner")
        parent_node.inner_graph = inner_graph
        
        # 外部接続を収集
        external_edges: List[Tuple[Edge, bool]] = []  # (edge, is_incoming)
        internal_nodes_set = set(nodes)
        
        for node in nodes:
            for edge in self.get_edges_for_node(node):
                source_owner = edge.source_port.owner
                target_owner = edge.target_port.owner
                
                is_source_internal = source_owner in internal_nodes_set
                is_target_internal = target_owner in internal_nodes_set
                
                if is_source_internal and not is_target_internal:
                    # 出力エッジ
                    external_edges.append((edge, False))
                elif not is_source_internal and is_target_internal:
                    # 入力エッジ
                    external_edges.append((edge, True))
        
        # ノードを内部グラフに移動
        for node in nodes:
            self._nodes.remove(node)
            inner_graph.add_node(node)
        
        # 外部接続用のポートを親ノードに作成し、再配線
        port_counter = {"in": 0, "out": 0}
        for edge, is_incoming in external_edges:
            if is_incoming:
                port_name = f"in_{port_counter['in']}"
                port_counter['in'] += 1
                new_port = parent_node.create_port(
                    port_name, 
                    direction=edge.target_port.direction
                )
                # エッジを親ノードのポートに再配線
                edge.reconnect(new_target=new_port)
            else:
                port_name = f"out_{port_counter['out']}"
                port_counter['out'] += 1
                new_port = parent_node.create_port(
                    port_name,
                    direction=edge.source_port.direction
                )
                edge.reconnect(new_source=new_port)
        
        self.add_node(parent_node)
        return parent_node
    
    def ungroup(self, node: Node) -> bool:
        """
        親ノードを削除し、内部グラフを展開（Ungrouping）
        
        Args:
            node: 分解するノード
        
        Returns:
            成功したかどうか
        """
        if not node.is_composite or node.inner_graph is None:
            return False
        
        if node not in self._nodes:
            return False
        
        inner_graph = node.inner_graph
        
        # 内部ノードを現在のグラフに移動
        for inner_node in list(inner_graph.nodes):
            inner_graph._nodes.remove(inner_node)
            self.add_node(inner_node)
        
        # 親ノードのポートに接続されているエッジを再配線
        # TODO: 内部グラフの境界ポートとの再配線ロジック
        
        # 親ノードを削除
        self.remove_node(node)
        
        return True
    
    # ==================== ハッシュ計算 ====================
    
    def compute_hash_data(self) -> str:
        """ハッシュ計算用のデータ文字列を生成"""
        node_hashes = sorted([n.semantic_hash for n in self._nodes])
        edge_hashes = sorted([e.semantic_hash for e in self._edges])
        
        data = {
            "name": self._name,
            "nodes": node_hashes,
            "edges": edge_hashes,
        }
        return json.dumps(data, sort_keys=True)
    
    def update_hash(self) -> SemanticHash:
        """ハッシュを再計算（Merkle Tree）"""
        # まず子要素のハッシュを更新
        for node in self._nodes:
            if node.is_dirty:
                node.update_hash()
        
        for edge in self._edges:
            if edge.is_dirty:
                edge.update_hash()
        
        # 自身のハッシュを計算
        hash_data = self.compute_hash_data()
        new_hash = compute_hash(hash_data)
        self._identity = self._identity.with_updated_hash(new_hash)
        self._clear_dirty()
        return new_hash
    
    # ==================== 複製 ====================
    
    def clone(self) -> Graph:
        """
        グラフの複製を作成
        
        Returns:
            複製されたグラフ
        """
        cloned = Graph(
            name=self._name,
            identity=Identity.from_copy(self._identity),
            metadata=dict(self._metadata)
        )
        
        # ノードIDのマッピング
        node_map: Dict[str, Node] = {}
        port_map: Dict[str, Port] = {}
        
        # ノードを複製
        for node in self._nodes:
            cloned_node = node.clone()
            cloned.add_node(cloned_node)
            node_map[node.instance_id] = cloned_node
            
            # ポートのマッピング
            for orig_port, cloned_port in zip(node.ports, cloned_node.ports):
                port_map[orig_port.instance_id] = cloned_port
        
        # エッジを複製
        for edge in self._edges:
            source_id = edge.source_port.instance_id
            target_id = edge.target_port.instance_id
            
            if source_id in port_map and target_id in port_map:
                cloned_edge = edge.clone(
                    new_source=port_map[source_id],
                    new_target=port_map[target_id]
                )
                cloned.add_edge(cloned_edge)
        
        return cloned
    
    def clear(self) -> None:
        """グラフをクリア"""
        for edge in list(self._edges):
            self.remove_edge(edge)
        for node in list(self._nodes):
            self.remove_node(node)
    
    def __repr__(self) -> str:
        return f"Graph(name='{self._name}', nodes={len(self._nodes)}, edges={len(self._edges)})"
