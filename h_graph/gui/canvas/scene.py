"""
GraphScene: グラフ用シーン

エッジ接続・ノード内部表示対応。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, Dict, List
from PySide6.QtWidgets import QGraphicsScene
from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QPainter, QColor, QBrush

from h_graph.gui.items import NodeItem, EdgeItem, PortItem, TempEdgeItem, BoundaryPortItem

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph

from h_graph.core.domain.values.types import PortDirection


class GraphScene(QGraphicsScene):
    """グラフ用シーン - エッジ接続・ノード内部表示対応"""
    
    # シグナル
    node_added = Signal(object)
    node_removed = Signal(object)
    edge_added = Signal(object)
    edge_removed = Signal(object)
    selection_changed = Signal()
    enter_node_requested = Signal(object)
    graph_modified = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(-5000, -5000, 10000, 10000)
        self.setBackgroundBrush(QBrush(QColor("#1E1E1E")))
        
        self._graph: Optional[Graph] = None
        self._node_items: Dict[str, NodeItem] = {}
        self._edge_items: Dict[str, EdgeItem] = {}
        
        # 接続モード
        self._connecting = False
        self._connection_start: Optional[PortItem] = None
        self._temp_edge: Optional[TempEdgeItem] = None
        self._highlighted_ports: List[PortItem] = []
        
        # エッジ付け替えモード
        self._reconnecting = False
        self._reconnect_edge: Optional[EdgeItem] = None
        self._reconnect_endpoint: Optional[str] = None
        
        # 境界ポートマーカー
        self._boundary_items: List[BoundaryPortItem] = []
        self._parent_node: Optional[object] = None
        
        self.selectionChanged.connect(self._on_selection_changed)
    
    def _on_selection_changed(self):
        """選択変更時のハンドラ"""
        self.selection_changed.emit()
    
    # ==================== グラフ管理 ====================
    
    def set_graph(self, graph: Graph, parent_node=None):
        """グラフをセット"""
        self._cancel_connection()
        self.clear()
        self._graph = graph
        self._node_items.clear()
        self._edge_items.clear()
        self._boundary_items.clear()
        self._parent_node = parent_node
        
        # 親ノードがある場合、Interface Nodeを確保
        if parent_node:
            self._ensure_interface_nodes(graph, parent_node)
        
        for node in graph.nodes:
            self._add_node_item(node)
        
        for edge in graph.edges:
            self._add_edge_item(edge)
    
    def _ensure_interface_nodes(self, graph: Graph, parent_node):
        """親ノードのポートに対応するInterface Nodeを内部グラフに確保
        
        Interface Node方式:
        - 親ノードの各ポートに対応した特別なノードを内部グラフに作成
        - 内部グラフはこれらのInterface Nodeを端として「閉じた」構造になる
        - Interface Nodeは永続化され、階層移動しても消えない
        """
        from h_graph import Node, Port, Point
        from h_graph.core.domain.values.types import NodeRole
        
        input_ports = [p for p in parent_node.ports if p.direction == PortDirection.INPUT]
        output_ports = [p for p in parent_node.ports if p.direction == PortDirection.OUTPUT]
        
        # 既存のInterface Nodeを検索
        existing_interfaces = {}
        for node in list(graph.nodes):
            if node.role == NodeRole.INTERFACE:
                # Interface Nodeは name が "IF_<ポート名>" の形式
                if node.name.startswith("IF_"):
                    port_name = node.name[3:]  # "IF_" を除去
                    existing_interfaces[port_name] = node
        
        # 入力ポート用のInterface Node（内部では出力として機能）
        for i, port in enumerate(input_ports):
            if port.name not in existing_interfaces:
                interface_node = Node(
                    name=f"IF_{port.name}",
                    role=NodeRole.INTERFACE,
                    position=Point(-150, i * 100)
                )
                # 入力ポートのInterface Nodeは、内部グラフに対して出力を提供
                interface_node.add_port(Port(
                    name=port.name,
                    direction=PortDirection.OUTPUT
                ))
                interface_node.metadata["interface_port_name"] = port.name
                interface_node.metadata["interface_direction"] = "input"
                graph.add_node(interface_node)
        
        # 出力ポート用のInterface Node（内部では入力として機能）
        for i, port in enumerate(output_ports):
            if port.name not in existing_interfaces:
                interface_node = Node(
                    name=f"IF_{port.name}",
                    role=NodeRole.INTERFACE,
                    position=Point(400, i * 100)
                )
                # 出力ポートのInterface Nodeは、内部グラフから入力を受け取る
                interface_node.add_port(Port(
                    name=port.name,
                    direction=PortDirection.INPUT
                ))
                interface_node.metadata["interface_port_name"] = port.name
                interface_node.metadata["interface_direction"] = "output"
                graph.add_node(interface_node)
    
    def refresh_all_node_styles(self):
        """全ノードのスタイルをリフレッシュ"""
        for node_item in self._node_items.values():
            node_item.refresh_style()
    
    def _rebuild_node_item(self, old_item: NodeItem):
        """ノードアイテムを再構築（ポート変更後に呼ぶ）- エッジ接続を維持"""
        node = old_item.node
        pos = old_item.pos()
        was_selected = old_item.isSelected()
        
        edge_connections = []
        for port_id, port_item in old_item.port_items.items():
            for edge_item in port_item.edges[:]:
                port = port_item.port
                if edge_item.source_port is port_item:
                    edge_connections.append((edge_item, True, port.name))
                elif edge_item.target_port is port_item:
                    edge_connections.append((edge_item, False, port.name))
        
        self.removeItem(old_item)
        
        new_item = NodeItem(node)
        new_item.setPos(pos)
        new_item.setSelected(was_selected)
        self.addItem(new_item)
        self._node_items[node.instance_id] = new_item
        
        for edge_item, is_source, port_name in edge_connections:
            new_port_item = None
            for port in node.ports:
                if port.name == port_name:
                    new_port_item = new_item.get_port_item(port.instance_id)
                    break
            
            if new_port_item:
                if is_source:
                    if edge_item in edge_item.source_port.edges:
                        edge_item.source_port.edges.remove(edge_item)
                    edge_item.source_port = new_port_item
                    new_port_item.edges.append(edge_item)
                else:
                    if edge_item in edge_item.target_port.edges:
                        edge_item.target_port.edges.remove(edge_item)
                    edge_item.target_port = new_port_item
                    new_port_item.edges.append(edge_item)
                edge_item.update_path()
            else:
                self._remove_edge_item(edge_item)
        
        return new_item
    
    def _add_node_item(self, node) -> NodeItem:
        """ノードアイテムを追加"""
        item = NodeItem(node)
        self.addItem(item)
        self._node_items[node.instance_id] = item
        return item
    
    def _add_edge_item(self, edge) -> Optional[EdgeItem]:
        """エッジアイテムを追加"""
        source_node = edge.source_port.owner
        target_node = edge.target_port.owner
        
        if source_node is None or target_node is None:
            return None
        
        source_node_item = self._node_items.get(source_node.instance_id)
        target_node_item = self._node_items.get(target_node.instance_id)
        
        if source_node_item is None or target_node_item is None:
            return None
        
        source_port_item = source_node_item.get_port_item(edge.source_port.instance_id)
        target_port_item = target_node_item.get_port_item(edge.target_port.instance_id)
        
        if source_port_item is None or target_port_item is None:
            return None
        
        item = EdgeItem(edge, source_port_item, target_port_item)
        self.addItem(item)
        self._edge_items[edge.instance_id] = item
        return item
    
    def add_node(self, node) -> NodeItem:
        """ノードを追加してアイテムを返す"""
        if self._graph:
            self._graph.add_node(node)
        item = self._add_node_item(node)
        self.node_added.emit(node)
        return item
    
    def get_node_item(self, node_id: str) -> Optional[NodeItem]:
        """ノードアイテムを取得"""
        return self._node_items.get(node_id)
    
    # ==================== ノード内部表示 ====================
    
    def request_enter_node(self, node_item: NodeItem):
        """ノード内部表示をリクエスト"""
        self.enter_node_requested.emit(node_item.node)
    
    # ==================== エッジ接続機能 ====================
    
    def start_connection(self, port_item: PortItem):
        """接続開始"""
        self._connecting = True
        self._connection_start = port_item
        
        is_output = port_item.port.direction == PortDirection.OUTPUT
        self._temp_edge = TempEdgeItem(port_item, is_output)
        self.addItem(self._temp_edge)
        
        self._highlight_valid_targets(port_item)
    
    def update_connection(self, scene_pos: QPointF):
        """接続中のエッジを更新"""
        if self._connecting and self._temp_edge:
            self._temp_edge.update_end(scene_pos)
    
    def update_temp_edge_for_node(self, node_item):
        """ノードが移動したときにTempEdgeを更新"""
        if self._temp_edge:
            self._temp_edge.update_path()
    
    def finish_connection(self, scene_pos: QPointF):
        """接続を完了またはキャンセル"""
        if not self._connecting:
            return
        
        target_port = self._find_port_at(scene_pos)
        
        if target_port and target_port in self._highlighted_ports:
            self._complete_connection(target_port)
        else:
            self._cancel_connection()
    
    def _find_port_at(self, scene_pos: QPointF) -> Optional[PortItem]:
        """指定位置のポートを探す（境界ポートは除外）"""
        items = self.items(scene_pos)
        for item in items:
            if isinstance(item, PortItem):
                if hasattr(item, 'is_boundary') and item.is_boundary:
                    continue
                return item
        
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                port_pos = port_item.center_scene_pos()
                dist = (port_pos - scene_pos).manhattanLength()
                if dist < 20:
                    return port_item
        
        return None
    
    def _highlight_valid_targets(self, source_port: PortItem):
        """接続可能なポートをハイライト（境界ポートは除外）"""
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                if hasattr(port_item, 'is_boundary') and port_item.is_boundary:
                    continue
                if source_port.can_connect_to(port_item):
                    port_item.set_valid_target(True)
                    self._highlighted_ports.append(port_item)
    
    def _reset_port_highlights(self):
        """ポートのハイライトをリセット"""
        for port_item in self._highlighted_ports:
            port_item.reset_style()
        self._highlighted_ports.clear()
    
    def _cancel_connection(self):
        """接続をキャンセル"""
        if self._temp_edge:
            self.removeItem(self._temp_edge)
            self._temp_edge = None
        self._connecting = False
        self._connection_start = None
        self._reset_port_highlights()
    
    def _complete_connection(self, target_port: PortItem):
        """接続を完了"""
        if not self._connection_start or not self._graph:
            self._cancel_connection()
            return
        
        source_port = self._connection_start
        
        from h_graph import Edge
        
        if source_port.port.direction == PortDirection.OUTPUT:
            edge = Edge(
                source_port=source_port.port,
                target_port=target_port.port
            )
        else:
            edge = Edge(
                source_port=target_port.port,
                target_port=source_port.port
            )
        
        self._graph.add_edge(edge)
        edge_item = self._add_edge_item(edge)
        
        if edge_item:
            self.edge_added.emit(edge)
        
        self._cancel_connection()
    
    # ==================== エッジ付け替え機能 ====================
    
    def start_edge_reconnection(self, edge_item: EdgeItem, endpoint: str):
        """エッジの付け替えを開始"""
        self._reconnecting = True
        self._reconnect_edge = edge_item
        self._reconnect_endpoint = endpoint
        
        if endpoint == 'source':
            fixed_port = edge_item.target_port
            is_output = False
        else:
            fixed_port = edge_item.source_port
            is_output = True
        
        self._temp_edge = TempEdgeItem(fixed_port, is_output)
        self.addItem(self._temp_edge)
        
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                if endpoint == 'source':
                    # 出力ポートを探す（既に接続されているものは除外）
                    if (port_item.port.direction == PortDirection.OUTPUT and
                        port_item.node_item is not fixed_port.node_item and
                        not port_item.is_already_connected()):
                        port_item.set_valid_target(True)
                        self._highlighted_ports.append(port_item)
                else:
                    # 入力ポートを探す（既に接続されているものは除外）
                    if (port_item.port.direction == PortDirection.INPUT and
                        port_item.node_item is not fixed_port.node_item and
                        not port_item.is_already_connected()):
                        port_item.set_valid_target(True)
                        self._highlighted_ports.append(port_item)
    
    def update_edge_reconnection(self, scene_pos: QPointF):
        """エッジ付け替え中の更新"""
        if self._reconnecting and self._temp_edge:
            self._temp_edge.update_end(scene_pos)
    
    def finish_edge_reconnection(self, scene_pos: QPointF):
        """エッジ付け替えを完了"""
        if not self._reconnecting or not self._reconnect_edge:
            self._cancel_reconnection()
            return
        
        target_port = self._find_port_at(scene_pos)
        
        if target_port and target_port in self._highlighted_ports:
            old_edge = self._reconnect_edge
            endpoint = self._reconnect_endpoint
            
            self._remove_edge_item(old_edge)
            
            from h_graph import Edge
            if endpoint == 'source':
                new_edge = Edge(
                    source_port=target_port.port,
                    target_port=old_edge.target_port.port
                )
            else:
                new_edge = Edge(
                    source_port=old_edge.source_port.port,
                    target_port=target_port.port
                )
            
            if self._graph:
                self._graph.add_edge(new_edge)
            edge_item = self._add_edge_item(new_edge)
            if edge_item:
                self.edge_added.emit(new_edge)
        
        self._cancel_reconnection()
    
    def _cancel_reconnection(self):
        """エッジ付け替えをキャンセル"""
        if self._temp_edge:
            self.removeItem(self._temp_edge)
            self._temp_edge = None
        self._reconnecting = False
        self._reconnect_edge = None
        self._reconnect_endpoint = None
        self._reset_port_highlights()
    
    # ==================== 削除機能 ====================
    
    def remove_selected(self):
        """選択されたアイテムを削除（Interface Nodeは削除不可）"""
        from h_graph.core.domain.values.types import NodeRole
        
        for item in self.selectedItems():
            if isinstance(item, NodeItem):
                # Interface Nodeは削除不可
                if item.node.role == NodeRole.INTERFACE:
                    continue
                
                for port_item in item.port_items.values():
                    for edge_item in port_item.edges[:]:
                        self._remove_edge_item(edge_item)
                
                if self._graph:
                    self._graph.remove_node(item.node)
                if item.node.instance_id in self._node_items:
                    del self._node_items[item.node.instance_id]
                self.removeItem(item)
                self.node_removed.emit(item.node)
            
            elif isinstance(item, EdgeItem):
                self._remove_edge_item(item)
    
    def _remove_edge_item(self, edge_item: EdgeItem):
        """エッジアイテムを削除"""
        if edge_item in edge_item.source_port.edges:
            edge_item.source_port.edges.remove(edge_item)
        if edge_item in edge_item.target_port.edges:
            edge_item.target_port.edges.remove(edge_item)
        
        if self._graph:
            self._graph.remove_edge(edge_item.edge)
        
        if edge_item.edge.instance_id in self._edge_items:
            del self._edge_items[edge_item.edge.instance_id]
        
        self.removeItem(edge_item)
        self.edge_removed.emit(edge_item.edge)
    
    # ==================== キーイベント ====================
    
    def keyPressEvent(self, event):
        """キー押下"""
        if event.key() == Qt.Key.Key_Escape:
            if self._connecting:
                self._cancel_connection()
                return
            if self._reconnecting:
                self._cancel_reconnection()
                return
        super().keyPressEvent(event)
    
    # ==================== 描画 ====================
    
    def drawBackground(self, painter: QPainter, rect):
        """背景にグリッドを描画"""
        super().drawBackground(painter, rect)
        
        grid_size = 20
        grid_color = QColor("#2A2A2A")
        major_grid_color = QColor("#3A3A3A")
        
        left = int(rect.left()) - (int(rect.left()) % grid_size)
        top = int(rect.top()) - (int(rect.top()) % grid_size)
        
        painter.setPen(grid_color)
        for x in range(int(left), int(rect.right()), grid_size):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(int(top), int(rect.bottom()), grid_size):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
        
        major_size = grid_size * 5
        left = int(rect.left()) - (int(rect.left()) % major_size)
        top = int(rect.top()) - (int(rect.top()) % major_size)
        
        painter.setPen(major_grid_color)
        for x in range(int(left), int(rect.right()), major_size):
            painter.drawLine(x, int(rect.top()), x, int(rect.bottom()))
        for y in range(int(top), int(rect.bottom()), major_size):
            painter.drawLine(int(rect.left()), y, int(rect.right()), y)
