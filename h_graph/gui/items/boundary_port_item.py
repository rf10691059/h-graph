"""
BoundaryPortItem: 境界ポートの描画アイテム

内部グラフと外部ポートの対応を示す（接続禁止）。
"""

from __future__ import annotations
from typing import TYPE_CHECKING
from PySide6.QtWidgets import (
    QGraphicsRectItem, QGraphicsTextItem, QGraphicsItem,
    QStyleOptionGraphicsItem, QWidget
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont

if TYPE_CHECKING:
    from h_graph.core.domain.models.port import Port


class BoundaryPortItem(QGraphicsRectItem):
    """境界ポート - 内部グラフと外部ポートの対応を示す（接続禁止）
    
    親ノードのポートと内部グラフのポートの対応関係を視覚的に明示する。
    - 入力ポート: 親グラフからデータが流入する境界
    - 出力ポート: 親グラフにデータが流出する境界
    """
    
    def __init__(self, port: Port, is_input: bool, parent_node_name: str, 
                 port_index: int = 0, total_ports: int = 1, parent=None):
        super().__init__(parent)
        self.port = port
        self.is_input = is_input
        self.parent_node_name = parent_node_name
        self.is_boundary = True  # 境界ポートフラグ（接続禁止の判定に使用）
        self.port_index = port_index
        
        self._setup_geometry()
        self._setup_style()
        self._create_labels()
        self._setup_interaction()
    
    def _setup_geometry(self):
        """ジオメトリを設定"""
        self.setRect(0, 0, 140, 60)
    
    def _setup_style(self):
        """スタイルを設定"""
        if self.is_input:
            self._color = QColor("#4CAF50")  # 緑（入力）
        else:
            self._color = QColor("#2196F3")  # 青（出力）
        
        self.setBrush(QBrush(self._color.darker(160)))
        self.setPen(QPen(self._color, 3, Qt.PenStyle.SolidLine))
    
    def _create_labels(self):
        """ラベルを作成"""
        if self.is_input:
            direction_text = "← 外部からの入力"
            arrow_text = "▶"
        else:
            direction_text = "外部への出力 →"
            arrow_text = "◀"
        
        # ポート名ラベル（大きめ）
        self._label = QGraphicsTextItem(f"{arrow_text} {self.port.name}", self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        
        # 親ノード名ラベル
        self._parent_label = QGraphicsTextItem(f"🔗 {self.parent_node_name}", self)
        self._parent_label.setDefaultTextColor(QColor("#90CAF9"))
        self._parent_label.setFont(QFont("Arial", 8))
        
        # 説明ラベル
        self._desc_label = QGraphicsTextItem(direction_text, self)
        self._desc_label.setDefaultTextColor(QColor("#AAAAAA"))
        self._desc_label.setFont(QFont("Arial", 8))
        
        self._position_labels()
    
    def _position_labels(self):
        """ラベルを配置"""
        rect = self.rect()
        
        # 親ノード名（上部）
        self._parent_label.setPos(5, 2)
        
        # ポート名（中央）
        label_rect = self._label.boundingRect()
        x = (rect.width() - label_rect.width()) / 2
        self._label.setPos(x, 18)
        
        # 説明（下部）
        desc_rect = self._desc_label.boundingRect()
        x2 = (rect.width() - desc_rect.width()) / 2
        self._desc_label.setPos(x2, rect.height() - desc_rect.height() - 2)
    
    def _setup_interaction(self):
        """インタラクションを設定"""
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setAcceptHoverEvents(True)
        
        tooltip = f"親ノード '{self.parent_node_name}' の{('入力' if self.is_input else '出力')}ポート: {self.port.name}\n"
        tooltip += "このポートは親グラフとの境界を表します\n"
        tooltip += "⚠️ 内部グラフからの直接接続はできません"
        self.setToolTip(tooltip)
    
    # ==================== イベントハンドラ ====================
    
    def hoverEnterEvent(self, event):
        """ホバー時にハイライト"""
        self.setBrush(QBrush(self._color.darker(130)))
        self.setPen(QPen(self._color.lighter(120), 4))
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        """ホバー解除"""
        self.setBrush(QBrush(self._color.darker(160)))
        self.setPen(QPen(self._color, 3))
        super().hoverLeaveEvent(event)
    
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = None):
        """描画（角丸・矢印付き）"""
        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        
        painter.setBrush(self.brush())
        painter.setPen(self.pen())
        painter.drawPath(path)
        
        # 方向を示す三角形
        self._paint_direction_arrow(painter, rect)
    
    def _paint_direction_arrow(self, painter: QPainter, rect):
        """方向矢印を描画"""
        triangle = QPainterPath()
        cy = rect.height() / 2
        
        if self.is_input:
            # 右向き三角（データが内部に流れる）
            cx = rect.width() - 15
            triangle.moveTo(cx, cy - 8)
            triangle.lineTo(cx + 10, cy)
            triangle.lineTo(cx, cy + 8)
            painter.setBrush(QBrush(QColor("#4CAF50")))
        else:
            # 左向き三角（データが外部に流れる）
            cx = 15
            triangle.moveTo(cx, cy - 8)
            triangle.lineTo(cx - 10, cy)
            triangle.lineTo(cx, cy + 8)
            painter.setBrush(QBrush(QColor("#2196F3")))
        
        triangle.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(triangle)
