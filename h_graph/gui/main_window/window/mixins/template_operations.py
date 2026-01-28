"""
テンプレート操作関連のミックスイン
"""

from __future__ import annotations
from typing import TYPE_CHECKING, List, Dict, Optional

from PySide6.QtWidgets import QMessageBox, QInputDialog

from h_graph import Point, Graph, Node, Port, NodeRole, Size, Rect
from h_graph.core.domain.ids import Identity, generate_source_id, generate_instance_id

if TYPE_CHECKING:
    from ..main import MainWindow
    from h_graph.gui.items import NodeItem, EdgeItem


class TemplateOperationsMixin:
    """テンプレート操作機能"""
    
    def _register_as_template(self: "MainWindow") -> None:
        """
        選択範囲をテンプレートとして登録
        """
        from h_graph.gui.items import NodeItem
        
        # 1. 選択されたアイテムを収集
        selected_items = self._canvas.graph_scene.selectedItems()
        selected_nodes_items = [i for i in selected_items if isinstance(i, NodeItem)]
        
        if not selected_nodes_items:
            QMessageBox.information(self, "テンプレート登録", "テンプレート化するノードを選択してください")
            return

        # 2. ユニークなデフォルト名を生成
        base_name = selected_nodes_items[0].node.name if len(selected_nodes_items) == 1 else "New Pattern"
        
        default_name = base_name
        counter = 1
        # 登録済みの名前と重複しなくなるまで連番を付与
        while self._template_registry.get_by_name(default_name):
            default_name = f"{base_name}{counter}"
            counter += 1
        
        # 名前入力ループ
        while True:
            name, ok = QInputDialog.getText(
                self, "テンプレート登録", 
                "テンプレート名:", 
                text=default_name
            )
            if not ok or not name:
                return
            
            # 手動入力された名前についても重複チェック
            if self._template_registry.get_by_name(name):
                QMessageBox.warning(
                    self, "名前の重複", 
                    f"テンプレート '{name}' は既に存在します。\n別の名前を指定してください。"
                )
                default_name = name
                continue
            else:
                break

        # 3. テンプレート用ノードの作成
        template_node: Node
        
        new_source_id = generate_source_id()
        new_instance_id = generate_instance_id()
        
        is_pattern = False
        template_metadata = {}

        if len(selected_nodes_items) == 1:
            # === 単一ノード ===
            original_node = selected_nodes_items[0].node
            template_node = original_node.clone()
            template_node.name = name
            
            template_node._identity = Identity(
                instance_id=new_instance_id,
                source_id=new_source_id,
                semantic_hash=""
            )
            template_node.update_hash()
            
        else:
            # === パターン（複数ノード） ===
            is_pattern = True
            template_metadata = {"is_pattern": True}
            
            template_node = Node(name=name, role=NodeRole.COMPOSITE)
            template_node._identity = Identity(
                instance_id=new_instance_id,
                source_id=new_source_id,
                semantic_hash=""
            )
            
            inner_graph = Graph(name="Template Content")
            template_node.inner_graph = inner_graph
            
            min_x = min(item.node.position.x for item in selected_nodes_items)
            min_y = min(item.node.position.y for item in selected_nodes_items)
            offset = Point(min_x - 50, min_y - 50)

            node_map: Dict[str, Node] = {}
            
            for item in selected_nodes_items:
                original = item.node
                cloned = original.clone()
                cloned.position = original.position - offset
                cloned._identity = Identity.create_new()
                
                inner_graph.add_node(cloned)
                node_map[original.instance_id] = cloned
            
            current_graph_edges = self._current_graph.edges
            selected_ids = set(node_map.keys())
            
            for edge in current_graph_edges:
                src_owner = edge.source_port.owner
                tgt_owner = edge.target_port.owner
                
                if src_owner and tgt_owner:
                    if (src_owner.instance_id in selected_ids and 
                        tgt_owner.instance_id in selected_ids):
                        
                        new_src_node = node_map[src_owner.instance_id]
                        new_tgt_node = node_map[tgt_owner.instance_id]
                        
                        new_src_port = new_src_node.get_port(edge.source_port.name)
                        new_tgt_port = new_tgt_node.get_port(edge.target_port.name)
                        
                        if new_src_port and new_tgt_port:
                            new_edge = edge.clone(new_src_port, new_tgt_port)
                            inner_graph.add_edge(new_edge)

            template_node.update_hash()

        # 4. 登録
        # カテゴリ分けを廃止し、すべて "User" に統一
        self._template_registry.register(
            node=template_node,
            name=name,
            category="User",
            description=f"{name} ({'パターン展開' if is_pattern else '単一コンポーネント'})",
            metadata=template_metadata
        )
        
        self._template_panel.update_templates(self._template_registry.list_all())
        
        self._log(f"テンプレート登録: {name} (Source: {new_source_id[:8]}...)")

    def _remove_template(self: "MainWindow") -> None:
        """テンプレートを削除（選択中のもの）"""
        source_id = self._template_panel.get_current_source_id()
        if source_id:
            self._remove_template_by_id(source_id)
    
    def _remove_template_by_id(self: "MainWindow", source_id: str) -> None:
        """指定したIDのテンプレートを削除"""
        if source_id:
            self._template_registry.unregister(source_id)
            self._template_panel.update_templates(self._template_registry.list_all())
            self._log("テンプレートを削除しました")
    
    def _rename_template(self: "MainWindow", source_id: str, new_name: str) -> None:
        """テンプレートの名前を変更"""
        from PySide6.QtWidgets import QMessageBox
        
        if self._template_registry.rename(source_id, new_name):
            self._template_panel.update_templates(self._template_registry.list_all())
            self._log(f"テンプレート名を変更: {new_name}")
        else:
            QMessageBox.warning(self, "名前変更失敗", "同じ名前のテンプレートが既に存在します")
    
    def _preview_template(self: "MainWindow", source_id: str) -> None:
        """テンプレートのプレビューを表示（グラフビュー）"""
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QGraphicsView, QGraphicsScene
        from PySide6.QtGui import QPainter
        from PySide6.QtCore import Qt
        from h_graph.gui.items import NodeItem, EdgeItem
        
        entry = self._template_registry.get(source_id)
        if not entry:
            return
        
        node = entry.node
        
        # プレビューダイアログを作成
        dialog = QDialog(self)
        dialog.setWindowTitle(f"テンプレートプレビュー: {entry.name}")
        dialog.setMinimumSize(500, 400)
        
        layout = QVBoxLayout(dialog)
        
        # ヘッダー情報
        header = QLabel(f"<h3>{entry.name}</h3><p>{entry.description}</p>")
        header.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(header)
        
        # グラフビューを作成
        scene = QGraphicsScene()
        view = QGraphicsView(scene)
        view.setRenderHint(QPainter.RenderHint.Antialiasing)
        view.setMinimumHeight(250)
        
        # ノードを表示
        if node.is_composite and node.inner_graph:
            # 内部グラフがある場合はそれを表示
            inner = node.inner_graph
            node_items = {}
            
            for n in inner.nodes:
                item = NodeItem(n)
                scene.addItem(item)
                node_items[n.instance_id] = item
            
            for edge in inner.edges:
                src_item = node_items.get(edge.source_port.owner.instance_id)
                tgt_item = node_items.get(edge.target_port.owner.instance_id)
                if src_item and tgt_item:
                    src_port = src_item.get_port_item(edge.source_port.instance_id)
                    tgt_port = tgt_item.get_port_item(edge.target_port.instance_id)
                    if src_port and tgt_port:
                        edge_item = EdgeItem(edge, src_port, tgt_port)
                        scene.addItem(edge_item)
        else:
            # 単一ノードの場合
            item = NodeItem(node)
            scene.addItem(item)
        
        # 全体を表示
        view.fitInView(scene.itemsBoundingRect().adjusted(-30, -30, 30, 30), 
                      Qt.AspectRatioMode.KeepAspectRatio)
        
        layout.addWidget(view)
        
        # 閉じるボタン
        close_btn = QPushButton("閉じる")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        
        dialog.exec()
    
    def _instantiate_template(self: "MainWindow", source_id: str) -> None:
        """テンプレートからインスタンスを生成"""
        entry = self._template_registry.get(source_id)
        if not entry:
            return

        instance = self._template_registry.instantiate(source_id)
        if not instance:
            return

        # 配置すべきサイズを計算
        target_size = Size(100, 60) # デフォルト
        
        nodes_to_place = []
        is_pattern_mode = False

        # パターン展開かどうか判定
        if entry.metadata.get("is_pattern") and instance.is_composite and instance.inner_graph:
            is_pattern_mode = True
            nodes_to_place = list(instance.inner_graph.nodes)
            if nodes_to_place:
                target_size = self._calculate_bounds_size(nodes_to_place)
        else:
            # 単一ノード
            nodes_to_place = [instance]
            target_size = instance.size

        # 重ならない位置を探す（画面中央付近を開始点に）
        view_center = self._canvas.get_view_center()
        # ノードの左上が中央になるよう調整
        start_pos = Point(
            view_center.x() - target_size.width / 2,
            view_center.y() - target_size.height / 2
        )
        place_pos = self._find_free_position(start_pos, target_size)

        if is_pattern_mode:
            # パターン展開配置
            inner_edges = list(instance.inner_graph.edges)
            
            for node in nodes_to_place:
                # パターン内の相対座標を維持して配置
                node.position = place_pos + node.position
                self._canvas.graph_scene.add_node(node)
            
            for edge in inner_edges:
                self._current_graph.add_edge(edge)
                self._canvas.graph_scene._add_edge_item(edge)
            
            self._log(f"テンプレートを展開配置: {entry.name} (Pos: {place_pos.x:.0f},{place_pos.y:.0f})")

        else:
            # 単一ノード配置
            instance.position = place_pos
            self._canvas.graph_scene.add_node(instance)
            self._log(f"テンプレートを配置: {entry.name} (Pos: {place_pos.x:.0f},{place_pos.y:.0f})")

    def _calculate_bounds_size(self, nodes: List[Node]) -> Size:
        """ノード群全体を包含する矩形のサイズを計算"""
        if not nodes:
            return Size(100, 100)
            
        min_x = min(n.position.x for n in nodes)
        min_y = min(n.position.y for n in nodes)
        max_x = max(n.position.x + n.size.width for n in nodes)
        max_y = max(n.position.y + n.size.height for n in nodes)
        
        return Size(max_x - min_x, max_y - min_y)

    def _find_free_position(self, start_pos: Point, target_size: Size) -> Point:
        """
        指定したサイズが既存のノードと重ならない位置を探す。
        単純に右下にずらしていく戦略。
        """
        current_pos = start_pos
        offset_step = 30
        max_attempts = 50  # 無限ループ防止
        
        # 現在のグラフにある全ノードの矩形を取得
        existing_rects = []
        for node in self._current_graph.nodes:
            existing_rects.append(Rect(
                origin=node.position,
                size=node.size
            ))
            
        for _ in range(max_attempts):
            # 配置候補の矩形
            candidate_rect = Rect(origin=current_pos, size=target_size)
            
            # 当たり判定
            has_overlap = False
            for rect in existing_rects:
                if candidate_rect.intersects(rect):
                    has_overlap = True
                    break
            
            if not has_overlap:
                return current_pos
            
            # 重なっていたら右下にずらす
            current_pos = current_pos + Point(offset_step, offset_step)
            
        return current_pos