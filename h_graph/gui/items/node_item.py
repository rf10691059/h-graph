"""
NodeItem: ノードの描画アイテム

ダブルクリックで内部グラフ表示、右下ドラッグでリサイズ。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, Dict
from PySide6.QtWidgets import (
    QGraphicsRectItem, QGraphicsTextItem, QGraphicsItem,
    QGraphicsSceneMouseEvent, QStyleOptionGraphicsItem, QWidget
)
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont

if TYPE_CHECKING:
    from h_graph.core.domain.models.node import Node

from h_graph.core.domain.values.types import PortDirection, NodeRole
from h_graph.gui.items.port_item import PortItem


class NodeItem(QGraphicsRectItem):
    """ノードの描画アイテム - ダブルクリックで内部表示、右下ドラッグでリサイズ"""
    
    RESIZE_HANDLE_SIZE = 12
    MIN_WIDTH = 80
    MIN_HEIGHT = 50
    
    def __init__(self, node: Node, parent=None):
        super().__init__(parent)
        self.node = node
        self.port_items: Dict[str, PortItem] = {}
        
        # リサイズ状態
        self._resizing = False
        self._resize_start = None
        self._resize_start_rect = None
        
        # エラー状態
        self._error_message: Optional[str] = None
        
        self._setup_geometry()
        self._setup_style()
        self._setup_interaction()
        self._create_label()
        self._create_ports()
    
    def _setup_geometry(self):
        """ジオメトリを設定"""
        self.setRect(0, 0, self.node.size.width, self.node.size.height)
        self.setPos(self.node.position.x, self.node.position.y)
    
    def _setup_style(self):
        """スタイルを設定 - ノードの役割で色を決定"""
        if self.node.role == NodeRole.INTERFACE:
            # Interface Nodeは特別なスタイル
            interface_dir = self.node.metadata.get("interface_direction", "input")
            if interface_dir == "input":
                color = QColor("#4CAF50")  # 緑（入力Interface）
            else:
                color = QColor("#2196F3")  # 青（出力Interface）
        elif self.has_inner_content():
            color = QColor("#673AB7")  # 紫（複合・内容あり）
        elif self.node.role == NodeRole.TEMPLATE:
            color = QColor("#009688")  # ティール（テンプレート）
        else:
            color = QColor("#37474F")  # グレー（プリミティブ/内容なし）
        
        self._base_color = color
        self.setBrush(QBrush(color))
        self.setPen(QPen(color.lighter(130), 2))
        self.setZValue(1)
    
    def _setup_interaction(self):
        """インタラクションを設定"""
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
    
    def _create_label(self):
        """ラベルを作成"""
        # Interface Nodeは特別な表示
        if self.node.role == NodeRole.INTERFACE:
            port_name = self.node.metadata.get("interface_port_name", self.node.name)
            interface_dir = self.node.metadata.get("interface_direction", "input")
            if interface_dir == "input":
                display_name = f"▶ {port_name}"  # 外部から入力
            else:
                display_name = f"{port_name} ▶"  # 外部へ出力
        else:
            display_name = self.node.name
        
        self._label = QGraphicsTextItem(display_name, self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self._center_label()
    
    def _center_label(self):
        """ラベルを中央に配置"""
        rect = self.rect()
        label_rect = self._label.boundingRect()
        x = (rect.width() - label_rect.width()) / 2
        y = (rect.height() - label_rect.height()) / 2
        self._label.setPos(x, y)
    
    def _create_ports(self):
        """ポートアイテムを作成"""
        input_ports = [p for p in self.node.ports if p.direction == PortDirection.INPUT]
        output_ports = [p for p in self.node.ports if p.direction == PortDirection.OUTPUT]
        other_ports = [p for p in self.node.ports if p.direction == PortDirection.DUPLEX]
        
        rect = self.rect()
        
        # 入力ポート（左側）
        for i, port in enumerate(input_ports):
            item = PortItem(port, self)
            y = (i + 1) * rect.height() / (len(input_ports) + 1)
            item.setPos(0, y)
            self.port_items[port.instance_id] = item
        
        # 出力ポート（右側）
        for i, port in enumerate(output_ports):
            item = PortItem(port, self)
            y = (i + 1) * rect.height() / (len(output_ports) + 1)
            item.setPos(rect.width(), y)
            self.port_items[port.instance_id] = item
        
        # その他のポート（下側）
        for i, port in enumerate(other_ports):
            item = PortItem(port, self)
            x = (i + 1) * rect.width() / (len(other_ports) + 1)
            item.setPos(x, rect.height())
            self.port_items[port.instance_id] = item
    
    def _reposition_ports(self):
        """サイズ変更後にポートを再配置"""
        rect = self.rect()
        
        input_ports = [p for p in self.node.ports if p.direction == PortDirection.INPUT]
        output_ports = [p for p in self.node.ports if p.direction == PortDirection.OUTPUT]
        other_ports = [p for p in self.node.ports if p.direction == PortDirection.DUPLEX]
        
        for i, port in enumerate(input_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                y = (i + 1) * rect.height() / (len(input_ports) + 1)
                item.setPos(0, y)
        
        for i, port in enumerate(output_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                y = (i + 1) * rect.height() / (len(output_ports) + 1)
                item.setPos(rect.width(), y)
        
        for i, port in enumerate(other_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                x = (i + 1) * rect.width() / (len(other_ports) + 1)
                item.setPos(x, rect.height())
    
    # ==================== パブリックメソッド ====================
    
    def has_inner_content(self) -> bool:
        """内部グラフに内容があるかを判定（Interface Nodeは常にFalse）"""
        if self.node.role == NodeRole.INTERFACE:
            return False
        if self.node.inner_graph is None:
            return False
        # Interface Node以外の実際のノードをカウント
        non_interface_nodes = [
            n for n in self.node.inner_graph.nodes 
            if n.role != NodeRole.INTERFACE
        ]
        return len(non_interface_nodes) > 0 or len(self.node.inner_graph.edges) > 0
    
    def set_error(self, message: Optional[str]):
        """エラー状態を設定（検証結果の可視化用）"""
        self._error_message = message
        self.update()
    
    def clear_error(self):
        """エラー状態をクリア"""
        self._error_message = None
        self.update()
    
    def has_error(self) -> bool:
        """エラー状態かどうか"""
        return self._error_message is not None
    
    def refresh_style(self):
        """スタイルを再設定（内部グラフの変更後に呼ぶ）"""
        self._setup_style()
    
    def get_port_item(self, port_id: str) -> Optional[PortItem]:
        """ポートアイテムを取得"""
        return self.port_items.get(port_id)
    
    def _is_in_resize_handle(self, pos: QPointF) -> bool:
        """位置がリサイズハンドル内かどうか"""
        rect = self.rect()
        handle_rect = QRectF(
            rect.width() - self.RESIZE_HANDLE_SIZE,
            rect.height() - self.RESIZE_HANDLE_SIZE,
            self.RESIZE_HANDLE_SIZE,
            self.RESIZE_HANDLE_SIZE
        )
        return handle_rect.contains(pos)
    
    # ==================== イベントハンドラ ====================
    
    def itemChange(self, change, value):
        """アイテムの変更を処理"""
        # 1. 位置が変わったときの処理
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            from h_graph.core.domain.values.geometry import Point
            if hasattr(self, 'node'):
                self.node.position = Point(pos.x(), pos.y())
            
            for port_item in self.port_items.values():
                port_item.update_edges()
            
            scene = self.scene()
            if scene and hasattr(scene, 'update_temp_edge_for_node'):
                scene.update_temp_edge_for_node(self)
        
        # 2. 【重要】選択状態が変わったときの処理（ここを修正）
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            # 選択解除されたら、ペンの色を強制的に「通常色」に戻す必要があります。
            # そうしないと、hoverLeaveEventで設定された「黄色」が残り続けます。
            if self.isSelected():
                self.setPen(QPen(QColor("#FFC107"), 3))
            else:
                # ここで元の色に戻す
                self.setPen(QPen(self._base_color.lighter(130), 2))
            
            # 再描画
            self.update()

        return super().itemChange(change, value)
    
    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent):
        """ダブルクリックで内部グラフを表示（Interface Nodeは除外）"""
        if event.button() == Qt.MouseButton.LeftButton:
            # Interface Nodeはダブルクリックで内部に入れない
            if self.node.role == NodeRole.INTERFACE:
                event.accept()
                return
            if not self._is_in_resize_handle(event.pos()):
                scene = self.scene()
                if scene and hasattr(scene, 'request_enter_node'):
                    scene.request_enter_node(self)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        """マウス押下 - 選択処理とリサイズ"""
        if event.button() == Qt.MouseButton.LeftButton:
            # 1. リサイズハンドルの判定
            if self._is_in_resize_handle(event.pos()):
                self._resizing = True
                self._resize_start = event.scenePos()
                self._resize_start_rect = self.rect()
                event.accept()
                return

            # 2. 排他選択ロジック（修飾キーなしの場合）
            modifiers = event.modifiers()
            if not (modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)):
                # 未選択のノードをクリックした場合、事前に他の選択を全て解除する
                if not self.isSelected():
                    if self.scene():
                        # clearSelection() ではなく個別に setSelected(False) することで
                        # 確実に itemChange を発火させます
                        for item in self.scene().selectedItems():
                            item.setSelected(False)

        # 3. 標準のクリック処理（自身の選択と移動準備）
        #    これを最後に呼ぶことで、移動操作（ドラッグ）が可能になります
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent):
        """マウス移動 - リサイズ処理"""
        if self._resizing:
            delta = event.scenePos() - self._resize_start
            new_width = max(self.MIN_WIDTH, self._resize_start_rect.width() + delta.x())
            new_height = max(self.MIN_HEIGHT, self._resize_start_rect.height() + delta.y())
            
            self.setRect(0, 0, new_width, new_height)
            self._center_label()
            self._reposition_ports()
            
            for port_item in self.port_items.values():
                port_item.update_edges()
            
            event.accept()
            return
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent):
        """マウスリリース - リサイズ完了"""
        if self._resizing and event.button() == Qt.MouseButton.LeftButton:
            self._resizing = False
            from h_graph.core.domain.values.geometry import Size
            rect = self.rect()
            self.node.size = Size(rect.width(), rect.height())
            
            scene = self.scene()
            if scene and hasattr(scene, 'graph_modified'):
                scene.graph_modified.emit(f"ノードサイズ変更: {self.node.name}")
            
            event.accept()
            return
        super().mouseReleaseEvent(event)
    
    def hoverEnterEvent(self, event):
        """ホバー時"""
        self.setPen(QPen(self._base_color.lighter(150), 3))
        tooltip = f"{self.node.name}\n"
        tooltip += f"役割: {self.node.role.name}\n"
        tooltip += f"ポート: {len(self.node.ports)}個\n"
        tooltip += f"サイズ: {int(self.rect().width())}x{int(self.rect().height())}\n"
        tooltip += "ダブルクリックで内部を表示\n右下ドラッグでリサイズ"
        self.setToolTip(tooltip)
        super().hoverEnterEvent(event)
    
    def hoverMoveEvent(self, event):
        """ホバー移動 - カーソル変更"""
        if self._is_in_resize_handle(event.pos()):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)
    
    def hoverLeaveEvent(self, event):
        """ホバー解除時"""
        if self.isSelected():
            self.setPen(QPen(QColor("#FFC107"), 3))
        else:
            self.setPen(QPen(self._base_color.lighter(130), 2))
        super().hoverLeaveEvent(event)
    
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = None):
        """描画"""
        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        
        painter.setBrush(self.brush())
        
        # エラー状態なら赤い枠を表示
        if self._error_message:
            painter.setPen(QPen(QColor("#F44336"), 3, Qt.PenStyle.DashLine))
        elif self.isSelected():
            painter.setPen(QPen(QColor("#FFC107"), 3))
        else:
            painter.setPen(self.pen())
        
        painter.drawPath(path)
        
        # 内部グラフインジケータ
        painter.setPen(QPen(QColor("#FFFFFF"), 1))
        icon_rect = QRectF(rect.width() - 20, 5, 15, 15)
        
        if self.has_inner_content():
            painter.drawRect(icon_rect)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawRect(icon_rect.adjusted(4, 4, -4, -4))
        else:
            pen = QPen(QColor("#888888"), 1, Qt.PenStyle.DotLine)
            painter.setPen(pen)
            painter.drawRect(icon_rect)
        
        # リサイズハンドル（選択時のみ）
        if self.isSelected():
            handle_rect = QRectF(
                rect.width() - self.RESIZE_HANDLE_SIZE,
                rect.height() - self.RESIZE_HANDLE_SIZE,
                self.RESIZE_HANDLE_SIZE,
                self.RESIZE_HANDLE_SIZE
            )
            painter.setBrush(QBrush(QColor("#FFC107")))
            painter.setPen(QPen(QColor("#FF8F00"), 1))
            painter.drawRect(handle_rect)
