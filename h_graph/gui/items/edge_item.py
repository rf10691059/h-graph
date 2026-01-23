"""
EdgeItem: エッジの描画アイテム

端点ドラッグで付け替え、曲率調整対応。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from math import atan2, cos, sin, pi
from PySide6.QtWidgets import (
    QGraphicsPathItem, QGraphicsTextItem, QGraphicsItem,
    QGraphicsSceneMouseEvent, QStyleOptionGraphicsItem, QWidget
)
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont, QPainterPathStroker

if TYPE_CHECKING:
    from h_graph.core.domain.models.edge import Edge
    from h_graph.gui.items.port_item import PortItem

from h_graph.core.domain.values.types import PortDirection


class TempEdgeItem(QGraphicsPathItem):
    """接続中の一時的なエッジ"""
    
    def __init__(self, start_port: PortItem, is_output: bool = True):
        super().__init__()
        self._start_port = start_port
        self._end_pos = start_port.center_scene_pos()
        self._is_output = is_output
        
        pen = QPen(QColor("#FFC107"), 3, Qt.PenStyle.DashLine)
        self.setPen(pen)
        self.setZValue(100)
        
        self.update_path()
    
    def update_end(self, end_pos: QPointF):
        """終点を更新"""
        self._end_pos = end_pos
        self.update_path()
    
    def update_path(self):
        """パスを更新（開始位置も動的に取得）"""
        start_pos = self._start_port.center_scene_pos()
        
        if self._is_output:
            start = start_pos
            end = self._end_pos
        else:
            start = self._end_pos
            end = start_pos
        
        dx = abs(end.x() - start.x()) / 2
        dx = max(dx, 50)
        
        path = QPainterPath()
        path.moveTo(start_pos)
        path.cubicTo(
            start_pos.x() + (dx if self._is_output else -dx), start_pos.y(),
            self._end_pos.x() + (-dx if self._is_output else dx), self._end_pos.y(),
            self._end_pos.x(), self._end_pos.y()
        )
        
        self.setPath(path)


class EdgeItem(QGraphicsPathItem):
    """エッジの描画アイテム - 端点ドラッグで付け替え可能、曲率調整対応"""
    
    ENDPOINT_RADIUS = 25
    HIT_WIDTH = 15
    CURVATURE_HANDLE_RADIUS = 12
    
    def __init__(self, edge: Edge, source_port: PortItem, target_port: PortItem, parent=None):
        super().__init__(parent)
        self.edge = edge
        self.source_port = source_port
        self.target_port = target_port
        
        # ポートに登録
        source_port.edges.append(self)
        target_port.edges.append(self)
        
        self._setup_style()
        self._setup_interaction()
        self._create_label()
        
        # ドラッグ状態
        self._dragging_endpoint: Optional[str] = None
        self._dragging_curvature = False
        self._hover_curvature = False
        
        # 曲率調整
        self._curvature_offset = QPointF(0, 0)
        self._curvature_strength = 1.0
        
        # エラー状態
        self._error_message: Optional[str] = None
        
        self.update_path()
    
    def _setup_style(self):
        """スタイルを設定"""
        self.setPen(QPen(QColor("#90A4AE"), 2.5, Qt.PenStyle.SolidLine))
        self._normal_pen = self.pen()
        self._hover_pen = QPen(QColor("#FFC107"), 4, Qt.PenStyle.SolidLine)
        self._selected_pen = QPen(QColor("#FF5722"), 4, Qt.PenStyle.SolidLine)
        self._error_pen = QPen(QColor("#F44336"), 3, Qt.PenStyle.DashLine)  # 赤の点線
    
    def _setup_interaction(self):
        """インタラクションを設定"""
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(0)
    
    def _create_label(self):
        """ラベルを作成"""
        self._label = QGraphicsTextItem(self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 9))
        self._label.setVisible(False)
        self._update_label()
    
    def _update_label(self):
        """接続情報ラベルを更新"""
        src_name = self.source_port.node_item.node.name if self.source_port else "?"
        tgt_name = self.target_port.node_item.node.name if self.target_port else "?"
        src_port = self.source_port.port.name if self.source_port else "?"
        tgt_port = self.target_port.port.name if self.target_port else "?"
        self._label.setPlainText(f"{src_name}.{src_port} → {tgt_name}.{tgt_port}")
    
    def _position_label(self):
        """ラベルをエッジの中央に配置"""
        path = self.path()
        if path.elementCount() > 0:
            mid = path.pointAtPercent(0.5)
            self._label.setPos(mid.x() - 50, mid.y() - 20)
    
    def shape(self) -> QPainterPath:
        """当たり判定用の太いパスを返す"""
        stroker = QPainterPathStroker()
        stroker.setWidth(self.HIT_WIDTH)
        return stroker.createStroke(self.path())
    
    # ==================== パブリックメソッド ====================
    
    def update_path(self):
        """パスを更新（ベジェ曲線）- 曲率オフセット対応"""
        start = self.source_port.center_scene_pos()
        end = self.target_port.center_scene_pos()
        
        dx = abs(end.x() - start.x()) / 2
        dx = max(dx, 50) * self._curvature_strength
        
        ctrl1 = QPointF(
            start.x() + dx,
            start.y() + self._curvature_offset.y() * 0.6
        )
        ctrl2 = QPointF(
            end.x() - dx,
            end.y() + self._curvature_offset.y() * 0.6
        )
        
        if self._curvature_offset.x() != 0:
            mid_y_offset = self._curvature_offset.x() * 0.3
            ctrl1.setY(ctrl1.y() + mid_y_offset)
            ctrl2.setY(ctrl2.y() - mid_y_offset)
        
        path = QPainterPath()
        path.moveTo(start)
        path.cubicTo(ctrl1, ctrl2, end)
        
        self.setPath(path)
    
    def get_curvature_handle_pos(self) -> QPointF:
        """曲率調整ハンドルの位置を取得"""
        path = self.path()
        if path.elementCount() > 0:
            return path.pointAtPercent(0.5)
        return QPointF(0, 0)
    
    def reset_curvature(self):
        """曲率をリセット"""
        self._curvature_offset = QPointF(0, 0)
        self._curvature_strength = 1.0
        self.update_path()
    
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
    
    def _near_endpoint(self, pos: QPointF) -> Optional[str]:
        """マウス位置が端点に近いか判定"""
        source_pos = self.source_port.center_scene_pos()
        target_pos = self.target_port.center_scene_pos()
        
        if (pos - source_pos).manhattanLength() < self.ENDPOINT_RADIUS:
            return 'source'
        if (pos - target_pos).manhattanLength() < self.ENDPOINT_RADIUS:
            return 'target'
        return None
    
    def _near_curvature_handle(self, pos: QPointF) -> bool:
        """マウス位置が曲率ハンドルに近いか判定"""
        mid = self.get_curvature_handle_pos()
        return (pos - mid).manhattanLength() < self.CURVATURE_HANDLE_RADIUS + 5
    
    # ==================== イベントハンドラ ====================
    
    def hoverEnterEvent(self, event):
        if not self.isSelected():
            self.setPen(self._hover_pen)
        src_name = self.source_port.node_item.node.name if self.source_port else "?"
        tgt_name = self.target_port.node_item.node.name if self.target_port else "?"
        self.setToolTip(f"{src_name} → {tgt_name}")
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        if not self.isSelected():
            self.setPen(self._normal_pen)
        super().hoverLeaveEvent(event)
    
    def hoverMoveEvent(self, event):
        """ホバー移動 - 曲率ハンドル上でカーソル変更"""
        if self.isSelected() and self._near_curvature_handle(event.scenePos()):
            self._hover_curvature = True
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self._hover_curvature = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)
    
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            if value:
                self.setPen(self._selected_pen)
                self._label.setVisible(True)
                self._position_label()
            else:
                self.setPen(self._normal_pen)
                self._label.setVisible(False)
        return super().itemChange(change, value)
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        """端点近くでクリックするとドラッグ開始"""
        if event.button() == Qt.MouseButton.LeftButton:
            endpoint = self._near_endpoint(event.scenePos())
            if endpoint:
                self._dragging_endpoint = endpoint
                scene = self.scene()
                if scene and hasattr(scene, 'start_edge_reconnection'):
                    scene.start_edge_reconnection(self, endpoint)
                event.accept()
                return
            if self.isSelected() and self._near_curvature_handle(event.scenePos()):
                self._dragging_curvature = True
                event.accept()
                return
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent):
        """ドラッグ中"""
        if self._dragging_endpoint:
            scene = self.scene()
            if scene and hasattr(scene, 'update_edge_reconnection'):
                scene.update_edge_reconnection(event.scenePos())
            event.accept()
        elif self._dragging_curvature:
            start = self.source_port.center_scene_pos()
            end = self.target_port.center_scene_pos()
            mid_original = QPointF((start.x() + end.x()) / 2, (start.y() + end.y()) / 2)
            
            offset = event.scenePos() - mid_original
            max_offset = 200
            offset.setX(max(-max_offset, min(max_offset, offset.x())))
            offset.setY(max(-max_offset, min(max_offset, offset.y())))
            self._curvature_offset = offset
            
            self.update_path()
            self.update()
            event.accept()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent):
        """ドラッグ終了"""
        if self._dragging_endpoint and event.button() == Qt.MouseButton.LeftButton:
            scene = self.scene()
            if scene and hasattr(scene, 'finish_edge_reconnection'):
                scene.finish_edge_reconnection(event.scenePos())
            self._dragging_endpoint = None
            event.accept()
        elif self._dragging_curvature and event.button() == Qt.MouseButton.LeftButton:
            self._dragging_curvature = False
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent):
        """ダブルクリックで曲率をリセット"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._curvature_offset = QPointF(0, 0)
            self.update_path()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)
    
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = None):
        """描画"""
        # エラー状態なら赤いペンを使用
        if self._error_message:
            painter.setPen(self._error_pen)
        else:
            painter.setPen(self.pen())
        painter.drawPath(self.path())
        
        # 選択時にドラッグハンドルを表示
        if self.isSelected():
            self._paint_handles(painter)
        
        # 矢印を描画
        self._paint_arrow(painter)
    
    def _paint_handles(self, painter: QPainter):
        """ハンドルを描画"""
        source_pos = self.source_port.center_scene_pos()
        target_pos = self.target_port.center_scene_pos()
        
        handle_radius = 8
        painter.setBrush(QBrush(QColor("#FFC107")))
        painter.setPen(QPen(QColor("#FF8F00"), 2))
        painter.drawEllipse(source_pos, handle_radius, handle_radius)
        painter.drawEllipse(target_pos, handle_radius, handle_radius)
        
        # 曲率調整ハンドル
        mid = self.get_curvature_handle_pos()
        r = self.CURVATURE_HANDLE_RADIUS
        
        if self._hover_curvature:
            painter.setBrush(QBrush(QColor("#4DD0E1")))
            painter.setPen(QPen(QColor("#00BCD4"), 3))
            r += 2
        else:
            painter.setBrush(QBrush(QColor("#00BCD4")))
            painter.setPen(QPen(QColor("#0097A7"), 2))
        
        diamond = QPainterPath()
        diamond.moveTo(mid.x(), mid.y() - r)
        diamond.lineTo(mid.x() + r, mid.y())
        diamond.lineTo(mid.x(), mid.y() + r)
        diamond.lineTo(mid.x() - r, mid.y())
        diamond.closeSubpath()
        painter.drawPath(diamond)
        
        # リセットヒント
        if self._curvature_offset.manhattanLength() > 5:
            painter.setPen(QPen(QColor("#FFFFFF"), 1))
            painter.setFont(QFont("Arial", 8))
            painter.drawText(mid.x() + r + 4, mid.y() + 4, "⟲")
    
    def _paint_arrow(self, painter: QPainter):
        """矢印を描画"""
        path = self.path()
        if path.elementCount() == 0:
            return
        
        end = self.target_port.center_scene_pos()
        t = 0.95
        p1 = path.pointAtPercent(t)
        
        angle = atan2(end.y() - p1.y(), end.x() - p1.x())
        arrow_size = 12
        
        p2 = QPointF(
            end.x() - arrow_size * cos(angle - pi/6),
            end.y() - arrow_size * sin(angle - pi/6)
        )
        p3 = QPointF(
            end.x() - arrow_size * cos(angle + pi/6),
            end.y() - arrow_size * sin(angle + pi/6)
        )
        
        arrow = QPainterPath()
        arrow.moveTo(end)
        arrow.lineTo(p2)
        arrow.lineTo(p3)
        arrow.closeSubpath()
        
        painter.setBrush(QBrush(self.pen().color()))
        painter.drawPath(arrow)
