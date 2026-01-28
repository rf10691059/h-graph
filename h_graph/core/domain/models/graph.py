"""
Graph: グラフ（ルートアグリゲート）定義

ノードとエッジを管理するグラフ構造。
階層構造のルートとして機能し、トポロジーの整合性を維持する責務を持つ。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Set, Tuple

from h_graph.core.domain.ids import Identity, SemanticHash, compute_hash
from h_graph.core.domain.models.base import GraphElement
from h_graph.core.domain.models.edge import Edge
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.models.port import Port
from h_graph.core.domain.values.geometry import Point, Size
from h_graph.core.domain.values.types import NodeRole, PortDirection


class Graph(GraphElement):
    """
    グラフ（ルートアグリゲート）
    
    ノードとエッジを管理するグラフ構造。
    階層構造のルートとして機能し、トポロジーの整合性を維持する責務を持つ。
    """
    
    def __init__(
        self,
        name: str = "",
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        super().__init__(identity=identity, metadata=metadata)
        self._name = name
        self._nodes: List[Node] = []
        self._edges: List[Edge] = []
        self._owner_node: Optional[Node] = None

    # ==================== Properties ====================
    
    @property
    def name(self) -> str:
        return self._name
    
    @name.setter
    def name(self, value: str) -> None:
        self._name = value
        self._mark_dirty()
    
    @property
    def nodes(self) -> List[Node]:
        return list(self._nodes)
    
    @property
    def edges(self) -> List[Edge]:
        return list(self._edges)
    
    @property
    def owner_node(self) -> Optional[Node]:
        return self._owner_node
    
    @property
    def is_empty(self) -> bool:
        return not self._nodes and not self._edges

    # ==================== Basic Topological Operations ====================
    
    def add_node(self, node: Node) -> None:
        if node not in self._nodes:
            self._nodes.append(node)
            node._parent = self._owner_node
            self._mark_dirty()
    
    def remove_node(self, node: Node) -> bool:
        if node not in self._nodes:
            return False
        
        # 接続されたエッジをトポロジーから削除
        # コピーリストを使用し、イテレーション中の変更を安全に行う
        connected_edges = self.get_edges_for_node(node)
        for edge in connected_edges:
            self.remove_edge(edge)
        
        self._nodes.remove(node)
        node._parent = None
        self._mark_dirty()
        return True
    
    def add_edge(self, edge: Edge) -> None:
        if edge not in self._edges:
            self._edges.append(edge)
            edge.owner_graph = self
            self._mark_dirty()
    
    def remove_edge(self, edge: Edge) -> bool:
        if edge in self._edges:
            edge.source_port.remove_edge(edge)
            edge.target_port.remove_edge(edge)
            self._edges.remove(edge)
            edge.owner_graph = None
            self._mark_dirty()
            return True
        return False

    def connect(self, source_port: Port, target_port: Port, **kwargs) -> Optional[Edge]:
        """ポート間の接続を確立する（物理層の結線）"""
        if not source_port.is_compatible_with(target_port):
            return None
        
        if not source_port.can_connect() or not target_port.can_connect():
            return None
        
        edge = Edge(source_port=source_port, target_port=target_port, **kwargs)
        self.add_edge(edge)
        return edge

    # ==================== Queries ====================

    def get_node(self, name: str) -> Optional[Node]:
        return next((n for n in self._nodes if n.name == name), None)
    
    def get_node_by_id(self, instance_id: str) -> Optional[Node]:
        return next((n for n in self._nodes if n.instance_id == instance_id), None)
    
    def get_edges_for_node(self, node: Node) -> List[Edge]:
        edges = set()
        for port in node.ports:
            edges.update(port.connected_edges)
        return list(edges)

    def get_incoming_edges(self, node: Node) -> List[Edge]:
        return [e for p in node.input_ports for e in p.connected_edges]
    
    def get_outgoing_edges(self, node: Node) -> List[Edge]:
        return [e for p in node.output_ports for e in p.connected_edges]

    # ==================== Advanced Operations: Grouping ====================


    def group(self, nodes: List[Node], name: str = "Group") -> Optional[Node]:
        """
        指定されたノード群を新たなComposite Nodeにカプセル化する。
        幾何学的な配置計算と、トポロジーの再配線（Rewiring）を行う。
        """
        if not nodes:
            return None
        
        # 検証: 全ノードがこのグラフに属しているか
        if not all(n in self._nodes for n in nodes):
            return None

        # 1. 幾何学的計算と親ノードの生成
        parent_pos, parent_size = self._calculate_bounds(nodes)
        parent_node = Node(name=name, role=NodeRole.COMPOSITE)
        parent_node.position = parent_pos
        parent_node.size = parent_size
        
        # 内部グラフの初期化
        inner_graph = Graph(name=f"{name}_inner")
        parent_node.inner_graph = inner_graph
        
        # 2. エッジの分類 (Internal vs Boundary)
        target_nodes_set = set(nodes)
        internal_edges, input_map, output_map = self._classify_grouping_edges(target_nodes_set)

        # 3. 内部要素の移管 (Ownership Transfer)
        self._transfer_internals(nodes, internal_edges, inner_graph, parent_pos)

        # 4. 境界接続の構築 (Boundary Rewiring)
        # ソートキー関数: ポートのY座標（親ノード内での相対Y座標）
        # _transfer_internals でノード座標は既に親ノード相対に変換されているため、そのまま使用可能
        def get_port_y(port: Port) -> float:
            return port.owner.position.y + port.position.y

        # 入力側のブリッジ作成（Y座標が小さい順＝上から順に作成）
        # これにより親ノードの入力ポートも上から順に配置される
        sorted_inputs = sorted(input_map.keys(), key=get_port_y)
        for port in sorted_inputs:
            edges = input_map[port]
            self._bridge_boundary(
                parent_node=parent_node,
                inner_graph=inner_graph,
                target_internal_port=port,
                external_edges=edges,
                direction=PortDirection.INPUT
            )
        
        # 出力側のブリッジ作成（Y座標が小さい順＝上から順に作成）
        sorted_outputs = sorted(output_map.keys(), key=get_port_y)
        for port in sorted_outputs:
            edges = output_map[port]
            self._bridge_boundary(
                parent_node=parent_node,
                inner_graph=inner_graph,
                target_internal_port=port,
                external_edges=edges,
                direction=PortDirection.OUTPUT
            )

        # 5. 親ノードをグラフに登録
        self.add_node(parent_node)
        return parent_node

    def _calculate_bounds(self, nodes: List[Node]) -> Tuple[Point, Size]:
        """ノード群を包含する矩形領域を計算（選択範囲に一致）"""
        xs = [n.position.x for n in nodes]
        ys = [n.position.y for n in nodes]
        # 右下座標の計算にはwidth/heightが必要
        max_xs = [n.position.x + n.size.width for n in nodes]
        max_ys = [n.position.y + n.size.height for n in nodes]

        min_x, min_y = min(xs), min(ys)
        max_x, max_y = max(max_xs), max(max_ys)
        
        # マージンなしで選択範囲に一致
        width = max_x - min_x
        height = max_y - min_y
        
        return Point(min_x, min_y), Size(width, height)

    def _classify_grouping_edges(self, nodes_set: Set[Node]) -> Tuple[List[Edge], Dict[Port, List[Edge]], Dict[Port, List[Edge]]]:
        """
        エッジを「完全内部」「外部からの流入」「外部への流出」に分類する
        Returns:
            (internal_edges, input_map, output_map)
        """
        internal_edges = []
        input_map: Dict[Port, List[Edge]] = {}
        output_map: Dict[Port, List[Edge]] = {}
        
        # 関連する全エッジを収集
        seen_edges = set()
        for node in nodes_set:
            seen_edges.update(self.get_edges_for_node(node))
            
        for edge in seen_edges:
            s_owner = edge.source_port.owner
            t_owner = edge.target_port.owner
            
            is_source_in = s_owner in nodes_set
            is_target_in = t_owner in nodes_set
            
            if is_source_in and is_target_in:
                internal_edges.append(edge)
            elif not is_source_in and is_target_in:
                # 外部 -> 内部 (Input)
                target = edge.target_port
                if target not in input_map:
                    input_map[target] = []
                input_map[target].append(edge)
            elif is_source_in and not is_target_in:
                # 内部 -> 外部 (Output)
                source = edge.source_port
                if source not in output_map:
                    output_map[source] = []
                output_map[source].append(edge)
                
        return internal_edges, input_map, output_map

    def _transfer_internals(self, nodes: List[Node], edges: List[Edge], inner_graph: Graph, parent_pos: Point) -> None:
        """ノードとエッジの所有権を内部グラフへ移動し、座標を相対化する"""
        # エッジの移動
        for edge in edges:
            if edge in self._edges:
                self._edges.remove(edge)
                inner_graph.add_edge(edge)
        
        # ノードの移動と座標変換
        for node in nodes:
            if node in self._nodes:
                self._nodes.remove(node)
                # グローバル座標 -> 親ノード相対座標
                node.position = Point(node.position.x - parent_pos.x, node.position.y - parent_pos.y)
                inner_graph.add_node(node)

    def _bridge_boundary(
        self, 
        parent_node: Node, 
        inner_graph: Graph, 
        target_internal_port: Port, 
        external_edges: List[Edge], 
        direction: PortDirection
    ) -> None:
        """
        外部と内部をつなぐ境界（Interface NodeとParent Port）を構築し、配線を行う。
        Input/Output共通ロジック。
        """
        # 元のポート名（内部ポート名）
        original_name = target_internal_port.name
        port_type = target_internal_port.port_type
        
        # 1. 親ノード上のポート作成（名前衝突の回避）
        unique_name = original_name
        counter = 1
        while parent_node.get_port(unique_name) is not None:
            unique_name = f"{original_name}_{counter}"
            counter += 1
            
        parent_port = parent_node.create_port(unique_name, direction=direction, port_type=port_type)
        
        # 2. Interface Node の解決 (検索 or 作成)
        if_node = self._ensure_interface_node(inner_graph, parent_port, direction, target_internal_port.owner.position)
        
        # Interface Node上の適切な接続ポートを取得
        required_if_dir = PortDirection.OUTPUT if direction == PortDirection.INPUT else PortDirection.INPUT
        if_port = next((p for p in if_node.ports if p.name == unique_name and p.direction == required_if_dir), None)
        
        if not if_port:
            if_port = if_node.create_port(unique_name, direction=required_if_dir, port_type=port_type, multiplicity=999)

        # 3. エッジの再配線
        # 修正: 接続順序を「再接続(解放) -> 新規接続」の順に行うことで、Multiplicity=1のポート詰まりを防ぐ
        for original_edge in external_edges:
            # グラフの管理リストから先に削除（完全削除ではなく、リストからの除外）
            if original_edge in self._edges:
                self._edges.remove(original_edge)

            # エッジタイプを保存
            e_type = original_edge.edge_type

            if direction == PortDirection.INPUT:
                # Case: [External] -> [Internal]
                external_source = original_edge.source_port
                
                # A. 内部エッジ化 (Delegation Edge)
                # [External] -> [Internal] を [Interface] -> [Internal] に変更
                # 重要: これにより external_source の接続スロットが解放される
                original_edge.reconnect(new_source=if_port)
                
                # B. 外部グラフ側の接続 (Bridge Edge)
                # [External] -> [Parent]
                self.connect(external_source, parent_port, edge_type=e_type)

            else:
                # Case: [Internal] -> [External]
                external_target = original_edge.target_port
                
                # A. 内部エッジ化 (Delegation Edge)
                # [Internal] -> [External] を [Internal] -> [Interface] に変更
                # 重要: これにより external_target の接続スロットが解放される
                original_edge.reconnect(new_target=if_port)
                
                # B. 外部グラフ側の接続 (Bridge Edge)
                # [Parent] -> [External]
                self.connect(parent_port, external_target, edge_type=e_type)
            
            # 内部グラフに登録
            inner_graph.add_edge(original_edge)

    def _ensure_interface_node(
        self, 
        graph: Graph, 
        parent_port: Port, 
        direction: PortDirection, 
        reference_pos: Point
    ) -> Node:
        """バインドされたInterface Nodeを取得、なければ作成する"""
        
        # Sceneの命名規則に合わせてノード名を決定
        if_node_name = f"IF_{parent_port.name}"
        
        # 既存検索: IDバインディングまたは名前で検索
        for n in graph.nodes:
            # メタデータでの一致確認
            if n.metadata.get("bound_port_id") == parent_port.instance_id:
                return n
            # 名前での一致確認 (Sceneが既に作成していた場合など)
            if n.name == if_node_name and n.role == NodeRole.INTERFACE:
                # 念のためIDバインドを更新しておく
                n.set_metadata("bound_port_id", parent_port.instance_id)
                return n
        
        # 新規作成
        # Scene.py の _ensure_interface_nodes とロジックを統一
        role_dir_str = "input" if direction == PortDirection.INPUT else "output"
        
        if_node = Node(name=if_node_name, role=NodeRole.INTERFACE)
        
        # Sceneが必要とするメタデータを設定
        if_node.set_metadata("interface_direction", role_dir_str)
        if_node.set_metadata("interface_port_name", parent_port.name)
        
        # Domainが必要とするメタデータを設定
        if_node.set_metadata("bound_port_id", parent_port.instance_id)
        
        # 配置決定: 元グラフの左右に配置
        # INPUTは左側（元グラフの左外側）、OUTPUTは右側（元グラフの右外側）
        if direction == PortDirection.INPUT:
            # 元グラフの左側に配置（元グラフから9px左）
            x_pos = -90
        else:
            # 元グラフの右側に配置
            if graph.owner_node:
                x_pos = graph.owner_node.size.width + 50
            else:
                x_pos = 450
        # Y座標は参照ノードのY座標に合わせると自然に見える
        if_node.position = Point(x_pos, reference_pos.y)
        if_node.size = Size(40, 40)
        
        graph.add_node(if_node)
        return if_node

    # ==================== Advanced Operations: Ungrouping ====================

    def ungroup(self, node: Node) -> bool:
        """
        Composite Nodeを解除し、内部グラフを展開する。
        トポロジーの短絡（Short-circuiting）処理を行う。
        """
        if not node.is_composite or node.inner_graph is None:
            return False
        
        if node not in self._nodes:
            return False
        
        inner_graph = node.inner_graph
        
        # 1. 境界を越えるエッジの解決 (Short-circuit)
        # 親ポートを経由しているパスを見つけ、直接接続に戻す
        self._resolve_ungrouping_connections(node, inner_graph)

        # 2. 内部要素の昇格 (Promotion)
        # ノードの移動
        for inner_node in list(inner_graph.nodes):
            # Interface Nodeは展開時に消滅させる（あるいは設定により維持も考えられるが、通常は消す）
            if inner_node.role == NodeRole.INTERFACE:
                continue
            
            # 内部グラフから削除し、現在のグラフへ追加
            # 座標は親ノードの絶対座標を加算して復元
            inner_graph._nodes.remove(inner_node)
            inner_node.position = Point(
                inner_node.position.x + node.position.x, 
                inner_node.position.y + node.position.y
            )
            self.add_node(inner_node)

        # エッジの移動
        for inner_edge in list(inner_graph.edges):
            # Interface Nodeに接続されていたエッジは、上のresolve処理でバイパスされているはずなので
            # ここでは純粋な内部エッジのみを移動対象とする
            s_owner = inner_edge.source_port.owner
            t_owner = inner_edge.target_port.owner
            
            if s_owner.role != NodeRole.INTERFACE and t_owner.role != NodeRole.INTERFACE:
                inner_graph._edges.remove(inner_edge)
                self.add_edge(inner_edge)

        # 3. 親ノードの削除
        # これにより、親ポートに接続されていた一時的なエッジもクリーンアップされる
        self.remove_node(node)
        
        return True

    def _resolve_ungrouping_connections(self, parent_node: Node, inner_graph: Graph) -> None:
        """
        Ungroup時に [外部] -> (Parent) -> [内部] の接続を [外部] -> [内部] に直結させる。
        """
        for parent_port in parent_node.ports:
            external_edges = parent_port.connected_edges
            
            # 親ポートに対応する内部Interface Nodeを探す
            interface_node = next(
                (n for n in inner_graph.nodes 
                 if n.metadata.get("bound_port_id") == parent_port.instance_id), 
                None
            )
            
            if not interface_node:
                continue

            # Interface Nodeに接続されている内部エッジを取得
            internal_edges = inner_graph.get_edges_for_node(interface_node)
            
            # クロス積で接続を復元
            for ext_edge in external_edges:
                for int_edge in internal_edges:
                    # Case A: [外部] -> (Parent In) ... (If Out) -> [内部]
                    if (ext_edge.target_port == parent_port and 
                        int_edge.source_port.owner == interface_node):
                        self.connect(ext_edge.source_port, int_edge.target_port)
                        
                    # Case B: [内部] -> (If In) ... (Parent Out) -> [外部]
                    elif (int_edge.target_port.owner == interface_node and 
                          ext_edge.source_port == parent_port):
                        self.connect(int_edge.source_port, ext_edge.target_port)

    # ==================== Utilities ====================

    def compute_hash_data(self) -> str:
        node_hashes = sorted([n.semantic_hash for n in self._nodes])
        edge_hashes = sorted([e.semantic_hash for e in self._edges])
        return json.dumps({"name": self._name, "nodes": node_hashes, "edges": edge_hashes}, sort_keys=True)
    
    def update_hash(self) -> SemanticHash:
        for item in self._nodes + self._edges:
            if item.is_dirty:
                item.update_hash()
        
        new_hash = compute_hash(self.compute_hash_data())
        self._identity = self._identity.with_updated_hash(new_hash)
        self._clear_dirty()
        return new_hash
    
    def clone(self) -> Graph:
        # Deep Copy Implementation
        cloned = Graph(name=self._name, identity=Identity.from_copy(self._identity), metadata=dict(self._metadata))
        
        node_map = {}
        port_map = {}
        
        for node in self._nodes:
            c_node = node.clone()
            cloned.add_node(c_node)
            node_map[node.instance_id] = c_node
            for op, cp in zip(node.ports, c_node.ports):
                port_map[op.instance_id] = cp
                
        for edge in self._edges:
            s_id, t_id = edge.source_port.instance_id, edge.target_port.instance_id
            if s_id in port_map and t_id in port_map:
                cloned.add_edge(edge.clone(new_source=port_map[s_id], new_target=port_map[t_id]))
                
        return cloned

    def clear(self) -> None:
        """全要素を削除し、初期状態に戻す"""
        for edge in list(self._edges):
            self.remove_edge(edge)
        for node in list(self._nodes):
            self.remove_node(node)

    def __repr__(self) -> str:
        return f"Graph(name='{self._name}', nodes={len(self._nodes)}, edges={len(self._edges)})"