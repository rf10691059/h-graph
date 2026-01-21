"""
Graph Items: ノード、エッジ、ポートのQGraphicsItem実装

機能:
- ポートをクリック→ドラッグでエッジ接続
- ノードダブルクリックで内部グラフ表示
- 境界ポートの設定（内部グラフのポートを外部に公開）
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsRectItem, QGraphicsEllipseItem,
    QGraphicsPathItem, QGraphicsTextItem, QGraphicsLineItem,
    QGraphicsSceneMouseEvent, QStyleOptionGraphicsItem, QWidget
)
from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QObject
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QPainterPath, QFont

if TYPE_CHECKING:
    from h_graph.core.domain.models.node import Node
    from h_graph.core.domain.models.port import Port
    from h_graph.core.domain.models.edge import Edge

from h_graph.core.domain.values.types import PortDirection, NodeRole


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
        
        # スタイル設定
        self._setup_style()
        
        # インタラクション
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
    def _setup_style(self):
        """スタイルを設定"""
        if self.port.direction == PortDirection.INPUT:
            self._base_color = QColor("#4CAF50")  # 緑
        elif self.port.direction == PortDirection.OUTPUT:
            self._base_color = QColor("#2196F3")  # 青
        else:
            self._base_color = QColor("#FF9800")  # オレンジ（双方向）
        
        self._apply_normal_style()
        
        # ポート名ラベル
        self._label = QGraphicsTextItem(self)
        self._label.setPlainText(self.port.name)
        self._label.setDefaultTextColor(QColor("#CCCCCC"))
        self._label.setFont(QFont("Arial", 7))
        self._position_label()
    
    def _position_label(self):
        """ラベルを適切な位置に配置"""
        label_rect = self._label.boundingRect()
        if self.port.direction == PortDirection.INPUT:
            # 入力ポートはラベルを右側に
            self._label.setPos(self.RADIUS + 2, -label_rect.height() / 2)
        elif self.port.direction == PortDirection.OUTPUT:
            # 出力ポートはラベルを左側に
            self._label.setPos(-label_rect.width() - self.RADIUS - 2, -label_rect.height() / 2)
        else:
            # その他は上側に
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
    
    def hoverEnterEvent(self, event):
        if not self._is_valid_target:
            self._apply_hover_style()
        self.setToolTip(f"{self.port.name} ({self.port.direction.name})\nクリックして接続")
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        if not self._is_valid_target:
            self._apply_normal_style()
        super().hoverLeaveEvent(event)
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        """クリックで接続開始"""
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            scene = self.scene()
            if scene and hasattr(scene, 'start_connection'):
                scene.start_connection(self)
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
        else:
            super().mouseReleaseEvent(event)
    
    def center_scene_pos(self) -> QPointF:
        """シーン座標での中心位置"""
        return self.scenePos()
    
    def update_edges(self):
        """接続されているエッジを更新"""
        for edge in self.edges:
            edge.update_path()
    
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
            return other.port.direction == PortDirection.INPUT
        elif self.port.direction == PortDirection.INPUT:
            return other.port.direction == PortDirection.OUTPUT
        return True  # DUPLEX


class TempEdgeItem(QGraphicsPathItem):
    """接続中の一時的なエッジ"""
    
    def __init__(self, start_port: PortItem, is_output: bool = True):
        super().__init__()
        self._start_port = start_port  # ポートへの参照を保持
        self._end_pos = start_port.center_scene_pos()
        self._is_output = is_output
        
        # スタイル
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


class NodeItem(QGraphicsRectItem):
    """ノードの描画アイテム - ダブルクリックで内部表示、右下ドラッグでリサイズ"""
    
    RESIZE_HANDLE_SIZE = 12  # リサイズハンドルのサイズ
    MIN_WIDTH = 80
    MIN_HEIGHT = 50
    
    def __init__(self, node: Node, parent=None):
        super().__init__(parent)
        self.node = node
        self.port_items: dict[str, PortItem] = {}
        
        # リサイズ状態
        self._resizing = False
        self._resize_start = None
        self._resize_start_rect = None
        
        # サイズと位置
        self.setRect(0, 0, node.size.width, node.size.height)
        self.setPos(node.position.x, node.position.y)
        
        # スタイル設定
        self._setup_style()
        
        # インタラクション
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        
        # ラベル
        self._label = QGraphicsTextItem(node.name, self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self._center_label()
        
        # ポートを配置
        self._create_ports()
    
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
    
    def has_inner_content(self) -> bool:
        """内部グラフに内容があるかを判定"""
        if self.node.inner_graph is None:
            return False
        # 空のグラフは内容なしとみなす
        return len(self.node.inner_graph.nodes) > 0 or len(self.node.inner_graph.edges) > 0
    
    def _setup_style(self):
        """スタイルを設定 - 内部グラフの有無で色を決定"""
        # 内部に内容がある場合のみ紫（複合）
        if self.has_inner_content():
            color = QColor("#673AB7")  # 紫（複合・内容あり）
        elif self.node.role == NodeRole.TEMPLATE:
            color = QColor("#009688")  # ティール（テンプレート）
        else:
            color = QColor("#37474F")  # グレー（プリミティブ/内容なし）
        
        self._base_color = color
        self.setBrush(QBrush(color))
        self.setPen(QPen(color.lighter(130), 2))
        self.setZValue(1)
    
    def refresh_style(self):
        """スタイルを再設定（内部グラフの変更後に呼ぶ）"""
        self._setup_style()
    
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
    
    def get_port_item(self, port_id: str) -> Optional[PortItem]:
        """ポートアイテムを取得"""
        return self.port_items.get(port_id)
    
    def itemChange(self, change, value):
        """アイテムの変更を処理"""
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            # ノードモデルの位置を更新
            pos = self.pos()
            from h_graph.core.domain.values.geometry import Point
            self.node.position = Point(pos.x(), pos.y())
            
            # エッジを更新
            for port_item in self.port_items.values():
                port_item.update_edges()
            
            # 接続中のTempEdgeも更新（シーンに通知）
            scene = self.scene()
            if scene and hasattr(scene, 'update_temp_edge_for_node'):
                scene.update_temp_edge_for_node(self)
        
        return super().itemChange(change, value)
    
    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent):
        """ダブルクリックで内部グラフを表示"""
        if event.button() == Qt.MouseButton.LeftButton:
            # リサイズハンドルでなければ内部グラフ表示
            if not self._is_in_resize_handle(event.pos()):
                scene = self.scene()
                if scene and hasattr(scene, 'request_enter_node'):
                    scene.request_enter_node(self)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        """マウス押下 - リサイズハンドルチェック"""
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_in_resize_handle(event.pos()):
                self._resizing = True
                self._resize_start = event.scenePos()
                self._resize_start_rect = self.rect()
                event.accept()
                return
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
            
            # エッジを更新
            for port_item in self.port_items.values():
                port_item.update_edges()
            
            event.accept()
            return
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent):
        """マウスリリース - リサイズ完了"""
        if self._resizing and event.button() == Qt.MouseButton.LeftButton:
            self._resizing = False
            # ノードモデルのサイズを更新
            from h_graph.core.domain.values.geometry import Size
            rect = self.rect()
            self.node.size = Size(rect.width(), rect.height())
            
            # シーンに変更を通知
            scene = self.scene()
            if scene and hasattr(scene, 'graph_modified'):
                scene.graph_modified.emit(f"ノードサイズ変更: {self.node.name}")
            
            event.accept()
            return
        super().mouseReleaseEvent(event)
    
    def _reposition_ports(self):
        """サイズ変更後にポートを再配置"""
        rect = self.rect()
        
        input_ports = [p for p in self.node.ports if p.direction == PortDirection.INPUT]
        output_ports = [p for p in self.node.ports if p.direction == PortDirection.OUTPUT]
        other_ports = [p for p in self.node.ports if p.direction == PortDirection.DUPLEX]
        
        # 入力ポート（左側）
        for i, port in enumerate(input_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                y = (i + 1) * rect.height() / (len(input_ports) + 1)
                item.setPos(0, y)
        
        # 出力ポート（右側）
        for i, port in enumerate(output_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                y = (i + 1) * rect.height() / (len(output_ports) + 1)
                item.setPos(rect.width(), y)
        
        # その他のポート（下側）
        for i, port in enumerate(other_ports):
            item = self.port_items.get(port.instance_id)
            if item:
                x = (i + 1) * rect.width() / (len(other_ports) + 1)
                item.setPos(x, rect.height())
    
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
        
        # 選択状態
        if self.isSelected():
            painter.setPen(QPen(QColor("#FFC107"), 3))
        else:
            painter.setPen(self.pen())
        
        painter.drawPath(path)
        
        # 内部グラフインジケータ（すべてのノードに表示）
        painter.setPen(QPen(QColor("#FFFFFF"), 1))
        icon_rect = QRectF(rect.width() - 20, 5, 15, 15)
        
        if self.has_inner_content():
            # 内容ありの複合ノード: 二重四角（塗りつぶし）
            painter.drawRect(icon_rect)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawRect(icon_rect.adjusted(4, 4, -4, -4))
        else:
            # 内容なし: 点線四角（ダブルクリックで内部グラフ作成可能）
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


class EdgeItem(QGraphicsPathItem):
    """エッジの描画アイテム - 端点ドラッグで付け替え可能、曲率調整対応"""
    
    ENDPOINT_RADIUS = 25  # 端点のドラッグ判定半径（広く）
    HIT_WIDTH = 15  # エッジのクリック判定幅
    CURVATURE_HANDLE_RADIUS = 12  # 曲率ハンドルの半径
    
    def __init__(self, edge: Edge, source_port: PortItem, target_port: PortItem, parent=None):
        super().__init__(parent)
        self.edge = edge
        self.source_port = source_port
        self.target_port = target_port
        
        # ポートに登録
        source_port.edges.append(self)
        target_port.edges.append(self)
        
        # スタイル設定
        self._setup_style()
        
        # インタラクション
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(0)
        
        # ドラッグ状態
        self._dragging_endpoint: Optional[str] = None  # 'source' or 'target'
        self._dragging_curvature = False
        self._hover_curvature = False  # 曲率ハンドルをホバー中
        
        # 曲率調整（ユーザーが調整可能）
        self._curvature_offset = QPointF(0, 0)  # 曲線の中央オフセット
        self._curvature_strength = 1.0  # 曲率の強さ（0.0〜2.0）
        
        # パスを更新
        self.update_path()
    
    def shape(self) -> QPainterPath:
        """当たり判定用の太いパスを返す"""
        from PySide6.QtGui import QPainterPathStroker
        stroker = QPainterPathStroker()
        stroker.setWidth(self.HIT_WIDTH)
        return stroker.createStroke(self.path())
    
    def _setup_style(self):
        """スタイルを設定"""
        self.setPen(QPen(QColor("#90A4AE"), 2.5, Qt.PenStyle.SolidLine))
        self._normal_pen = self.pen()
        self._hover_pen = QPen(QColor("#FFC107"), 4, Qt.PenStyle.SolidLine)
        self._selected_pen = QPen(QColor("#FF5722"), 4, Qt.PenStyle.SolidLine)
        
        # 接続情報のラベル（選択時に表示）
        self._label = QGraphicsTextItem(self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 9))
        self._label.setVisible(False)
        self._update_label()
    
    def update_path(self):
        """パスを更新（ベジェ曲線）- 曲率オフセット対応"""
        start = self.source_port.center_scene_pos()
        end = self.target_port.center_scene_pos()
        
        # 制御点を計算（曲率オフセットを適用）
        dx = abs(end.x() - start.x()) / 2
        dx = max(dx, 50) * self._curvature_strength
        
        # 曲率オフセットを適用した制御点
        ctrl1 = QPointF(
            start.x() + dx,
            start.y() + self._curvature_offset.y() * 0.6
        )
        ctrl2 = QPointF(
            end.x() - dx,
            end.y() + self._curvature_offset.y() * 0.6
        )
        
        # 追加のX方向オフセット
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
    
    def hoverEnterEvent(self, event):
        if not self.isSelected():
            self.setPen(self._hover_pen)
        # ツールチップで接続情報を表示
        src_name = self.source_port.node_item.node.name if self.source_port else "?"
        tgt_name = self.target_port.node_item.node.name if self.target_port else "?"
        self.setToolTip(f"{src_name} → {tgt_name}")
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        if not self.isSelected():
            self.setPen(self._normal_pen)
        super().hoverLeaveEvent(event)
    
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
    
    def hoverMoveEvent(self, event):
        """ホバー移動 - 曲率ハンドル上でカーソル変更"""
        if self.isSelected() and self._near_curvature_handle(event.scenePos()):
            self._hover_curvature = True
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self._hover_curvature = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().hoverMoveEvent(event)
    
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
            # 曲率ハンドルのドラッグ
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
            # 曲率を調整（マウス位置から自然なオフセットを計算）
            start = self.source_port.center_scene_pos()
            end = self.target_port.center_scene_pos()
            mid_original = QPointF((start.x() + end.x()) / 2, (start.y() + end.y()) / 2)
            
            # オフセットを計算（範囲を制限して自然な曲線に）
            offset = event.scenePos() - mid_original
            max_offset = 200
            offset.setX(max(-max_offset, min(max_offset, offset.x())))
            offset.setY(max(-max_offset, min(max_offset, offset.y())))
            self._curvature_offset = offset
            
            self.update_path()
            self.update()  # 再描画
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
        painter.setPen(self.pen())
        painter.drawPath(self.path())
        
        # 選択時にドラッグハンドルを表示
        if self.isSelected():
            source_pos = self.source_port.center_scene_pos()
            target_pos = self.target_port.center_scene_pos()
            
            # 端点ハンドルを描画（円）
            handle_radius = 8
            painter.setBrush(QBrush(QColor("#FFC107")))
            painter.setPen(QPen(QColor("#FF8F00"), 2))
            painter.drawEllipse(source_pos, handle_radius, handle_radius)
            painter.drawEllipse(target_pos, handle_radius, handle_radius)
            
            # 曲率調整ハンドルを描画（中央の大きめの菱形）
            mid = self.get_curvature_handle_pos()
            r = self.CURVATURE_HANDLE_RADIUS
            
            # ホバー時はより目立つ色に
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
            
            # 曲率がデフォルトでない場合、リセットヒントを表示
            if self._curvature_offset.manhattanLength() > 5:
                painter.setPen(QPen(QColor("#FFFFFF"), 1))
                painter.setFont(QFont("Arial", 8))
                painter.drawText(mid.x() + r + 4, mid.y() + 4, "⟲")
        
        # 矢印を描画
        path = self.path()
        if path.elementCount() > 0:
            end = self.target_port.center_scene_pos()
            
            t = 0.95
            p1 = path.pointAtPercent(t)
            
            from math import atan2, cos, sin, pi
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
        
        # サイズ
        self.setRect(0, 0, 140, 60)
        
        # スタイル
        if is_input:
            color = QColor("#4CAF50")  # 緑（入力）
            direction_text = "← 外部からの入力"
            arrow_text = "▶"
            border_style = Qt.PenStyle.SolidLine
        else:
            color = QColor("#2196F3")  # 青（出力）
            direction_text = "外部への出力 →"
            arrow_text = "◀"
            border_style = Qt.PenStyle.SolidLine
        
        self.setBrush(QBrush(color.darker(160)))
        self.setPen(QPen(color, 3, border_style))
        
        # ポート名ラベル（大きめ）
        self._label = QGraphicsTextItem(f"{arrow_text} {port.name}", self)
        self._label.setDefaultTextColor(QColor("#FFFFFF"))
        self._label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        
        # 親ノード名ラベル
        self._parent_label = QGraphicsTextItem(f"🔗 {parent_node_name}", self)
        self._parent_label.setDefaultTextColor(QColor("#90CAF9"))
        self._parent_label.setFont(QFont("Arial", 8))
        
        # 説明ラベル
        self._desc_label = QGraphicsTextItem(direction_text, self)
        self._desc_label.setDefaultTextColor(QColor("#AAAAAA"))
        self._desc_label.setFont(QFont("Arial", 8))
        
        self._position_labels()
        
        # インタラクション
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setAcceptHoverEvents(True)
        
        # ツールチップ
        tooltip = f"親ノード '{parent_node_name}' の{('入力' if is_input else '出力')}ポート: {port.name}\\n"
        tooltip += "このポートは親グラフとの境界を表します\\n"
        tooltip += "⚠️ 内部グラフからの直接接続はできません"
        self.setToolTip(tooltip)
    
    def _position_labels(self):
        rect = self.rect()
        
        # 親ノード名（上部）
        parent_rect = self._parent_label.boundingRect()
        self._parent_label.setPos(5, 2)
        
        # ポート名（中央）
        label_rect = self._label.boundingRect()
        x = (rect.width() - label_rect.width()) / 2
        y = 18
        self._label.setPos(x, y)
        
        # 説明（下部）
        desc_rect = self._desc_label.boundingRect()
        x2 = (rect.width() - desc_rect.width()) / 2
        self._desc_label.setPos(x2, rect.height() - desc_rect.height() - 2)
    
    def hoverEnterEvent(self, event):
        """ホバー時にハイライト"""
        color = QColor("#4CAF50") if self.is_input else QColor("#2196F3")
        self.setBrush(QBrush(color.darker(130)))
        self.setPen(QPen(color.lighter(120), 4))
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        """ホバー解除"""
        color = QColor("#4CAF50") if self.is_input else QColor("#2196F3")
        self.setBrush(QBrush(color.darker(160)))
        self.setPen(QPen(color, 3))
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
        if self.is_input:
            # 右向き三角（データが内部に流れる）
            triangle = QPainterPath()
            cx = rect.width() - 15
            cy = rect.height() / 2
            triangle.moveTo(cx, cy - 8)
            triangle.lineTo(cx + 10, cy)
            triangle.lineTo(cx, cy + 8)
            triangle.closeSubpath()
            painter.setBrush(QBrush(QColor("#4CAF50")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(triangle)
        else:
            # 左向き三角（データが外部に流れる）
            triangle = QPainterPath()
            cx = 15
            cy = rect.height() / 2
            triangle.moveTo(cx, cy - 8)
            triangle.lineTo(cx - 10, cy)
            triangle.lineTo(cx, cy + 8)
            triangle.closeSubpath()
            painter.setBrush(QBrush(QColor("#2196F3")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(triangle)
