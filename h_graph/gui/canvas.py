"""
Graph Canvas: グラフを描画するキャンバス

機能:
- ピンチズーム・二本指スクロール対応
- ポートからドラッグでエッジ接続
- ノードダブルクリックで内部グラフ表示
- 境界ポートの編集
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, Dict
from PySide6.QtWidgets import (
    QGraphicsScene, QGraphicsView, QMenu, QApplication, QMessageBox,
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QDialogButtonBox, QComboBox, QGroupBox
)
from PySide6.QtCore import Qt, QPointF, Signal, QEvent
from PySide6.QtGui import (
    QPainter, QColor, QBrush, QWheelEvent, QMouseEvent, QKeyEvent,
    QNativeGestureEvent
)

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
    enter_node_requested = Signal(object)  # ノード内部表示リクエスト
    graph_modified = Signal(str)  # グラフが変更された（説明付き）
    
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
        self._highlighted_ports: list[PortItem] = []
        
        # エッジ付け替えモード
        self._reconnecting = False
        self._reconnect_edge: Optional[EdgeItem] = None
        self._reconnect_endpoint: Optional[str] = None  # 'source' or 'target'
        
        # 境界ポートマーカー
        self._boundary_items: list = []
        self._parent_node: Optional[object] = None  # 親ノードへの参照
        
        # 選択変更をシグナルに接続
        self.selectionChanged.connect(self._on_selection_changed)
    
    def _on_selection_changed(self):
        """選択変更時のハンドラ"""
        self.selection_changed.emit()
    
    def set_graph(self, graph: Graph, parent_node=None):
        """グラフをセット"""
        self._cancel_connection()
        self.clear()
        self._graph = graph
        self._node_items.clear()
        self._edge_items.clear()
        self._boundary_items.clear()
        self._parent_node = parent_node
        
        # ノードを追加
        for node in graph.nodes:
            self._add_node_item(node)
        
        # エッジを追加
        for edge in graph.edges:
            self._add_edge_item(edge)
        
        # 親ノードがある場合、境界ポートマーカーを表示
        if parent_node:
            self._add_boundary_markers(parent_node)
    
    def _add_boundary_markers(self, parent_node):
        """親ノードのポートを境界マーカーとして表示"""
        input_ports = [p for p in parent_node.ports if p.direction == PortDirection.INPUT]
        output_ports = [p for p in parent_node.ports if p.direction == PortDirection.OUTPUT]
        
        # 入力ポート（左側に配置）
        for i, port in enumerate(input_ports):
            item = BoundaryPortItem(port, is_input=True, parent_node_name=parent_node.name)
            item.setPos(-200, i * 70)
            self.addItem(item)
            self._boundary_items.append(item)
        
        # 出力ポート（右側に配置）
        for i, port in enumerate(output_ports):
            item = BoundaryPortItem(port, is_input=False, parent_node_name=parent_node.name)
            item.setPos(500, i * 70)
            self.addItem(item)
            self._boundary_items.append(item)
    
    def refresh_all_node_styles(self):
        """全ノードのスタイルをリフレッシュ"""
        for node_item in self._node_items.values():
            node_item.refresh_style()
    
    def _rebuild_node_item(self, old_item: NodeItem):
        """ノードアイテムを再構築（ポート変更後に呼ぶ）- エッジ接続を維持"""
        node = old_item.node
        pos = old_item.pos()
        was_selected = old_item.isSelected()
        
        # 既存のエッジ接続情報を保存（ポート名ベースで）
        edge_connections = []  # [(edge_item, is_source, port_name)]
        for port_id, port_item in old_item.port_items.items():
            for edge_item in port_item.edges[:]:
                port = port_item.port
                if edge_item.source_port is port_item:
                    edge_connections.append((edge_item, True, port.name))
                elif edge_item.target_port is port_item:
                    edge_connections.append((edge_item, False, port.name))
        
        # 古いアイテムを削除（エッジアイテムは保持）
        self.removeItem(old_item)
        
        # 新しいアイテムを作成
        new_item = NodeItem(node)
        new_item.setPos(pos)
        new_item.setSelected(was_selected)
        self.addItem(new_item)
        self._node_items[node.instance_id] = new_item
        
        # エッジを新しいポートアイテムに再接続
        for edge_item, is_source, port_name in edge_connections:
            # ポート名で新しいポートアイテムを探す
            new_port_item = None
            for port in node.ports:
                if port.name == port_name:
                    new_port_item = new_item.get_port_item(port.instance_id)
                    break
            
            if new_port_item:
                # エッジを新しいポートに接続
                if is_source:
                    # 古いポートアイテムからエッジを削除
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
                # ポートが見つからない場合はエッジを削除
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
    
    # ==================== ノード内部表示 ====================
    
    def request_enter_node(self, node_item: NodeItem):
        """ノード内部表示をリクエスト"""
        self.enter_node_requested.emit(node_item.node)
    
    # ==================== エッジ接続機能 ====================
    
    def start_connection(self, port_item: PortItem):
        """接続開始"""
        self._connecting = True
        self._connection_start = port_item
        
        # 一時エッジを作成（ポートへの参照を渡す）
        is_output = port_item.port.direction == PortDirection.OUTPUT
        self._temp_edge = TempEdgeItem(port_item, is_output)
        self.addItem(self._temp_edge)
        
        # 接続可能なポートをハイライト
        self._highlight_valid_targets(port_item)
    
    def update_connection(self, scene_pos: QPointF):
        """接続中のエッジを更新"""
        if self._connecting and self._temp_edge:
            self._temp_edge.update_end(scene_pos)
    
    def update_temp_edge_for_node(self, node_item):
        """ノードが移動したときにTempEdgeを更新"""
        if self._temp_edge:
            # TempEdgeは自動的に開始ポートの位置を取得するのでパスを更新するだけ
            self._temp_edge.update_path()
    
    def finish_connection(self, scene_pos: QPointF):
        """接続を完了または キャンセル"""
        if not self._connecting:
            return
        
        # 接続先を探す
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
                # 境界ポートは接続対象外
                if hasattr(item, 'is_boundary') and item.is_boundary:
                    continue
                return item
        
        # 少し範囲を広げて探す
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                port_pos = port_item.center_scene_pos()
                dist = (port_pos - scene_pos).manhattanLength()
                if dist < 20:  # 20ピクセル以内
                    return port_item
        
        return None
    
    def _highlight_valid_targets(self, source_port: PortItem):
        """接続可能なポートをハイライト（境界ポートは除外）"""
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                # 境界ポートは接続対象外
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
        
        # エッジを作成
        from h_graph import Edge
        
        # 方向を正しく設定（出力→入力）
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
        
        # 固定側のポートから一時エッジを作成
        if endpoint == 'source':
            fixed_port = edge_item.target_port
            is_output = False  # 新しいsourceを探すのでOUTPUTを探す
        else:
            fixed_port = edge_item.source_port
            is_output = True  # 新しいtargetを探すのでINPUTを探す
        
        self._temp_edge = TempEdgeItem(fixed_port, is_output)
        self.addItem(self._temp_edge)
        
        # 接続可能なポートをハイライト
        for node_item in self._node_items.values():
            for port_item in node_item.port_items.values():
                if endpoint == 'source':
                    # 新しい出力ポートを探す
                    if (port_item.port.direction == PortDirection.OUTPUT and
                        port_item.node_item is not fixed_port.node_item):
                        port_item.set_valid_target(True)
                        self._highlighted_ports.append(port_item)
                else:
                    # 新しい入力ポートを探す
                    if (port_item.port.direction == PortDirection.INPUT and
                        port_item.node_item is not fixed_port.node_item):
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
            
            # 旧エッジを削除
            self._remove_edge_item(old_edge)
            
            # 新エッジを作成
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
    
    # ==================== その他 ====================
    
    def remove_selected(self):
        """選択されたアイテムを削除"""
        for item in self.selectedItems():
            if isinstance(item, NodeItem):
                # エッジも削除
                for port_item in item.port_items.values():
                    for edge_item in port_item.edges[:]:
                        self._remove_edge_item(edge_item)
                
                # ノードを削除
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
    
    def get_node_item(self, node_id: str) -> Optional[NodeItem]:
        """ノードアイテムを取得"""
        return self._node_items.get(node_id)
    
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


class PortBindingDialog(QDialog):
    """ポートバインディングダイアログ - 内部ポートと外部ポートの対応付け"""
    
    def __init__(self, node, parent=None):
        super().__init__(parent)
        self.node = node
        self.bindings = {}  # 外部ポート -> 内部ポート
        
        self.setWindowTitle(f"'{node.name}' のポート設定")
        self.setMinimumWidth(500)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 説明
        desc = QLabel(
            "内部グラフのノードを外部ポートに対応付けます。\n"
            "内部の入力/出力ノードを選択してください。"
        )
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        # 入力ポート
        input_group = QGroupBox("入力ポート")
        input_layout = QVBoxLayout(input_group)
        
        self._input_combos = {}
        for port in self.node.ports:
            if port.direction == PortDirection.INPUT:
                row = QHBoxLayout()
                row.addWidget(QLabel(f"{port.name}:"))
                combo = QComboBox()
                combo.addItem("(未設定)", None)
                if self.node.inner_graph:
                    for inner_node in self.node.inner_graph.nodes:
                        combo.addItem(f"📥 {inner_node.name}", inner_node)
                row.addWidget(combo)
                input_layout.addLayout(row)
                self._input_combos[port.instance_id] = combo
        
        layout.addWidget(input_group)
        
        # 出力ポート
        output_group = QGroupBox("出力ポート")
        output_layout = QVBoxLayout(output_group)
        
        self._output_combos = {}
        for port in self.node.ports:
            if port.direction == PortDirection.OUTPUT:
                row = QHBoxLayout()
                row.addWidget(QLabel(f"{port.name}:"))
                combo = QComboBox()
                combo.addItem("(未設定)", None)
                if self.node.inner_graph:
                    for inner_node in self.node.inner_graph.nodes:
                        combo.addItem(f"📤 {inner_node.name}", inner_node)
                row.addWidget(combo)
                output_layout.addLayout(row)
                self._output_combos[port.instance_id] = combo
        
        layout.addWidget(output_group)
        
        # ボタン
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def get_bindings(self):
        """設定されたバインディングを取得"""
        bindings = {}
        for port_id, combo in self._input_combos.items():
            inner_node = combo.currentData()
            if inner_node:
                bindings[port_id] = inner_node
        for port_id, combo in self._output_combos.items():
            inner_node = combo.currentData()
            if inner_node:
                bindings[port_id] = inner_node
        return bindings


class GraphCanvas(QGraphicsView):
    """グラフキャンバス - トラックパッド最適化"""
    
    # シグナル
    enter_node_requested = Signal(object)  # ノード内部表示リクエスト
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._scene = GraphScene(self)
        self.setScene(self._scene)
        
        # シーンのシグナルを転送
        self._scene.enter_node_requested.connect(self.enter_node_requested.emit)
        
        # レンダリング設定
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        
        # スクロールバー
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # パン用
        self._panning = False
        self._last_pan_pos = QPointF()
        
        # ズーム設定
        self._zoom_factor = 1.0
        self._min_zoom = 0.1
        self._max_zoom = 5.0
        self._zoom_speed = 0.002
        
        # ピンチズーム用
        self._pinch_center = QPointF()
        
        # ジェスチャー対応
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.grabGesture(Qt.GestureType.PinchGesture)
        self.viewport().grabGesture(Qt.GestureType.PinchGesture)
    
    @property
    def graph_scene(self) -> GraphScene:
        return self._scene
    
    def set_graph(self, graph, parent_node=None):
        """グラフをセット"""
        self._scene.set_graph(graph, parent_node)
        self.centerOn(0, 0)
    
    def event(self, event: QEvent) -> bool:
        """イベント処理 - ジェスチャー対応"""
        if event.type() == QEvent.Type.NativeGesture:
            return self._handle_native_gesture(event)
        elif event.type() == QEvent.Type.Gesture:
            return self._handle_gesture(event)
        return super().event(event)
    
    def viewportEvent(self, event: QEvent) -> bool:
        """ビューポートのイベント - ピンチジェスチャー"""
        if event.type() == QEvent.Type.Gesture:
            return self._handle_gesture(event)
        return super().viewportEvent(event)
    
    def _handle_gesture(self, event) -> bool:
        """ジェスチャーイベント処理"""
        from PySide6.QtWidgets import QGestureEvent, QPinchGesture
        if isinstance(event, QGestureEvent):
            pinch = event.gesture(Qt.GestureType.PinchGesture)
            if pinch and isinstance(pinch, QPinchGesture):
                scale_factor = pinch.scaleFactor()
                if scale_factor != 1.0:
                    self._apply_zoom_at(scale_factor, pinch.centerPoint())
                event.accept()
                return True
        return False
    
    def _handle_native_gesture(self, event: QNativeGestureEvent) -> bool:
        """ネイティブジェスチャー処理 (macOS)"""
        gesture_type = event.gestureType()
        
        if gesture_type == Qt.NativeGestureType.ZoomNativeGesture:
            scale_factor = 1.0 + event.value()
            # ジェスチャーの位置でズーム
            self._apply_zoom_at(scale_factor, event.position())
            return True
        
        return False
    
    def wheelEvent(self, event: QWheelEvent):
        """ホイールイベント - トラックパッド対応"""
        pixel_delta = event.pixelDelta()
        angle_delta = event.angleDelta()
        
        # Ctrl押下でズーム
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if not pixel_delta.isNull():
                delta = pixel_delta.y()
            else:
                delta = angle_delta.y() / 8
            
            scale_factor = 1.0 + delta * self._zoom_speed
            self._apply_zoom(scale_factor)
        else:
            # パン操作
            if not pixel_delta.isNull():
                self.horizontalScrollBar().setValue(
                    self.horizontalScrollBar().value() - pixel_delta.x()
                )
                self.verticalScrollBar().setValue(
                    self.verticalScrollBar().value() - pixel_delta.y()
                )
            else:
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.horizontalScrollBar().setValue(
                        self.horizontalScrollBar().value() - angle_delta.y()
                    )
                else:
                    self.verticalScrollBar().setValue(
                        self.verticalScrollBar().value() - angle_delta.y()
                    )
    
    def _apply_zoom(self, scale_factor: float):
        """ズームを適用"""
        new_zoom = self._zoom_factor * scale_factor
        
        if self._min_zoom <= new_zoom <= self._max_zoom:
            self.scale(scale_factor, scale_factor)
            self._zoom_factor = new_zoom
    
    def _apply_zoom_at(self, scale_factor: float, pos: QPointF):
        """指定位置を中心にズーム"""
        new_zoom = self._zoom_factor * scale_factor
        
        if self._min_zoom <= new_zoom <= self._max_zoom:
            # マウス位置を中心にズーム
            old_pos = self.mapToScene(pos.toPoint())
            self.scale(scale_factor, scale_factor)
            new_pos = self.mapToScene(pos.toPoint())
            delta = new_pos - old_pos
            self.translate(delta.x(), delta.y())
            self._zoom_factor = new_zoom
    
    def mousePressEvent(self, event: QMouseEvent):
        """マウス押下"""
        if (event.button() == Qt.MouseButton.MiddleButton or
            (event.button() == Qt.MouseButton.LeftButton and 
             event.modifiers() & Qt.KeyboardModifier.AltModifier)):
            self._panning = True
            self._last_pan_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QMouseEvent):
        """マウス移動"""
        if self._panning:
            delta = event.position() - self._last_pan_pos
            self._last_pan_pos = event.position()
            
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x())
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y())
            )
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QMouseEvent):
        """マウスリリース"""
        if self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            super().mouseReleaseEvent(event)
    
    def keyPressEvent(self, event: QKeyEvent):
        """キー押下"""
        if event.key() == Qt.Key.Key_Delete or event.key() == Qt.Key.Key_Backspace:
            self._scene.remove_selected()
        elif event.key() == Qt.Key.Key_F:
            self.fit_in_view()
        elif event.key() == Qt.Key.Key_0 and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._reset_zoom()
        elif event.key() == Qt.Key.Key_Plus or event.key() == Qt.Key.Key_Equal:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self._apply_zoom(1.2)
        elif event.key() == Qt.Key.Key_Minus:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self._apply_zoom(0.8)
        else:
            super().keyPressEvent(event)
    
    def fit_in_view(self):
        """全ノードが見えるようにズーム"""
        items_rect = self._scene.itemsBoundingRect()
        if not items_rect.isEmpty():
            self.fitInView(items_rect.adjusted(-50, -50, 50, 50), 
                          Qt.AspectRatioMode.KeepAspectRatio)
            self._zoom_factor = self.transform().m11()
    
    def contextMenuEvent(self, event):
        """右クリックメニュー"""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #2D2D2D;
                border: 1px solid #3D3D3D;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 24px;
                color: white;
            }
            QMenu::item:selected {
                background-color: #3D3D3D;
            }
            QMenu::separator {
                height: 1px;
                background-color: #3D3D3D;
                margin: 4px 8px;
            }
        """)
        
        scene_pos = self.mapToScene(event.pos())
        
        # アイテムを探す（親をたどってNodeItemやEdgeItemを見つける）
        item = self._scene.itemAt(scene_pos, self.transform())
        node_item = None
        edge_item = None
        port_item = None
        
        while item:
            if isinstance(item, NodeItem):
                node_item = item
                break
            elif isinstance(item, EdgeItem):
                edge_item = item
                break
            elif isinstance(item, PortItem):
                port_item = item
                break
            item = item.parentItem()
        
        if node_item:
            self._scene.clearSelection()
            node_item.setSelected(True)
            
            # 内部グラフの状態に応じたメニュー
            if node_item.has_inner_content():
                menu.addAction(f"📂 '{node_item.node.name}' の内部を表示").triggered.connect(
                    lambda: self.enter_node_requested.emit(node_item.node)
                )
            else:
                menu.addAction(f"➕ '{node_item.node.name}' の内部を作成").triggered.connect(
                    lambda: self.enter_node_requested.emit(node_item.node)
                )
            
            menu.addAction("⚙️ ポート対応を設定").triggered.connect(
                lambda: self._show_port_binding_dialog(node_item)
            )
            
            # ポート編集メニュー
            port_menu = menu.addMenu("🔌 ポートを編集")
            port_menu.addAction("入力ポートを追加").triggered.connect(
                lambda: self._add_port_to_node(node_item, PortDirection.INPUT)
            )
            port_menu.addAction("出力ポートを追加").triggered.connect(
                lambda: self._add_port_to_node(node_item, PortDirection.OUTPUT)
            )
            if len(node_item.node.ports) > 0:
                port_menu.addSeparator()
                for port in node_item.node.ports:
                    port_menu.addAction(f"❌ '{port.name}' を削除").triggered.connect(
                        lambda checked, p=port: self._remove_port_from_node(node_item, p)
                    )
            
            menu.addSeparator()
            
            menu.addAction("✏️ 名前を変更").triggered.connect(
                lambda: self._rename_node(node_item)
            )
            menu.addAction("📋 複製").triggered.connect(
                lambda: self._duplicate_node(node_item)
            )
            menu.addAction("🗑️ 削除").triggered.connect(
                lambda: self._scene.remove_selected()
            )
            
        elif edge_item:
            self._scene.clearSelection()
            edge_item.setSelected(True)
            
            menu.addAction("🗑️ エッジを削除").triggered.connect(
                lambda: self._scene.remove_selected()
            )
            menu.addAction("🔄 接続先を変更").triggered.connect(
                lambda: self._start_edge_reconnect_from_menu(edge_item)
            )
            
        elif port_item:
            menu.addAction(f"🔗 '{port_item.port.name}' から接続").triggered.connect(
                lambda: self._scene.start_connection(port_item)
            )
            
            if port_item.edges:
                menu.addAction(f"✂️ 接続を切断 ({len(port_item.edges)}本)").triggered.connect(
                    lambda: self._disconnect_port(port_item)
                )
        else:
            add_menu = menu.addMenu("➕ ノードを追加")
            
            add_menu.addAction("📥 入力ノード").triggered.connect(
                lambda: self._add_node_at(scene_pos, "入力", [("out", "OUTPUT")])
            )
            add_menu.addAction("📤 出力ノード").triggered.connect(
                lambda: self._add_node_at(scene_pos, "出力", [("in", "INPUT")])
            )
            add_menu.addAction("⚙️ 処理ノード").triggered.connect(
                lambda: self._add_node_at(scene_pos, "処理", [("in", "INPUT"), ("out", "OUTPUT")])
            )
            add_menu.addAction("🔀 分岐ノード").triggered.connect(
                lambda: self._add_node_at(scene_pos, "分岐", [("in", "INPUT"), ("out1", "OUTPUT"), ("out2", "OUTPUT")])
            )
        
        menu.addSeparator()
        
        view_menu = menu.addMenu("👁️ 表示")
        view_menu.addAction("全体を表示 (F)").triggered.connect(self.fit_in_view)
        view_menu.addAction("ズームをリセット").triggered.connect(self._reset_zoom)
        
        menu.exec(event.globalPos())
    
    def _add_node_at(self, pos: QPointF, name: str, ports: list):
        """指定位置にノードを追加（重なりを避ける）"""
        from h_graph import Node, Port, PortDirection, NodeRole, Point
        
        # 既存ノードと重ならないように位置を調整
        final_pos = self._find_non_overlapping_position(pos)
        
        node = Node(
            name=f"{name}_{len(self._scene._node_items) + 1}",
            role=NodeRole.PRIMITIVE,
            position=Point(final_pos.x(), final_pos.y())
        )
        
        for port_name, direction_str in ports:
            direction = getattr(PortDirection, direction_str)
            node.add_port(Port(name=port_name, direction=direction))
        
        self._scene.add_node(node)
    
    def _find_non_overlapping_position(self, pos: QPointF) -> QPointF:
        """既存ノードと重ならない位置を探す"""
        offset_step = 30
        max_attempts = 20
        
        for attempt in range(max_attempts):
            offset_x = (attempt % 5) * offset_step
            offset_y = (attempt // 5) * offset_step
            test_pos = QPointF(pos.x() + offset_x, pos.y() + offset_y)
            
            # この位置にノードがあるかチェック
            overlaps = False
            for node_item in self._scene._node_items.values():
                node_pos = node_item.pos()
                # 近すぎる場合は重なりとみなす
                if abs(node_pos.x() - test_pos.x()) < 50 and abs(node_pos.y() - test_pos.y()) < 40:
                    overlaps = True
                    break
            
            if not overlaps:
                return test_pos
        
        # 全て重なる場合はランダムにずらす
        import random
        return QPointF(pos.x() + random.randint(50, 150), pos.y() + random.randint(50, 150))
    
    def _duplicate_node(self, node_item: NodeItem):
        """ノードを複製"""
        original = node_item.node
        from h_graph import Point
        
        new_node = original.clone()
        new_node.position = Point(
            original.position.x + 50,
            original.position.y + 50
        )
        self._scene.add_node(new_node)
    
    def _disconnect_port(self, port_item: PortItem):
        """ポートの接続を切断"""
        for edge_item in port_item.edges[:]:
            self._scene._remove_edge_item(edge_item)
    
    def _add_port_to_node(self, node_item: NodeItem, direction: PortDirection):
        """ノードにポートを追加"""
        from h_graph import Port
        from PySide6.QtWidgets import QInputDialog
        
        default_name = "in" if direction == PortDirection.INPUT else "out"
        count = len([p for p in node_item.node.ports if p.direction == direction])
        if count > 0:
            default_name = f"{default_name}{count + 1}"
        
        name, ok = QInputDialog.getText(self, "ポート追加", "ポート名:", text=default_name)
        if ok and name:
            port = Port(name=name, direction=direction)
            node_item.node.add_port(port)
            # NodeItemを再構築
            self._scene._rebuild_node_item(node_item)
            self._scene.graph_modified.emit(f"ポート追加: {name}")
    
    def _remove_port_from_node(self, node_item: NodeItem, port):
        """ノードからポートを削除"""
        port_name = port.name
        # まずそのポートに接続されているエッジを削除
        port_item = node_item.get_port_item(port.instance_id)
        if port_item:
            for edge_item in port_item.edges[:]:
                self._scene._remove_edge_item(edge_item)
        
        # ポートを削除
        if port in node_item.node.ports:
            node_item.node.ports.remove(port)
        # グラフからも削除（グラフ側に削除メソッドがある場合）
        if hasattr(node_item.node, 'remove_port'):
            node_item.node.remove_port(port)
        
        # NodeItemを再構築
        self._scene._rebuild_node_item(node_item)
        self._scene.graph_modified.emit(f"ポート削除: {port_name}")
    
    def _start_edge_reconnect_from_menu(self, edge_item: EdgeItem):
        """メニューからエッジ付け替えを開始"""
        # ターゲット側の付け替えを開始
        self._scene.start_edge_reconnection(edge_item, 'target')
    
    def _rename_node(self, node_item: NodeItem):
        """ノード名を変更"""
        from PySide6.QtWidgets import QInputDialog
        current_name = node_item.node.name
        new_name, ok = QInputDialog.getText(self, "名前を変更", "新しい名前:", text=current_name)
        if ok and new_name.strip():
            node_item.node.name = new_name.strip()
            # ラベルを更新
            node_item._label.setPlainText(new_name.strip())
            node_item._center_label()
    
    def _show_port_binding_dialog(self, node_item: NodeItem):
        """ポートバインディングダイアログを表示"""
        dialog = PortBindingDialog(node_item.node, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            bindings = dialog.get_bindings()
            # バインディングをノードに保存（属性として）
            node_item.node.port_bindings = bindings
    
    def _reset_zoom(self):
        """ズームをリセット"""
        self.resetTransform()
        self._zoom_factor = 1.0
