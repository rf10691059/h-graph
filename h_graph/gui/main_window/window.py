"""
Main Window: 設計書準拠のメインウィンドウ

階層型グラフ編集エンジン (H-Graph GUI) 基本設計書 Rev.2 に基づく実装
"""

from __future__ import annotations
from typing import Optional, List
from pathlib import Path
from datetime import datetime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QToolBar,
    QDockWidget, QListWidget, QListWidgetItem, QLabel,
    QMenuBar, QMenu, QStatusBar, QFileDialog, QMessageBox,
    QInputDialog, QTextEdit, QTabWidget, QFrame, QPushButton,
    QSizePolicy
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QAction, QKeySequence, QFont, QColor

from h_graph.gui.canvas import GraphCanvas
from h_graph.gui.main_window.panels import (
    PropertyPanel, ValidationPanel, HistoryPanel, TemplatePanel
)
from h_graph.gui.main_window.snapshot import SnapshotManager
from h_graph import (
    Graph, Node, Port, Edge,
    PortDirection, PortType, NodeRole, Point, Size,
    JsonSerializer, UndoStack, AddNodeCommand, RemoveNodeCommand,
    GroupNodesCommand, UngroupNodeCommand, ConnectCommand,
    ValidationService, ValidationResult, MerkleHashService,
    TemplateRegistry, TemplateEntry, StructuralDiff
)


