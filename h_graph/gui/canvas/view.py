"""
GraphCanvas: グラフキャンバスビュー

トラックパッド最適化、右クリックメニュー対応。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional
import random
from PySide6.QtWidgets import (
    QGraphicsView, QMenu, QDialog, QInputDialog
)
from PySide6.QtCore import Qt, QPointF, Signal, QEvent
from PySide6.QtGui import (
    QPainter, QWheelEvent, QMouseEvent, QKeyEvent,
    QNativeGestureEvent
)

from h_graph.gui.canvas.scene import GraphScene
from h_graph.gui.canvas.dialogs import PortBindingDialog
from h_graph.gui.items import NodeItem, EdgeItem, PortItem

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph

from h_graph.core.domain.values.types import PortDirection


class GraphCanvas(QGraphicsView):
    """グラフキャンバス - トラックパッド最適化"""
    
    enter_node_requested = Signal(object)
    register_template_requested = Signal()
    group_nodes_requested = Signal()
    expand_node_requested = Signal(object)  # 展開リクエストシグナル
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._scene = GraphScene(self)
        self.setScene(self._scene)
        
        self._scene.enter_node_requested.connect(self.enter_node_requested.emit)
        
        self._setup_rendering()
        self._setup_interaction()
        self._setup_zoom()
    
    def _setup_rendering(self):
        """レンダリング設定"""
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    
    def _setup_interaction(self):
        """インタラクション設定"""
        self._panning = False
        self._last_pan_pos = QPointF()
        
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.grabGesture(Qt.GestureType.PinchGesture)
        self.viewport().grabGesture(Qt.GestureType.PinchGesture)
    
    def _setup_zoom(self):
        """ズーム設定"""
        self._zoom_factor = 1.0
        self._min_zoom = 0.1
        self._max_zoom = 5.0
        self._zoom_speed = 0.002
        self._pinch_center = QPointF()
    
    @property
    def graph_scene(self) -> GraphScene:
        return self._scene
    
    def set_graph(self, graph, parent_node=None):
        """グラフをセット"""
        self._scene.set_graph(graph, parent_node)
        self.centerOn(0, 0)
    
    def get_view_center(self) -> QPointF:
        """現在表示されているビューの中央位置をシーン座標で取得"""
        viewport_rect = self.viewport().rect()
        center_in_viewport = viewport_rect.center()
        return self.mapToScene(center_in_viewport)
    
    # ==================== イベント処理 ====================
    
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
            self._apply_zoom_at(scale_factor, event.position())
            return True
        
        return False
    
    def wheelEvent(self, event: QWheelEvent):
        """ホイールイベント - トラックパッド対応"""
        pixel_delta = event.pixelDelta()
        angle_delta = event.angleDelta()
        
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if not pixel_delta.isNull():
                delta = pixel_delta.y()
            else:
                delta = angle_delta.y() / 8
            
            scale_factor = 1.0 + delta * self._zoom_speed
            self._apply_zoom(scale_factor)
        else:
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
    
    def mousePressEvent(self, event: QMouseEvent):
        """マウス押下"""
        # 1. 右クリック（二本指クリック）:
        #    メニュー表示用に選択状態を維持したいので、ここで処理を終了させ
        #    親クラス（Scene）への通知（=選択解除処理）をブロックします。
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()
            return

        # 2. 中クリック または Alt+左クリック:
        #    パンニング（視点移動）操作として処理します。
        if (event.button() == Qt.MouseButton.MiddleButton or
            (event.button() == Qt.MouseButton.LeftButton and 
             event.modifiers() & Qt.KeyboardModifier.AltModifier)):
            self._panning = True
            self._last_pan_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            
        # 3. 通常の左クリック:
        #    ここ重要です。elseブロックで super().mousePressEvent(event) を呼ぶことで、
        #    QGraphicsView の標準動作（背景クリックでの選択解除、ラバーバンド開始など）が実行されます。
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
    
    # ==================== ズーム ====================
    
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
            old_pos = self.mapToScene(pos.toPoint())
            self.scale(scale_factor, scale_factor)
            new_pos = self.mapToScene(pos.toPoint())
            delta = new_pos - old_pos
            self.translate(delta.x(), delta.y())
            self._zoom_factor = new_zoom
    
    def _reset_zoom(self):
        """ズームをリセット"""
        self.resetTransform()
        self._zoom_factor = 1.0
    
    def fit_in_view(self):
        """全ノードが見えるようにズーム"""
        items_rect = self._scene.itemsBoundingRect()
        if not items_rect.isEmpty():
            # マージンを大きくしてよりズームアウト
            margin = 150
            self.fitInView(items_rect.adjusted(-margin, -margin, margin, margin), 
                          Qt.AspectRatioMode.KeepAspectRatio)
            self._zoom_factor = self.transform().m11()
    
    # ==================== コンテキストメニュー ====================
    
    def contextMenuEvent(self, event):
        """右クリックメニュー"""
        menu = QMenu(self)
        menu.setStyleSheet(self._get_menu_style())
        
        scene_pos = self.mapToScene(event.pos())
        
        # 現在の選択状態を取得
        selected_items = self._scene.selectedItems()
        
        # 1. 選択がある場合: クリック位置に関わらず選択メニューを表示
        if len(selected_items) > 0:
            if len(selected_items) > 1:
                # 複数選択時
                self._build_multi_selection_menu(menu)
            else:
                # 単一選択時
                item = selected_items[0]
                if isinstance(item, NodeItem):
                    self._build_node_menu(menu, item)
                elif isinstance(item, EdgeItem):
                    self._build_edge_menu(menu, item)
                elif isinstance(item, PortItem):
                    self._build_port_menu(menu, item)
                else:
                    # 選択アイテムがメニュー非対応の場合は通常判定へ
                    self._build_context_menu_for_location(menu, scene_pos)
        
        # 2. 選択がない場合: クリック位置のアイテム判定
        else:
            self._build_context_menu_for_location(menu, scene_pos)
        
        self._add_view_menu(menu)
        menu.exec(event.globalPos())

    def _build_context_menu_for_location(self, menu: QMenu, scene_pos: QPointF):
        """位置に基づいたコンテキストメニュー構築（非選択時）"""
        item = self._find_item_at(scene_pos)
        
        if isinstance(item, NodeItem):
            self._build_node_menu(menu, item)
        elif isinstance(item, EdgeItem):
            self._build_edge_menu(menu, item)
        elif isinstance(item, PortItem):
            self._build_port_menu(menu, item)
        else:
            self._build_empty_menu(menu, scene_pos)
    
    def _get_menu_style(self) -> str:
        return """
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
        """
    
    def _find_item_at(self, scene_pos: QPointF):
        """指定位置のアイテムを探す"""
        item = self._scene.itemAt(scene_pos, self.transform())
        
        while item:
            if isinstance(item, (NodeItem, EdgeItem, PortItem)):
                return item
            item = item.parentItem()
        
        return None

    def _build_multi_selection_menu(self, menu: QMenu):
        """複数選択時のメニューを構築"""
        group_action = menu.addAction("選択範囲を内部化 (Group)")
        group_action.triggered.connect(self.group_nodes_requested.emit)
        
        menu.addSeparator()

        action = menu.addAction("選択範囲をテンプレートとして登録")
        action.triggered.connect(self.register_template_requested.emit)
        
        menu.addSeparator()
        
        menu.addAction("選択項目を削除").triggered.connect(
            lambda: self._scene.remove_selected()
        )
    
    def _build_node_menu(self, menu: QMenu, node_item: NodeItem):
        """ノードメニューを構築"""
        self._scene.clearSelection()
        node_item.setSelected(True)
        
        if node_item.has_inner_content():
            menu.addAction(f"'{node_item.node.name}' の内部を表示").triggered.connect(
                lambda: self.enter_node_requested.emit(node_item.node)
            )
            # 展開オプションを追加
            menu.addAction(f"'{node_item.node.name}' を展開").triggered.connect(
                lambda: self._expand_node_requested(node_item)
            )
        else:
            menu.addAction(f"'{node_item.node.name}' の内部を作成").triggered.connect(
                lambda: self.enter_node_requested.emit(node_item.node)
            )
        
        menu.addSeparator()
        menu.addAction("テンプレートとして登録").triggered.connect(
            self.register_template_requested.emit
        )

        port_menu = menu.addMenu("ポートを編集")
        port_menu.addAction("入力ポートを追加").triggered.connect(
            lambda: self._add_port_to_node(node_item, PortDirection.INPUT)
        )
        port_menu.addAction("出力ポートを追加").triggered.connect(
            lambda: self._add_port_to_node(node_item, PortDirection.OUTPUT)
        )
        if len(node_item.node.ports) > 0:
            port_menu.addSeparator()
            for port in node_item.node.ports:
                port_menu.addAction(f"'{port.name}' を削除").triggered.connect(
                    lambda checked, p=port: self._remove_port_from_node(node_item, p)
                )
        
        # ポート順序変更サブメニュー
        if len(node_item.node.ports) > 1:
            order_menu = menu.addMenu("ポート順序を変更")
            for port in node_item.node.ports:
                port_submenu = order_menu.addMenu(f"'{port.name}'")
                port_submenu.addAction("上へ移動").triggered.connect(
                    lambda checked, p=port: self._move_port_by_name(node_item, p.name, 'up')
                )
                port_submenu.addAction("下へ移動").triggered.connect(
                    lambda checked, p=port: self._move_port_by_name(node_item, p.name, 'down')
                )
        
        menu.addSeparator()
        
        menu.addAction("名前を変更").triggered.connect(
            lambda: self._rename_node(node_item)
        )
        menu.addAction("複製").triggered.connect(
            lambda: self._duplicate_node(node_item)
        )
        menu.addAction("削除").triggered.connect(
            lambda: self._scene.remove_selected()
        )
    
    def _build_edge_menu(self, menu: QMenu, edge_item: EdgeItem):
        """エッジメニューを構築"""
        self._scene.clearSelection()
        edge_item.setSelected(True)
        
        menu.addAction("エッジを削除").triggered.connect(
            lambda: self._scene.remove_selected()
        )
        menu.addAction("接続先を変更").triggered.connect(
            lambda: self._scene.start_edge_reconnection(edge_item, 'target')
        )
    
    def _build_port_menu(self, menu: QMenu, port_item: PortItem):
        """ポートメニューを構築"""
        menu.addAction(f"'{port_item.port.name}' から接続").triggered.connect(
            lambda: self._scene.start_connection(port_item)
        )
        
        if port_item.edges:
            menu.addAction(f"接続を切断 ({len(port_item.edges)}本)").triggered.connect(
                lambda: self._disconnect_port(port_item)
            )
        
        menu.addSeparator()
        
        # ポートの上下移動
        menu.addAction("上へ移動").triggered.connect(
            lambda: self._move_port(port_item, 'up')
        )
        menu.addAction("下へ移動").triggered.connect(
            lambda: self._move_port(port_item, 'down')
        )
    
    def _build_empty_menu(self, menu: QMenu, scene_pos: QPointF):
        """空の位置でのメニューを構築"""
        add_menu = menu.addMenu("ノードを追加")
        
        add_menu.addAction("入力ノード").triggered.connect(
            lambda: self._add_node_with_dialog(scene_pos, "入力", [("out", "OUTPUT")])
        )
        add_menu.addAction("出力ノード").triggered.connect(
            lambda: self._add_node_with_dialog(scene_pos, "出力", [("in", "INPUT")])
        )
        add_menu.addAction("処理ノード").triggered.connect(
            lambda: self._add_node_with_dialog(scene_pos, "処理", [("in", "INPUT"), ("out", "OUTPUT")])
        )
        add_menu.addAction("分岐ノード").triggered.connect(
            lambda: self._add_node_with_dialog(scene_pos, "分岐", [("in", "INPUT"), ("out1", "OUTPUT"), ("out2", "OUTPUT")])
        )
    
    def _add_view_menu(self, menu: QMenu):
        """表示メニューを追加"""
        menu.addSeparator()
        view_menu = menu.addMenu("表示")
        view_menu.addAction("全体を表示 (F)").triggered.connect(self.fit_in_view)
    
    # ==================== ノード操作 ====================
    
    def _add_node_at(self, pos: QPointF, name: str, ports: list):
        """指定位置にノードを追加"""
        from h_graph import Node, Port, PortDirection, NodeRole, Point
        
        final_pos = self._find_non_overlapping_position(pos)
        
        node = Node(
            name=name,
            role=NodeRole.PRIMITIVE,
            position=Point(final_pos.x(), final_pos.y())
        )
        
        for port_name, direction_str in ports:
            direction = getattr(PortDirection, direction_str)
            node.add_port(Port(name=port_name, direction=direction))
        
        self._scene.add_node(node)
    
    def _add_node_with_dialog(self, pos: QPointF, default_type: str, ports: list):
        """ダイアログで名前を聞いてノードを追加"""
        from PySide6.QtWidgets import QInputDialog
        
        # デフォルト名を生成
        default_name = f"{default_type}_{len(self._scene._node_items) + 1}"
        
        name, ok = QInputDialog.getText(
            self, "ノードの追加", "ノード名:", text=default_name
        )
        
        if ok and name.strip():
            self._add_node_at(pos, name.strip(), ports)
    
    def _find_non_overlapping_position(self, pos: QPointF) -> QPointF:
        """既存ノードと重ならない位置を探す"""
        offset_step = 30
        max_attempts = 20
        
        for attempt in range(max_attempts):
            offset_x = (attempt % 5) * offset_step
            offset_y = (attempt // 5) * offset_step
            test_pos = QPointF(pos.x() + offset_x, pos.y() + offset_y)
            
            overlaps = False
            for node_item in self._scene._node_items.values():
                node_pos = node_item.pos()
                if abs(node_pos.x() - test_pos.x()) < 50 and abs(node_pos.y() - test_pos.y()) < 40:
                    overlaps = True
                    break
            
            if not overlaps:
                return test_pos
        
        return QPointF(pos.x() + random.randint(50, 150), pos.y() + random.randint(50, 150))
    
    def _duplicate_node(self, node_item: NodeItem):
        """ノードを複製"""
        from h_graph import Point
        
        original = node_item.node
        new_node = original.clone()
        new_node.position = Point(
            original.position.x + 50,
            original.position.y + 50
        )
        self._scene.add_node(new_node)
    
    def _rename_node(self, node_item: NodeItem):
        """ノード名を変更"""
        current_name = node_item.node.name
        new_name, ok = QInputDialog.getText(self, "名前を変更", "新しい名前:", text=current_name)
        if ok and new_name.strip():
            node_item.node.name = new_name.strip()
            node_item._label.setPlainText(new_name.strip())
            node_item._center_label()
    
    def _disconnect_port(self, port_item: PortItem):
        """ポートの接続を切断"""
        for edge_item in port_item.edges[:]:
            self._scene._remove_edge_item(edge_item)
    
    def _add_port_to_node(self, node_item: NodeItem, direction: PortDirection):
        """ノードにポートを追加"""
        from h_graph import Port
        
        default_name = "in" if direction == PortDirection.INPUT else "out"
        count = len([p for p in node_item.node.ports if p.direction == direction])
        if count > 0:
            default_name = f"{default_name}{count + 1}"
        
        name, ok = QInputDialog.getText(self, "ポート追加", "ポート名:", text=default_name)
        if ok and name:
            port = Port(name=name, direction=direction)
            node_item.node.add_port(port)
            self._scene._rebuild_node_item(node_item)
            self._scene.graph_modified.emit(f"ポート追加: {name}")
    
    def _remove_port_from_node(self, node_item: NodeItem, port):
        """ノードからポートを削除"""
        port_name = port.name
        port_item = node_item.get_port_item(port.instance_id)
        if port_item:
            for edge_item in port_item.edges[:]:
                self._scene._remove_edge_item(edge_item)
        
        if port in node_item.node.ports:
            node_item.node.ports.remove(port)
        if hasattr(node_item.node, 'remove_port'):
            node_item.node.remove_port(port)
        
        self._scene._rebuild_node_item(node_item)
        self._scene.graph_modified.emit(f"ポート削除: {port_name}")
    
    def _show_port_binding_dialog(self, node_item: NodeItem):
        """ポートバインディングダイアログを表示"""
        dialog = PortBindingDialog(node_item.node, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            bindings = dialog.get_bindings()
            node_item.node.port_bindings = bindings
    
    def _move_port(self, port_item: PortItem, direction: str):
        """ポートを上下に移動"""
        node_item = port_item.parentItem()
        if not node_item or not hasattr(node_item, 'node'):
            return
        
        node = node_item.node
        port_name = port_item.port.name
        
        if node.move_port(port_name, direction):
            self._scene._rebuild_node_item(node_item)
            self._scene.graph_modified.emit(f"ポート順序変更: {port_name}")
    
    def _move_port_by_name(self, node_item: NodeItem, port_name: str, direction: str):
        """ノードのポートを名前指定で上下に移動"""
        if not node_item or not hasattr(node_item, 'node'):
            return
        
        node = node_item.node
        
        if node.move_port(port_name, direction):
            self._scene._rebuild_node_item(node_item)
            self._scene.graph_modified.emit(f"ポート順序変更: {port_name}")
    
    def _expand_node_requested(self, node_item: NodeItem):
        """ノードの展開をリクエスト"""
        self.expand_node_requested.emit(node_item.node)