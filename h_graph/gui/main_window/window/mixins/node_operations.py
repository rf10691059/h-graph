"""
ノード操作関連のミックスイン
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMessageBox, QInputDialog
from PySide6.QtCore import QPointF

from h_graph import Node, Port, Edge, Point, Graph, NodeRole, PortDirection

if TYPE_CHECKING:
    from ..main import MainWindow


class NodeOperationsMixin:
    """ノード操作機能"""
    
    def _delete_selected(self: "MainWindow") -> None:
        """選択されたアイテムを削除"""
        self._canvas.graph_scene.remove_selected()
    
    def _add_node_dialog(self: "MainWindow") -> None:
        """ノード追加ダイアログを表示"""
        default_name = f"Node_{len(self._current_graph.nodes) + 1}"
        name, ok = QInputDialog.getText(self, "ノード追加", "ノード名:", text=default_name)
        if ok:
            if not name.strip():
                name = default_name
            
            base_pos = QPointF(100, 100)
            final_pos = self._canvas._find_non_overlapping_position(base_pos)
            
            node = Node(
                name=name,
                role=NodeRole.PRIMITIVE,
                position=Point(final_pos.x(), final_pos.y())
            )
            node.add_port(Port(name="in", direction=PortDirection.INPUT))
            node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
            
            self._canvas.graph_scene.add_node(node)
    
    def _group_selected(self: "MainWindow") -> None:
        """選択ノードを内部化"""
        from h_graph.gui.items import NodeItem
        
        selected = self._canvas.graph_scene.selectedItems()
        nodes = [item.node for item in selected if isinstance(item, NodeItem)]
        
        if len(nodes) < 2:
            QMessageBox.warning(self, "内部化", "2つ以上のノードを選択してください")
            return
        
        default_name = f"Group_{len(self._current_graph.nodes) + 1}"
        name, ok = QInputDialog.getText(self, "内部化", "新しいノード名:", text=default_name)
        if ok:
            if not name.strip():
                name = default_name
            
            # グループ化を直接実行（スナップショットベースで管理）
            self._current_graph.group(nodes, name)
            
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._record_snapshot_command(f"内部化: {name}")
            self._log(f"内部化: {name} ({len(nodes)}ノードを内部グラフに移動)")
    
    def _expand_node(self: "MainWindow", node: "Node") -> None:
        """指定ノードを展開（右クリックメニューから）"""
        if node.inner_graph is None:
            return
        if not self._has_inner_content(node):
            QMessageBox.warning(self, "展開", "このノードには内部コンテンツがありません")
            return
        
        self._expand_node_with_edge_preservation(node)
    
    def _ungroup_selected(self: "MainWindow") -> None:
        """選択ノードを展開"""
        from h_graph.gui.items import NodeItem
        
        selected = self._canvas.graph_scene.selectedItems()
        
        for item in selected:
            if isinstance(item, NodeItem):
                node = item.node
                if node.inner_graph is None:
                    continue
                if not self._has_inner_content(node):
                    continue
                
                self._expand_node_with_edge_preservation(node)
                return
        
        QMessageBox.warning(self, "グループ展開", "内容のある複合ノードを選択してください")
    
    def _expand_node_with_edge_preservation(self: "MainWindow", composite_node: Node) -> None:
        """ノードを展開してエッジのつながりを維持（Interface Node対応版）
        
        処理手順:
        1. 外部接続情報を収集
        2. 非Interface Nodeのみをコピー
        3. 内部エッジをコピー（Interface Nodeへの接続はバイパス処理）
        4. 外部エッジをInterface Node経由で内部ノードに直結
        5. 親ノードと古いエッジを削除
        """
        if composite_node.inner_graph is None:
            return
        
        inner_graph = composite_node.inner_graph
        
        # --- Step 1: 外部接続情報を収集 ---
        incoming_edges = []
        outgoing_edges = []
        
        for edge in self._current_graph.edges:
            if edge.target_port.owner is composite_node:
                incoming_edges.append((edge.source_port, edge.target_port.name))
            elif edge.source_port.owner is composite_node:
                outgoing_edges.append((edge.source_port.name, edge.target_port))
        
        self._log(f"展開開始: {composite_node.name}")
        self._log(f"  入力エッジ: {len(incoming_edges)}本, 出力エッジ: {len(outgoing_edges)}本")
        
        base_x = composite_node.position.x
        base_y = composite_node.position.y
        
        # --- Step 2: Interface Node以外のノードをコピー ---
        inner_node_map = {}
        interface_nodes = {}
        
        for inner_node in inner_graph.nodes:
            if inner_node.role == NodeRole.INTERFACE:
                port_name = inner_node.metadata.get("interface_port_name", inner_node.name.replace("IF_", ""))
                interface_nodes[port_name] = inner_node
                self._log(f"  Interface Node検出: {inner_node.name} (ポート: {port_name})")
            else:
                new_node = inner_node.clone()
                new_node.position = Point(
                    base_x + inner_node.position.x,
                    base_y + inner_node.position.y
                )
                self._current_graph.add_node(new_node)
                inner_node_map[inner_node.instance_id] = new_node
                self._log(f"  内部ノード追加: {new_node.name}")
        
        # --- Step 3: 内部エッジをコピー ---
        interface_to_internal = {}
        internal_to_interface = {}
        
        for inner_edge in inner_graph.edges:
            src_owner = inner_edge.source_port.owner
            tgt_owner = inner_edge.target_port.owner
            
            src_is_interface = src_owner.role == NodeRole.INTERFACE
            tgt_is_interface = tgt_owner.role == NodeRole.INTERFACE
            
            if src_is_interface and not tgt_is_interface:
                port_name = src_owner.metadata.get("interface_port_name", src_owner.name.replace("IF_", ""))
                new_tgt = inner_node_map.get(tgt_owner.instance_id)
                if new_tgt:
                    if port_name not in interface_to_internal:
                        interface_to_internal[port_name] = []
                    interface_to_internal[port_name].append((new_tgt, inner_edge.target_port.name))
                    
            elif not src_is_interface and tgt_is_interface:
                port_name = tgt_owner.metadata.get("interface_port_name", tgt_owner.name.replace("IF_", ""))
                new_src = inner_node_map.get(src_owner.instance_id)
                if new_src:
                    if port_name not in internal_to_interface:
                        internal_to_interface[port_name] = []
                    internal_to_interface[port_name].append((new_src, inner_edge.source_port.name))
                    
            elif not src_is_interface and not tgt_is_interface:
                new_src = inner_node_map.get(src_owner.instance_id)
                new_tgt = inner_node_map.get(tgt_owner.instance_id)
                
                if new_src and new_tgt:
                    src_port = new_src.get_port(inner_edge.source_port.name)
                    tgt_port = new_tgt.get_port(inner_edge.target_port.name)
                    
                    if src_port and tgt_port:
                        new_edge = Edge(source_port=src_port, target_port=tgt_port)
                        self._current_graph.add_edge(new_edge)
        
        # --- Step 4: 外部エッジをInterface Node経由で内部ノードに直結 ---
        for ext_port, comp_port_name in incoming_edges:
            targets = interface_to_internal.get(comp_port_name, [])
            for target_node, target_port_name in targets:
                tgt_port = target_node.get_port(target_port_name)
                if tgt_port:
                    new_edge = Edge(source_port=ext_port, target_port=tgt_port)
                    self._current_graph.add_edge(new_edge)
                    self._log(f"  バイパス接続(入力): {ext_port.owner.name}.{ext_port.name} → {target_node.name}.{target_port_name}")
        
        for comp_port_name, ext_port in outgoing_edges:
            sources = internal_to_interface.get(comp_port_name, [])
            for source_node, source_port_name in sources:
                src_port = source_node.get_port(source_port_name)
                if src_port:
                    new_edge = Edge(source_port=src_port, target_port=ext_port)
                    self._current_graph.add_edge(new_edge)
                    self._log(f"  バイパス接続(出力): {source_node.name}.{source_port_name} → {ext_port.owner.name}.{ext_port.name}")
        
        # --- Step 5: 親ノードと古いエッジを削除 ---
        edges_to_remove = [e for e in self._current_graph.edges 
                          if e.source_port.owner is composite_node or e.target_port.owner is composite_node]
        for edge in edges_to_remove:
            self._current_graph.remove_edge(edge)
        
        self._current_graph.remove_node(composite_node)
        
        self._canvas.set_graph(self._current_graph)
        self._update_all()
        
        non_interface_count = len([n for n in inner_graph.nodes if n.role != NodeRole.INTERFACE])
        self._record_snapshot_command(f"グループ展開: {composite_node.name}")
        self._log(f"グループ展開完了: {composite_node.name} ({non_interface_count}ノードを展開、Interface Nodeは解決済み)")