class MainWindow(QMainWindow):
    """H-Graph Editor メインウィンドウ"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("H-Graph Editor - 階層型グラフ編集エンジン")
        self.setMinimumSize(1400, 900)
        
        # コアサービス
        self._graph = Graph(name="New Graph")
        self._serializer = JsonSerializer()
        self._undo_stack = UndoStack()
        self._template_registry = TemplateRegistry()
        self._validation_service = ValidationService()
        self._merkle_service = MerkleHashService()
        self._diff_service = StructuralDiff()
        self._current_file: Optional[Path] = None
        
        # スナップショット管理
        self._snapshot_manager = SnapshotManager(self._serializer)
        self._snapshot_manager.set_on_changed(self._update_history_panel)
        
        # 階層ナビゲーション
        self._hierarchy_path: List[Graph] = [self._graph]
        self._current_graph = self._graph
        
        # 履歴ナビゲーション（パスIDのリストとして保持）
        self._history: List[List[str]] = [["__ROOT__"]]
        self._history_index = 0
        
        # UI構築
        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_dock_widgets()
        self._setup_statusbar()
        
        # 初期グラフをセット
        self._canvas.set_graph(self._current_graph)
        self._update_all()
        
        # 初期スナップショット
        self._snapshot_manager.save(self._graph, "初期状態")
        
        # 定期的な検証
        self._validation_timer = QTimer(self)
        self._validation_timer.timeout.connect(self._run_validation)
        self._validation_timer.start(2000)
    
    # ==================== UI構築 ====================
    
    def _setup_ui(self):
        """UIを構築"""
        central = QWidget()
        self.setCentralWidget(central)
        
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        self._breadcrumb_widget = self._create_breadcrumb()
        layout.addWidget(self._breadcrumb_widget)
        
        self._canvas = GraphCanvas()
        layout.addWidget(self._canvas)
        
        # シグナル接続
        self._canvas.graph_scene.node_added.connect(self._on_node_added)
        self._canvas.graph_scene.node_removed.connect(self._on_node_removed)
        self._canvas.graph_scene.edge_added.connect(self._on_edge_added)
        self._canvas.graph_scene.edge_removed.connect(self._on_edge_removed)
        self._canvas.graph_scene.graph_modified.connect(self._on_graph_modified)
        self._canvas.graph_scene.selection_changed.connect(self._on_selection_changed)
        self._canvas.enter_node_requested.connect(self._enter_node)
    
    def _create_breadcrumb(self) -> QWidget:
        """階層ナビゲーションを作成"""
        widget = QFrame()
        widget.setStyleSheet("""
            QFrame {
                background-color: #2D2D2D;
                border-bottom: 1px solid #3D3D3D;
                padding: 4px;
            }
            QPushButton {
                background-color: transparent;
                border: none;
                color: #90CAF9;
                padding: 4px 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #3D3D3D;
                border-radius: 4px;
            }
            QLabel {
                color: #666;
                padding: 0 4px;
            }
        """)
        
        self._breadcrumb_layout = QHBoxLayout(widget)
        self._breadcrumb_layout.setContentsMargins(8, 2, 8, 2)
        self._breadcrumb_layout.setSpacing(0)
        self._breadcrumb_layout.addStretch()
        
        return widget
    
    def _update_breadcrumb(self):
        """パンくずリストを更新"""
        while self._breadcrumb_layout.count() > 1:
            item = self._breadcrumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        for i, graph in enumerate(self._hierarchy_path):
            if i > 0:
                sep = QLabel("›")
                self._breadcrumb_layout.insertWidget(i * 2 - 1, sep)
            
            btn = QPushButton(graph.name or f"Graph_{i}")
            btn.clicked.connect(lambda checked, idx=i: self._navigate_to_level(idx))
            
            if i == len(self._hierarchy_path) - 1:
                btn.setStyleSheet("color: #FFFFFF; font-weight: bold;")
            
            self._breadcrumb_layout.insertWidget(i * 2, btn)
    
    def _setup_menu(self):
        """メニューを構築"""
        menubar = self.menuBar()
        
        # ファイルメニュー
        file_menu = menubar.addMenu("ファイル(&F)")
        
        new_action = QAction("新規(&N)", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._new_graph)
        file_menu.addAction(new_action)
        
        open_action = QAction("開く(&O)...", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._open_graph)
        file_menu.addAction(open_action)
        
        file_menu.addSeparator()
        
        save_action = QAction("保存(&S)", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._save_graph)
        file_menu.addAction(save_action)
        
        save_as_action = QAction("名前を付けて保存(&A)...", self)
        save_as_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        save_as_action.triggered.connect(self._save_graph_as)
        file_menu.addAction(save_as_action)
        
        file_menu.addSeparator()
        
        quit_action = QAction("終了(&Q)", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)
        
        # 編集メニュー
        edit_menu = menubar.addMenu("編集(&E)")
        
        undo_action = QAction("元に戻す(&U)", self)
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        undo_action.triggered.connect(self._undo)
        edit_menu.addAction(undo_action)
        
        redo_action = QAction("やり直す(&R)", self)
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        redo_action.triggered.connect(self._redo)
        edit_menu.addAction(redo_action)
        
        edit_menu.addSeparator()
        
        delete_action = QAction("削除(&D)", self)
        delete_action.setShortcut(QKeySequence.StandardKey.Delete)
        delete_action.triggered.connect(self._delete_selected)
        edit_menu.addAction(delete_action)
        
        edit_menu.addSeparator()
        
        group_action = QAction("ノードを内部化(&G)", self)
        group_action.setShortcut(Qt.Modifier.CTRL | Qt.Key.Key_G)
        group_action.triggered.connect(self._group_selected)
        edit_menu.addAction(group_action)
        
        ungroup_action = QAction("内部を展開(&U)", self)
        ungroup_action.setShortcut(Qt.Modifier.CTRL | Qt.Modifier.SHIFT | Qt.Key.Key_G)
        ungroup_action.triggered.connect(self._ungroup_selected)
        edit_menu.addAction(ungroup_action)
        
        # ノードメニュー
        node_menu = menubar.addMenu("ノード(&N)")
        
        add_node_action = QAction("ノードを追加(&A)...", self)
        add_node_action.setShortcut(Qt.Modifier.CTRL | Qt.Key.Key_N)
        add_node_action.triggered.connect(self._add_node_dialog)
        node_menu.addAction(add_node_action)
        
        node_menu.addSeparator()
        
        enter_node_action = QAction("ノード内部へ(&E)", self)
        enter_node_action.setShortcut(Qt.Key.Key_Return)
        enter_node_action.triggered.connect(self._enter_selected_node)
        node_menu.addAction(enter_node_action)
        
        exit_node_action = QAction("親に戻る(&X)", self)
        exit_node_action.setShortcut(Qt.Key.Key_Escape)
        exit_node_action.triggered.connect(self._exit_to_parent)
        node_menu.addAction(exit_node_action)
        
        node_menu.addSeparator()
        
        register_template_action = QAction("テンプレートとして登録(&T)...", self)
        register_template_action.triggered.connect(self._register_as_template)
        node_menu.addAction(register_template_action)
        
        # 検証メニュー
        validate_menu = menubar.addMenu("検証(&V)")
        
        validate_now_action = QAction("今すぐ検証(&V)", self)
        validate_now_action.setShortcut(Qt.Modifier.CTRL | Qt.Key.Key_B)
        validate_now_action.triggered.connect(self._run_validation)
        validate_menu.addAction(validate_now_action)
        
        validate_menu.addSeparator()
        
        compare_hash_action = QAction("Semantic Hash 比較(&H)...", self)
        compare_hash_action.triggered.connect(self._compare_hashes)
        validate_menu.addAction(compare_hash_action)
        
        diff_action = QAction("構造差分を検出(&D)...", self)
        diff_action.triggered.connect(self._show_structural_diff)
        validate_menu.addAction(diff_action)
        
        # 表示メニュー
        self._view_menu = menubar.addMenu("表示(&W)")
        
        fit_action = QAction("全体を表示(&F)", self)
        fit_action.setShortcut(Qt.Key.Key_F)
        fit_action.triggered.connect(self._canvas.fit_in_view)
        self._view_menu.addAction(fit_action)
        
        reset_zoom_action = QAction("ズームをリセット(&R)", self)
        reset_zoom_action.triggered.connect(self._canvas._reset_zoom)
        self._view_menu.addAction(reset_zoom_action)
        
        self._view_menu.addSeparator()
        
        # パネル表示トグル（Dockの復活用 - _setup_dock_widgets後に追加される）
        
        # ヘルプメニュー
        help_menu = menubar.addMenu("ヘルプ(&H)")
        
        about_action = QAction("H-Graphについて(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_toolbar(self):
        """ツールバーを構築"""
        main_toolbar = QToolBar("メイン")
        main_toolbar.setIconSize(QSize(20, 20))
        main_toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(main_toolbar)
        
        self._back_action = main_toolbar.addAction("◀ 戻る", self._go_back)
        self._back_action.setToolTip("前に表示していたグラフに戻る")
        self._forward_action = main_toolbar.addAction("進む ▶", self._go_forward)
        self._forward_action.setToolTip("次のグラフに進む")
        main_toolbar.addAction("▲ 親へ", self._exit_to_parent)
        
        main_toolbar.addSeparator()
        
        main_toolbar.addAction("新規", self._new_graph)
        main_toolbar.addAction("開く", self._open_graph)
        main_toolbar.addAction("保存", self._save_graph)
        
        main_toolbar.addSeparator()
        
        main_toolbar.addAction("戻す", self._undo)
        # 「やり直す」は正しく動作するようになったが、UIシンプル化のため削除
        
        main_toolbar.addSeparator()
        
        main_toolbar.addAction("ノード追加", self._add_node_dialog)
        main_toolbar.addAction("内部化", self._group_selected)
        main_toolbar.addAction("展開", self._ungroup_selected)
        
        main_toolbar.addSeparator()
        
        main_toolbar.addAction("検証", self._run_validation)
        main_toolbar.addAction("全体表示", self._canvas.fit_in_view)
    
    def _setup_dock_widgets(self):
        """ドックウィジェットを構築"""
        # 左側: ノード一覧 + テンプレート
        self._left_dock = QDockWidget("ブラウザ", self)
        self._left_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | 
                                  Qt.DockWidgetArea.RightDockWidgetArea)
        
        left_tabs = QTabWidget()
        
        self._node_list = QListWidget()
        self._node_list.itemClicked.connect(self._on_node_list_clicked)
        self._node_list.itemDoubleClicked.connect(self._on_node_list_double_clicked)
        left_tabs.addTab(self._node_list, "ノード")
        
        self._template_panel = TemplatePanel()
        self._template_panel.template_double_clicked.connect(self._instantiate_template)
        self._template_panel.register_clicked.connect(self._register_as_template)
        self._template_panel.remove_clicked.connect(self._remove_template)
        left_tabs.addTab(self._template_panel, "テンプレート")
        
        self._left_dock.setWidget(left_tabs)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._left_dock)
        
        # 右側: プロパティ
        self._prop_dock = QDockWidget("プロパティ", self)
        self._prop_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | 
                                  Qt.DockWidgetArea.RightDockWidgetArea)
        
        self._property_panel = PropertyPanel()
        self._property_panel.port_order_changed.connect(self._on_port_order_changed)
        self._prop_dock.setWidget(self._property_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._prop_dock)
        
        # 下部: 検証 + 履歴 + ログ
        self._bottom_dock = QDockWidget("情報", self)
        self._bottom_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        
        bottom_tabs = QTabWidget()
        
        self._validation_panel = ValidationPanel()
        bottom_tabs.addTab(self._validation_panel, "検証")
        
        self._history_panel = HistoryPanel()
        bottom_tabs.addTab(self._history_panel, "履歴")
        
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setFont(QFont("Menlo", 10))
        bottom_tabs.addTab(self._log_text, "ログ")
        
        self._bottom_dock.setWidget(bottom_tabs)
        self._bottom_dock.setMaximumHeight(200)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._bottom_dock)
        
        # 表示メニューにDockのトグルアクションを追加
        self._view_menu.addAction(self._left_dock.toggleViewAction())
        self._view_menu.addAction(self._prop_dock.toggleViewAction())
        self._view_menu.addAction(self._bottom_dock.toggleViewAction())
        
        # デフォルトテンプレートを追加
        self._add_default_templates()
    
    def _add_default_templates(self):
        """デフォルトテンプレートを追加"""
        templates = [
            ("入力ノード", NodeRole.PRIMITIVE, [("out", PortDirection.OUTPUT)]),
            ("出力ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT)]),
            ("処理ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT), ("out", PortDirection.OUTPUT)]),
            ("分岐ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT), ("out1", PortDirection.OUTPUT), ("out2", PortDirection.OUTPUT)]),
            ("合流ノード", NodeRole.PRIMITIVE, [("in1", PortDirection.INPUT), ("in2", PortDirection.INPUT), ("out", PortDirection.OUTPUT)]),
        ]
        
        for name, role, ports in templates:
            node = Node(name=name, role=role)
            for port_name, direction in ports:
                node.add_port(Port(name=port_name, direction=direction))
            
            self._template_registry.register(
                node=node,
                name=name,
                category="基本",
                description=f"{name}テンプレート"
            )
        
        self._template_panel.update_templates(self._template_registry.list_all())
    
    def _setup_statusbar(self):
        """ステータスバーを構築"""
        self._statusbar = QStatusBar()
        self.setStatusBar(self._statusbar)
        
        self._status_label = QLabel("準備完了")
        self._statusbar.addWidget(self._status_label, 1)
        
        self._level_label = QLabel("階層: 0")
        self._level_label.setStyleSheet("color: #90CAF9;")
        self._statusbar.addPermanentWidget(self._level_label)
        
        self._graph_hash_label = QLabel()
        self._graph_hash_label.setStyleSheet("color: #FFB74D;")
        self._statusbar.addPermanentWidget(self._graph_hash_label)
        
        self._node_count_label = QLabel("ノード: 0")
        self._statusbar.addPermanentWidget(self._node_count_label)
        
        self._edge_count_label = QLabel("エッジ: 0")
        self._statusbar.addPermanentWidget(self._edge_count_label)
    
    # ==================== 更新 ====================
    
    def _update_all(self):
        """全体を更新"""
        self._update_title()
        self._update_breadcrumb()
        self._update_node_list()
        self._update_graph_hash()
        self._update_history_panel()
        self._level_label.setText(f"階層: {len(self._hierarchy_path) - 1}")
    
    def _update_title(self):
        """タイトルを更新"""
        title = "H-Graph Editor"
        if self._graph:
            title += f" - {self._graph.name}"
        if self._current_file:
            title += f" ({self._current_file.name})"
        self.setWindowTitle(title)
    
    def _update_node_list(self):
        """ノードリストを更新（Interface Nodeは除外）"""
        self._node_list.clear()
        for node in self._current_graph.nodes:
            # Interface Nodeはリストに表示しない
            if node.role == NodeRole.INTERFACE:
                continue
            
            has_content = self._has_inner_content(node)
            prefix = "📦 " if has_content else "⬡ "
            
            item = QListWidgetItem(f"{prefix}{node.name}")
            item.setData(Qt.ItemDataRole.UserRole, node.instance_id)
            item.setToolTip(
                f"Instance ID: {node.instance_id[:16]}...\n"
                f"Semantic Hash: {node.semantic_hash[:16]}..."
            )
            self._node_list.addItem(item)
        
        # Interface Node以外のノードをカウント
        non_interface_nodes = [
            n for n in self._current_graph.nodes
            if n.role != NodeRole.INTERFACE
        ]
        
        self._node_count_label.setText(f"ノード: {len(non_interface_nodes)}")
        self._edge_count_label.setText(f"エッジ: {len(self._current_graph.edges)}")
    
    def _has_inner_content(self, node: Node) -> bool:
        """内部グラフに実際のコンテンツがあるか判定（Interface Nodeは除外）"""
        if node.inner_graph is None:
            return False
        non_interface = [
            n for n in node.inner_graph.nodes
            if n.role != NodeRole.INTERFACE
        ]
        return len(non_interface) > 0 or len(node.inner_graph.edges) > 0
    
    def _update_graph_hash(self):
        """グラフハッシュを更新"""
        hash_val = self._graph.semantic_hash
        self._graph_hash_label.setText(f"Hash: {hash_val[:12]}...")
        self._graph_hash_label.setToolTip(f"Semantic Hash: {hash_val}")
    
    def _update_history_panel(self):
        """履歴パネルを更新"""
        self._history_panel.update_history(self._undo_stack)
    
    def _log(self, message: str):
        """ログを追加"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
        self._status_label.setText(message)
    
    # ==================== イベントハンドラ ====================
    
    def _on_node_added(self, node):
        self._update_node_list()
        self._update_graph_hash()
        self._snapshot_manager.save(self._graph, f"ノード追加: {node.name}")
        self._log(f"ノード追加: {node.name} (Hash: {node.semantic_hash[:8]}...)")
    
    def _on_node_removed(self, node):
        self._update_node_list()
        self._update_graph_hash()
        self._snapshot_manager.save(self._graph, f"ノード削除: {node.name}")
        self._log(f"ノード削除: {node.name}")
    
    def _on_edge_added(self, edge):
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._snapshot_manager.save(self._graph, f"エッジ追加: {src_name} → {tgt_name}")
        self._log(f"エッジ追加: {src_name} → {tgt_name}")
    
    def _on_edge_removed(self, edge):
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._snapshot_manager.save(self._graph, f"エッジ削除: {src_name} → {tgt_name}")
        self._log(f"エッジ削除: {src_name} → {tgt_name}")
    
    def _on_graph_modified(self, description: str):
        self._update_graph_hash()
        self._snapshot_manager.save(self._graph, description)
        self._log(description)
    
    def _on_selection_changed(self):
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        for item in selected:
            if isinstance(item, NodeItem):
                self._property_panel.update_properties(item.node)
                return
        
        self._property_panel.update_properties(None)
    
    def _on_node_list_clicked(self, item: QListWidgetItem):
        node_id = item.data(Qt.ItemDataRole.UserRole)
        node_item = self._canvas.graph_scene.get_node_item(node_id)
        if node_item:
            self._canvas.graph_scene.clearSelection()
            node_item.setSelected(True)
            self._canvas.centerOn(node_item)
            self._property_panel.update_properties(node_item.node)
    
    def _on_node_list_double_clicked(self, item: QListWidgetItem):
        node_id = item.data(Qt.ItemDataRole.UserRole)
        for node in self._current_graph.nodes:
            if node.instance_id == node_id and node.is_composite:
                self._enter_node(node)
                break
    
    def _on_port_order_changed(self, node_id: str, port_name: str, direction: str):
        """ポート順序変更ハンドラ"""
        # ノードを検索
        node = None
        for n in self._current_graph.nodes:
            if n.instance_id == node_id:
                node = n
                break
        
        if node is None:
            return
        
        # ポート順序を変更
        if node.move_port(port_name, direction):
            # NodeItemを再構築（ポート位置の再計算）
            node_item = self._canvas.graph_scene.get_node_item(node_id)
            if node_item:
                new_item = self._canvas.graph_scene._rebuild_node_item(node_item)
                # プロパティパネルを更新
                self._property_panel.update_properties(node)
                self._snapshot_manager.save(self._graph, f"ポート順序変更: {node.name}")
                self._log(f"ポート '{port_name}' を{direction}へ移動")
    
    # ==================== ナビゲーション ====================
    
    def _navigate_to_level(self, level: int):
        """指定レベルに移動"""
        if level < len(self._hierarchy_path):
            self._cleanup_empty_inner_graphs()
            
            self._hierarchy_path = self._hierarchy_path[:level + 1]
            self._current_graph = self._hierarchy_path[-1]
            self._canvas.set_graph(self._current_graph)
            self._canvas.graph_scene.refresh_all_node_styles()
            self._update_breadcrumb()
            self._update_node_list()
            self._add_to_history(self._current_graph)
    
    def _cleanup_empty_inner_graphs(self):
        """空の内部グラフを削除（Interface Nodeのみの場合も空とみなす）"""
        for i in range(len(self._hierarchy_path) - 1, 0, -1):
            current = self._hierarchy_path[i]
            parent = self._hierarchy_path[i - 1]
            
            for node in parent.nodes:
                if node.inner_graph is current:
                    # Interface Node以外のノードをカウント
                    non_interface_nodes = [
                        n for n in current.nodes 
                        if n.role != NodeRole.INTERFACE
                    ]
                    if len(non_interface_nodes) == 0 and len(current.edges) == 0:
                        node.inner_graph = None
                        self._log(f"空の内部グラフを削除: {node.name}")
                    break
    
    def _add_to_history(self, graph: Graph):
        """履歴に追加 - 階層パスをID列として保存"""
        # 現在の階層パスをノードIDのリストとして保存
        path_ids = self._get_current_path_ids()
        
        if self._history_index < len(self._history) - 1:
            self._history = self._history[:self._history_index + 1]
        if not self._history or self._history[-1] != path_ids:
            self._history.append(path_ids)
            self._history_index = len(self._history) - 1
    
    def _get_current_path_ids(self) -> List[str]:
        """現在の階層パスをノードIDのリストとして取得"""
        # ルートはNone、それ以降は親ノードのinstance_idを記録
        path_ids = []
        for i, graph in enumerate(self._hierarchy_path):
            if i == 0:
                path_ids.append("__ROOT__")
            else:
                # 親グラフから現在のグラフを持つノードを探す
                parent_graph = self._hierarchy_path[i - 1]
                for node in parent_graph.nodes:
                    if node.inner_graph is graph:
                        path_ids.append(node.instance_id)
                        break
        return path_ids
    
    def _go_back(self):
        """履歴を戻る"""
        if self._history_index > 0:
            self._history_index -= 1
            path_ids = self._history[self._history_index]
            self._navigate_to_path_ids(path_ids)
    
    def _go_forward(self):
        """履歴を進む"""
        if self._history_index < len(self._history) - 1:
            self._history_index += 1
            path_ids = self._history[self._history_index]
            self._navigate_to_path_ids(path_ids)
    
    def _navigate_to_path_ids(self, path_ids: List[str]):
        """IDリストからグラフに移動"""
        # ルートから再構築
        self._hierarchy_path = [self._graph]
        current = self._graph
        
        for i, path_id in enumerate(path_ids):
            if path_id == "__ROOT__":
                continue
            
            # 現在のグラフから該当するノードを探す
            found = False
            for node in current.nodes:
                if node.instance_id == path_id and node.inner_graph is not None:
                    self._hierarchy_path.append(node.inner_graph)
                    current = node.inner_graph
                    found = True
                    break
            
            if not found:
                # ノードが見つからない場合は途中で終了
                break
        
        self._current_graph = self._hierarchy_path[-1]
        self._canvas.set_graph(self._current_graph)
        self._update_breadcrumb()
        self._update_node_list()
    
    def _navigate_to_graph(self, target: Graph):
        """グラフに直接移動"""
        self._rebuild_hierarchy_path(target)
        self._current_graph = target
        self._canvas.set_graph(self._current_graph)
        self._update_breadcrumb()
        self._update_node_list()
    
    def _rebuild_hierarchy_path(self, target: Graph):
        """ターゲットグラフへのパスを再構築"""
        def find_path(current: Graph, target: Graph, path: List[Graph]) -> Optional[List[Graph]]:
            if current is target:
                return path
            for node in current.nodes:
                if node.inner_graph is not None:
                    result = find_path(node.inner_graph, target, path + [node.inner_graph])
                    if result is not None:
                        return result
            return None
        
        path = find_path(self._graph, target, [self._graph])
        if path:
            self._hierarchy_path = path
        else:
            self._hierarchy_path = [self._graph]
    
    def _enter_node(self, node: Node):
        """ノード内部に入る"""
        if node.inner_graph is None:
            inner = Graph(name=f"{node.name}_内部")
            node.inner_graph = inner
            self._log(f"ノード '{node.name}' に内部グラフを作成")
        
        self._hierarchy_path.append(node.inner_graph)
        self._current_graph = node.inner_graph
        self._canvas.graph_scene.set_graph(self._current_graph, parent_node=node)
        self._update_breadcrumb()
        self._update_node_list()
        self._add_to_history(self._current_graph)
        self._log(f"ノード '{node.name}' の内部に移動")
    
    def _enter_selected_node(self):
        """選択ノードの内部に入る"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        for item in selected:
            if isinstance(item, NodeItem):
                self._enter_node(item.node)
                return
    
    def _exit_to_parent(self):
        """親階層に戻る"""
        if len(self._hierarchy_path) > 1:
            self._navigate_to_level(len(self._hierarchy_path) - 2)
    
    # ==================== Undo/Redo ====================
    
    def _undo(self):
        """元に戻す"""
        desc = self._snapshot_manager.get_current_description()
        restored = self._snapshot_manager.undo()
        if restored:
            self._graph = restored
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._canvas.set_graph(self._current_graph)
            self._update_breadcrumb()
            self._update_all()
            self._log(f"元に戻しました: {desc}")
        else:
            self._log("元に戻す操作がありません")
    
    def _redo(self):
        """やり直す"""
        desc = self._snapshot_manager.get_redo_description()
        restored = self._snapshot_manager.redo()
        if restored:
            self._graph = restored
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._canvas.set_graph(self._current_graph)
            self._update_breadcrumb()
            self._update_all()
            self._log(f"やり直しました: {desc}")
        else:
            self._log("やり直す操作がありません")
    
    # ==================== ファイル操作 ====================
    
    def _new_graph(self):
        name, ok = QInputDialog.getText(self, "新規グラフ", "グラフ名:")
        if ok and name:
            self._graph = Graph(name=name)
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._current_file = None
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._log(f"新規グラフ作成: {name}")
    
    def _open_graph(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "グラフを開く", "", "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            try:
                self._graph = self._serializer.load(path)
                self._hierarchy_path = [self._graph]
                self._current_graph = self._graph
                self._current_file = Path(path)
                self._canvas.set_graph(self._current_graph)
                self._update_all()
                self._canvas.fit_in_view()
                self._log(f"ファイルを開きました: {path}")
            except Exception as e:
                QMessageBox.critical(self, "エラー", f"ファイルを開けませんでした:\n{e}")
    
    def _save_graph(self):
        if self._current_file:
            self._do_save(self._current_file)
        else:
            self._save_graph_as()
    
    def _save_graph_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "グラフを保存", f"{self._graph.name}.json", 
            "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            self._do_save(Path(path))
    
    def _do_save(self, path: Path):
        try:
            self._serializer.save(self._graph, path)
            self._current_file = path
            self._update_title()
            self._log(f"ファイルを保存しました: {path}")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"ファイルを保存できませんでした:\n{e}")
    
    # ==================== ノード操作 ====================
    
    def _delete_selected(self):
        self._canvas.graph_scene.remove_selected()
    
    def _add_node_dialog(self):
        default_name = f"Node_{len(self._current_graph.nodes) + 1}"
        name, ok = QInputDialog.getText(self, "ノード追加", "ノード名:", text=default_name)
        if ok:
            if not name.strip():
                name = default_name
            
            from PySide6.QtCore import QPointF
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
    
    def _group_selected(self):
        """選択ノードを内部化"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        nodes = [item.node for item in selected if isinstance(item, NodeItem)]
        
        if len(nodes) < 2:
            QMessageBox.warning(self, "内部化", "2つ以上のノードを選択してください")
            return
        
        # デフォルト名を生成
        default_name = f"Group_{len(self._current_graph.nodes) + 1}"
        name, ok = QInputDialog.getText(self, "内部化", "新しいノード名:", text=default_name)
        if ok:
            if not name.strip():
                name = default_name
            cmd = GroupNodesCommand(self._current_graph, nodes, name)
            self._undo_stack.execute(cmd)
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._snapshot_manager.save(self._graph, f"内部化: {name}")
            self._log(f"内部化: {name} ({len(nodes)}ノードを内部グラフに移動)")
    
    def _ungroup_selected(self):
        """選択ノードを展開"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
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
    
    def _expand_node_with_edge_preservation(self, composite_node: Node):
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
        # 親ノードへの入力エッジ: (外部source_port, 親ノードのポート名)
        incoming_edges = []
        # 親ノードからの出力エッジ: (親ノードのポート名, 外部target_port)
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
        inner_node_map = {}  # old_instance_id -> new_node
        interface_nodes = {}  # port_name -> interface_node (元のInterface Node)
        
        for inner_node in inner_graph.nodes:
            if inner_node.role == NodeRole.INTERFACE:
                # Interface Nodeは記録のみ、コピーしない
                port_name = inner_node.metadata.get("interface_port_name", inner_node.name.replace("IF_", ""))
                interface_nodes[port_name] = inner_node
                self._log(f"  Interface Node検出: {inner_node.name} (ポート: {port_name})")
            else:
                # 通常ノードはコピー
                new_node = inner_node.clone()
                new_node.position = Point(
                    base_x + inner_node.position.x,
                    base_y + inner_node.position.y
                )
                self._current_graph.add_node(new_node)
                inner_node_map[inner_node.instance_id] = new_node
                self._log(f"  内部ノード追加: {new_node.name}")
        
        # --- Step 3: 内部エッジをコピー（Interface Node接続はバイパス情報として記録） ---
        # Interface Nodeからの出力先を記録: port_name -> [(target_node, target_port_name)]
        interface_to_internal = {}
        # Interface Nodeへの入力元を記録: port_name -> [(source_node, source_port_name)]
        internal_to_interface = {}
        
        for inner_edge in inner_graph.edges:
            src_owner = inner_edge.source_port.owner
            tgt_owner = inner_edge.target_port.owner
            
            src_is_interface = src_owner.role == NodeRole.INTERFACE
            tgt_is_interface = tgt_owner.role == NodeRole.INTERFACE
            
            if src_is_interface and not tgt_is_interface:
                # Interface Node → 内部ノード（入力Interface）
                port_name = src_owner.metadata.get("interface_port_name", src_owner.name.replace("IF_", ""))
                new_tgt = inner_node_map.get(tgt_owner.instance_id)
                if new_tgt:
                    if port_name not in interface_to_internal:
                        interface_to_internal[port_name] = []
                    interface_to_internal[port_name].append((new_tgt, inner_edge.target_port.name))
                    
            elif not src_is_interface and tgt_is_interface:
                # 内部ノード → Interface Node（出力Interface）
                port_name = tgt_owner.metadata.get("interface_port_name", tgt_owner.name.replace("IF_", ""))
                new_src = inner_node_map.get(src_owner.instance_id)
                if new_src:
                    if port_name not in internal_to_interface:
                        internal_to_interface[port_name] = []
                    internal_to_interface[port_name].append((new_src, inner_edge.source_port.name))
                    
            elif not src_is_interface and not tgt_is_interface:
                # 通常の内部エッジ（両端が非Interface）
                new_src = inner_node_map.get(src_owner.instance_id)
                new_tgt = inner_node_map.get(tgt_owner.instance_id)
                
                if new_src and new_tgt:
                    src_port = new_src.get_port(inner_edge.source_port.name)
                    tgt_port = new_tgt.get_port(inner_edge.target_port.name)
                    
                    if src_port and tgt_port:
                        new_edge = Edge(source_port=src_port, target_port=tgt_port)
                        self._current_graph.add_edge(new_edge)
        
        # --- Step 4: 外部エッジをInterface Node経由で内部ノードに直結 ---
        # 入力バイパス: 外部 → Interface → 内部 を 外部 → 内部 に
        for ext_port, comp_port_name in incoming_edges:
            targets = interface_to_internal.get(comp_port_name, [])
            for target_node, target_port_name in targets:
                tgt_port = target_node.get_port(target_port_name)
                if tgt_port:
                    new_edge = Edge(source_port=ext_port, target_port=tgt_port)
                    self._current_graph.add_edge(new_edge)
                    self._log(f"  バイパス接続(入力): {ext_port.owner.name}.{ext_port.name} → {target_node.name}.{target_port_name}")
        
        # 出力バイパス: 内部 → Interface → 外部 を 内部 → 外部 に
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
        self._snapshot_manager.save(self._graph, f"グループ展開: {composite_node.name}")
        self._log(f"グループ展開完了: {composite_node.name} ({non_interface_count}ノードを展開、Interface Nodeは解決済み)")
    
    # ==================== テンプレート ====================
    
    def _register_as_template(self):
        """選択ノードをテンプレートとして登録"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        for item in selected:
            if isinstance(item, NodeItem):
                name, ok = QInputDialog.getText(
                    self, "テンプレート登録", 
                    "テンプレート名:", 
                    text=item.node.name
                )
                if ok and name:
                    self._template_registry.register(
                        node=item.node.clone(),
                        name=name,
                        category="ユーザー定義",
                        description=f"{name}テンプレート"
                    )
                    self._template_panel.update_templates(self._template_registry.list_all())
                    self._log(f"テンプレート登録: {name} (Hash: {item.node.semantic_hash[:8]}...)")
                return
        
        QMessageBox.information(self, "テンプレート登録", "ノードを選択してください")
    
    def _remove_template(self):
        """テンプレートを削除"""
        source_id = self._template_panel.get_current_source_id()
        if source_id:
            self._template_registry.unregister(source_id)
            self._template_panel.update_templates(self._template_registry.list_all())
            self._log("テンプレートを削除しました")
    
    def _instantiate_template(self, source_id: str):
        """テンプレートからインスタンスを生成"""
        entry = self._template_registry.get(source_id)
        
        if entry:
            instance = entry.node.clone()
            instance.position = Point(200, 200)
            
            self._canvas.graph_scene.add_node(instance)
            self._log(f"テンプレートをインスタンス化: {entry.name} (Source: {source_id[:8]}...)")
    
    # ==================== 検証 ====================
    
    def _run_validation(self):
        """検証を実行し、エラー箇所を可視化"""
        result = self._validation_service.validate(self._graph)
        self._validation_panel.update_result(result)
        
        # 全エラー表示をクリア
        self._clear_validation_errors()
        
        # エラー箇所を可視化
        if not result.is_valid:
            self._visualize_validation_errors(result)
        
        return result
    
    def _clear_validation_errors(self):
        """全ての検証エラー表示をクリア"""
        for node_item in self._canvas.graph_scene._node_items.values():
            node_item.clear_error()
        for edge_item in self._canvas.graph_scene._edge_items.values():
            edge_item.clear_error()
    
    def _visualize_validation_errors(self, result):
        """検証エラーを可視化（エッジ/ノードを赤く表示）"""
        for issue in result.issues:
            if issue.element_id:
                # エッジのエラー
                if issue.element_id in self._canvas.graph_scene._edge_items:
                    edge_item = self._canvas.graph_scene._edge_items[issue.element_id]
                    edge_item.set_error(issue.message)
                # ノードのエラー
                elif issue.element_id in self._canvas.graph_scene._node_items:
                    node_item = self._canvas.graph_scene._node_items[issue.element_id]
                    node_item.set_error(issue.message)
    
    def _compare_hashes(self):
        """ハッシュ比較ダイアログ"""
        hash1, ok1 = QInputDialog.getText(
            self, "Semantic Hash 比較", 
            "Hash 1 (または現在のグラフハッシュを使用):",
            text=self._graph.semantic_hash
        )
        if not ok1:
            return
        
        hash2, ok2 = QInputDialog.getText(self, "Semantic Hash 比較", "Hash 2:")
        if not ok2:
            return
        
        if hash1 == hash2:
            QMessageBox.information(
                self, "同型性判定結果", 
                "✓ 構造的に同一です（Graph Isomorphism）\n\n"
                "Semantic Hashが一致 → O(1)判定"
            )
        else:
            QMessageBox.information(
                self, "同型性判定結果", 
                "✗ 構造が異なります\n\n"
                f"Hash 1: {hash1[:24]}...\n"
                f"Hash 2: {hash2[:24]}..."
            )
    
    def _show_structural_diff(self):
        """構造差分を表示"""
        QMessageBox.information(
            self, "構造差分検出",
            "Semantic Hash比較により変更有無を即座に判定し、\n"
            "論理的な変更箇所のみを抽出・可視化します。\n\n"
            f"現在のグラフ Hash:\n{self._graph.semantic_hash}"
        )
    
    def _show_about(self):
        QMessageBox.about(
            self, 
            "H-Graph Editor",
            "<h2>H-Graph: 階層型グラフ編集エンジン</h2>"
            "<p>Version 0.1.0</p>"
            "<p>構成管理（Configuration Management）と<br>"
            "数学的追跡可能性（Traceability）を両立した<br>"
            "グラフ編集フレームワーク</p>"
            "<hr>"
            "<p><b>コアバリュー:</b></p>"
            "<p>直感的なGUI操作と厳密な数学的追跡可能性の両立</p>"
        )


