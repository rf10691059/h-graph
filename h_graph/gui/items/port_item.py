"""
PortItem: ポートの描画アイテム

クリックでエッジ接続を開始。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List
from PySide6.QtWidgets import (
    QGraphicsEllipseItem, QGraphicsTextItem, QGraphicsItem,
    QGraphicsSceneMouseEvent, QStyleOptionGraphicsItem, QWidget
)
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPen, QBrush, QColor, QFont

if TYPE_CHECKING:
    from h_graph.core.domain.models.port import Port
    from h_graph.gui.items.node_item import NodeItem
    from h_graph.gui.items.edge_item import EdgeItem

from h_graph.core.domain.values.types import PortDirection


class PortItem(QGraphicsEllipseItem):
    """ポートの描画アイテム - クリックで接続開始"""
    
    RADIUS = 10
    
    def __init__(self, port: Port, parent: NodeItem):
        super().__init__(-self.RADIUS, -self.RADIUS, 
                         self.RADIUS * 2, self.RADIUS * 2, parent)
        self.port = port
        self.node_item = parent
        self.edges: List[EdgeItem] = []
        self._is_valid_target = False
        self._dragging = False
        self._position_dragging = False  # ポート位置ドラッグ用
        self._drag_start_pos = None
        
        self._setup_style()
        self._setup_interaction()
        self._create_label()
    
    def _setup_style(self):
        """スタイルを設定"""
        if self.port.direction == PortDirection.INPUT:
            self._base_color = QColor("#4CAF50")  # 緑
        elif self.port.direction == PortDirection.OUTPUT:
            self._base_color = QColor("#2196F3")  # 青
        else:
            self._base_color = QColor("#FF9800")  # オレンジ（双方向）
        
        self._apply_normal_style()
    
    def _setup_interaction(self):
        """インタラクションを設定"""
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    
    def _create_label(self):
        """ラベルを作成"""
        self._label = QGraphicsTextItem(self)
        self._label.setPlainText(self.port.name)
        self._label.setDefaultTextColor(QColor("#CCCCCC"))
        self._label.setFont(QFont("Arial", 7))
        self._position_label()
    
    def _position_label(self):
        """ラベルを適切な位置に配置"""
        label_rect = self._label.boundingRect()
        if self.port.direction == PortDirection.INPUT:
            self._label.setPos(self.RADIUS + 2, -label_rect.height() / 2)
        elif self.port.direction == PortDirection.OUTPUT:
            self._label.setPos(-label_rect.width() - self.RADIUS - 2, -label_rect.height() / 2)
        else:
            self._label.setPos(-label_rect.width() / 2, -self.RADIUS - label_rect.height())
    
    def _apply_normal_style(self):
        """通常スタイルを適用"""
        self.setBrush(QBrush(self._base_color))
        self.setPen(QPen(self._base_color.darker(120), 2))
    
    def _apply_hover_style(self):
        """ホバースタイルを適用"""
        self.setBrush(QBrush(QColor("#FFC107")))
        self.setPen(QPen(QColor("#FFA000"), 3))
    
    def _apply_valid_target_style(self):
        """有効な接続先スタイルを適用"""
        self.setBrush(QBrush(QColor("#00E676")))
        self.setPen(QPen(QColor("#00C853"), 4))
    
    def set_valid_target(self, valid: bool):
        """接続先として有効かどうかを設定"""
        self._is_valid_target = valid
        if valid:
            self._apply_valid_target_style()
    
    def reset_style(self):
        """スタイルをリセット"""
        self._is_valid_target = False
        self._apply_normal_style()
    
    def center_scene_pos(self) -> QPointF:
        """シーン座標での中心位置"""
        return self.scenePos()
    
    def update_edges(self):
        """接続されているエッジを更新"""
        for edge in self.edges:
            edge.update_path()
    
    def is_already_connected(self) -> bool:
        """ポートが既に接続されているかどうか（入力・出力共に1接続のみ）"""
        return len(self.edges) > 0
    
    def can_connect_to(self, other: PortItem) -> bool:
        """他のポートに接続可能か判定"""
        if other is self:
            return False
        if other.node_item is self.node_item:
            return False  # 同じノード内は不可
        
        # 境界ポートへの接続は禁止
        if hasattr(other, 'is_boundary') and other.is_boundary:
            return False
        if hasattr(self, 'is_boundary') and self.is_boundary:
            return False
        
        # 方向チェック（出力→入力 または 入力←出力）
        if self.port.direction == PortDirection.OUTPUT:
            if other.port.direction != PortDirection.INPUT:
                return False
            # 自分（出力ポート）が既に接続されている場合は接続不可
            if self.is_already_connected():
                return False
            # 相手（入力ポート）が既に接続されている場合は接続不可
            if other.is_already_connected():
                return False
            return True
        elif self.port.direction == PortDirection.INPUT:
            if other.port.direction != PortDirection.OUTPUT:
                return False
            # 自分（入力ポート）が既に接続されている場合は接続不可
            if self.is_already_connected():
                return False
            # 相手（出力ポート）が既に接続されている場合は接続不可
            if other.is_already_connected():
                return False
            return True
        return True  # DUPLEX
    
    # ==================== イベントハンドラ ====================
    
    def hoverEnterEvent(self, event):
        if not self._is_valid_target:
            self._apply_hover_style()
        self.setToolTip(f"{self.port.name} ({self.port.direction.name})\n左クリック: 接続開始\n右ドラッグ: 位置変更")
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        if not self._is_valid_target:
            self._apply_normal_style()
        super().hoverLeaveEvent(event)
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        """クリックで接続開始、右クリックドラッグで位置変更"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            scene = self.scene()
            if scene and hasattr(scene, 'start_connection'):
                scene.start_connection(self)
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            # 右クリックドラッグでポート位置変更開始
            self._position_dragging = True
            self._drag_start_pos = self.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent):
        """ドラッグ中"""
        if self._dragging:
            scene = self.scene()
            if scene and hasattr(scene, 'update_connection'):
                scene.update_connection(event.scenePos())
            event.accept()
        elif self._position_dragging:
            # ノードの輪郭に沿ってポートを移動
            self._update_port_position_during_drag(event)
            event.accept()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent):
        """ドラッグ終了"""
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            scene = self.scene()
            if scene and hasattr(scene, 'finish_connection'):
                scene.finish_connection(event.scenePos())
            event.accept()
        elif self._position_dragging and event.button() == Qt.MouseButton.RightButton:
            self._position_dragging = False
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self._finalize_port_position()
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def _update_port_position_during_drag(self, event: QGraphicsSceneMouseEvent):
        """ドラッグ中のポート位置を更新（ノード輪郭に沿って）"""
        if not self.node_item:
            return
        
        # ノードのローカル座標に変換
        node_rect = self.node_item.rect()
        local_pos = self.node_item.mapFromScene(event.scenePos())
        
        # ポートの方向に応じて位置を制限
        if self.port.direction == PortDirection.INPUT:
            # 左側のみ（X=0固定、Yは範囲内）
            new_y = max(self.RADIUS, min(node_rect.height() - self.RADIUS, local_pos.y()))
            self.setPos(0, new_y)
        elif self.port.direction == PortDirection.OUTPUT:
            # 右側のみ（X=幅固定、Yは範囲内）
            new_y = max(self.RADIUS, min(node_rect.height() - self.RADIUS, local_pos.y()))
            self.setPos(node_rect.width(), new_y)
        else:
            # DUPLEX: 下側
            new_x = max(self.RADIUS, min(node_rect.width() - self.RADIUS, local_pos.x()))
            self.setPos(new_x, node_rect.height())
        
        # エッジも更新
        self.update_edges()
    
    def _finalize_port_position(self):
        """ドラッグ終了後、ポートの順序を確定"""
        if not self.node_item:
            return
        
        node = self.node_item.node
        current_y = self.pos().y()
        
        # 同じ方向のポートを取得
        same_dir_ports = [p for p in node.ports if p.direction == self.port.direction]
        
        if len(same_dir_ports) <= 1:
            return
        
        # 現在の位置に基づいて新しい順序を計算
        # 他のポートのY位置を取得
        port_positions = []
        for port in same_dir_ports:
            if port.instance_id == self.port.instance_id:
                port_positions.append((current_y, port))
            else:
                port_item = self.node_item.port_items.get(port.instance_id)
                if port_item:
                    port_positions.append((port_item.pos().y(), port))
        
        # Y位置でソート
        port_positions.sort(key=lambda x: x[0])
        
        # 新しい順序でポートを並べ替え
        new_order = [p for _, p in port_positions]
        
        # ポートリストを更新
        other_ports = [p for p in node.ports if p.direction != self.port.direction]
        node._ports = new_order + other_ports
        
        # シーンにグラフ変更を通知
        scene = self.scene()
        if scene and hasattr(scene, '_rebuild_node_item'):
            scene._rebuild_node_item(self.node_item)
        if scene and hasattr(scene, 'graph_modified'):
            scene.graph_modified.emit(f"ポート位置変更: {self.port.name}")