def main():
    """エントリーポイント"""
    import sys
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QPalette, QColor
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # ダークテーマ
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Base, QColor(25, 25, 25))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ToolTipBase, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.ToolTipText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
    palette.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.black)
    app.setPalette(palette)
    
    window = MainWindow()
    window.show()
    
    window._create_sample_graph()
    
    sys.exit(app.exec())


def _create_sample_graph(self):
    """サンプルグラフを作成"""
    input_node = Node(
        name="Input",
        role=NodeRole.PRIMITIVE,
        position=Point(100, 200)
    )
    input_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    process_node = Node(
        name="Processor",
        role=NodeRole.COMPOSITE,
        position=Point(350, 200)
    )
    process_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    process_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    inner_graph = Graph(name="Processor内部")
    inner_node1 = Node(name="Step1", role=NodeRole.PRIMITIVE, position=Point(100, 100))
    inner_node1.add_port(Port(name="in", direction=PortDirection.INPUT))
    inner_node1.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    inner_node2 = Node(name="Step2", role=NodeRole.PRIMITIVE, position=Point(300, 100))
    inner_node2.add_port(Port(name="in", direction=PortDirection.INPUT))
    inner_node2.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    inner_graph.add_node(inner_node1)
    inner_graph.add_node(inner_node2)
    inner_edge = Edge(
        source_port=inner_node1.get_port("out"),
        target_port=inner_node2.get_port("in")
    )
    inner_graph.add_edge(inner_edge)
    process_node.inner_graph = inner_graph
    
    output_node = Node(
        name="Output",
        role=NodeRole.PRIMITIVE,
        position=Point(600, 200)
    )
    output_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    
    self._canvas.graph_scene.add_node(input_node)
    self._canvas.graph_scene.add_node(process_node)
    self._canvas.graph_scene.add_node(output_node)
    
    edge1 = Edge(
        source_port=input_node.get_port("out"),
        target_port=process_node.get_port("in")
    )
    self._current_graph.add_edge(edge1)
    
    edge2 = Edge(
        source_port=process_node.get_port("out"),
        target_port=output_node.get_port("in")
    )
    self._current_graph.add_edge(edge2)
    
    self._canvas.set_graph(self._current_graph)
    self._update_all()
    self._canvas.fit_in_view()
    self._log("サンプルグラフを作成しました")
    self._log("📦 Processorは複合ノード - ダブルクリックで内部へ移動")
    self._log("ノードを選択すると右側に3層ID体系が表示されます")

MainWindow._create_sample_graph = _create_sample_graph


if __name__ == "__main__":
    main()
