"""
Main Window: 設計書準拠のメインウィンドウ

階層型グラフ編集エンジン (H-Graph GUI) 基本設計書 Rev.2 に基づく実装
"""

from __future__ import annotations
from typing import Optional, List
from pathlib import Path
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QLabel, QListWidgetItem,
    QStatusBar, QMessageBox, QTabWidget, QSplitter
)
from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtGui import QAction, QKeySequence

from h_graph.gui.canvas import GraphCanvas
from h_graph.gui.main_window.panels import (
    PropertyPanel, ValidationPanel, HistoryPanel, TemplatePanel, ProjectPanel
)
from h_graph.gui.main_window.snapshot import SnapshotManager
from h_graph import (
    Graph, Node, Port, NodeRole, PortDirection,
    JsonSerializer, UndoStack, ValidationService, 
    MerkleHashService, TemplateRegistry, StructuralDiff
)

from .constants import (
    WindowConfig, PanelConfig, ValidationConfig,
    ROOT_PATH_ID, DEFAULT_TEMPLATES
)
from .ui_builder import UIBuilder, MenuBuilder, ToolbarBuilder
from .mixins import (
    NavigationMixin, FileOperationsMixin, NodeOperationsMixin,
    TemplateOperationsMixin, ValidationOperationsMixin, UndoRedoMixin
)
# コマンドをインポート
from .mixins.undo_redo import GenericSnapshotCommand


class MainWindow(
    QMainWindow,
    NavigationMixin,
    FileOperationsMixin,
    NodeOperationsMixin,
    TemplateOperationsMixin,
    ValidationOperationsMixin,
    UndoRedoMixin
):
    """H-Graph Editor メインウィンドウ"""
    
    def __init__(self):
        super().__init__()
        
        self._init_window()
        self._init_services()
        self._init_state()
        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()
        self._setup_dock_widgets()
        self._init_canvas()
        self._init_validation_timer()
        self._save_default_layout()
    
    def _init_window(self) -> None:
        """ウィンドウの初期化"""
        self.setWindowTitle(WindowConfig.TITLE)
        self.setMinimumSize(WindowConfig.MIN_WIDTH, WindowConfig.MIN_HEIGHT)
    
    def _init_services(self) -> None:
        """コアサービスの初期化"""
        self._graph = Graph(name="New Graph")
        self._serializer = JsonSerializer()
        self._undo_stack = UndoStack()
        self._template_registry = TemplateRegistry()
        self._validation_service = ValidationService()
        self._merkle_service = MerkleHashService()
        self._diff_service = StructuralDiff()
        self._current_file: Optional[Path] = None
        
        self._snapshot_manager = SnapshotManager(self._serializer)
        self._snapshot_manager.set_on_changed(self._update_history_panel)
        
        # Undo/Redo用の初期状態保持
        self._last_snapshot_data = ""
    
    def _init_state(self) -> None:
        """状態の初期化"""
        self._hierarchy_path: List[Graph] = [self._graph]
        self._current_graph = self._graph
        self._history: List[List[str]] = [[ROOT_PATH_ID]]
        self._history_index = 0
        
        self._last_left_width = PanelConfig.DEFAULT_LEFT_WIDTH
        self._last_right_width = PanelConfig.DEFAULT_RIGHT_WIDTH
        self._last_bottom_height = PanelConfig.DEFAULT_BOTTOM_HEIGHT
    
    def _init_canvas(self) -> None:
        """キャンバスの初期化"""
        self._canvas.set_graph(self._current_graph)
        self._update_all()
        # 初期状態を保存
        self._last_snapshot_data = self._serializer.serialize(self._graph)
        # SnapshotManagerも一応使っておく（ログ用など）
        self._snapshot_manager.save(self._graph, "初期状態")
    
    def _init_validation_timer(self) -> None:
        """検証タイマーの初期化"""
        self._validation_timer = QTimer(self)
        self._validation_timer.timeout.connect(self._run_validation)
        self._validation_timer.start(ValidationConfig.TIMER_INTERVAL_MS)
    
    def _save_default_layout(self) -> None:
        """デフォルトレイアウトを保存"""
        self._default_h_state = self._main_h_splitter.saveState()
        self._default_v_state = self._center_v_splitter.saveState()
    
    def _setup_ui(self) -> None:
        """UIを構築（3ペイン・ネスティングスプリッター構成）"""
        builder = UIBuilder(self)
        
        central = builder.build_central_widget()
        self.setCentralWidget(central)
        layout = central.layout()
        
        self._breadcrumb_widget = builder.build_breadcrumb()
        self._breadcrumb_layout = self._breadcrumb_widget.layout()
        layout.addWidget(self._breadcrumb_widget)
        
        self._main_h_splitter = builder.build_main_splitter()
        
        self._left_panel_widget = builder.build_left_panel()
        self._setup_left_panel_content(builder)
        self._main_h_splitter.addWidget(self._left_panel_widget)
        
        self._center_v_splitter = builder.build_center_splitter()
        self._canvas = builder.build_canvas()
        self._center_v_splitter.addWidget(self._canvas)
        
        self._bottom_panel_widget = builder.build_bottom_panel()
        self._setup_bottom_panel_content(builder)
        self._center_v_splitter.addWidget(self._bottom_panel_widget)
        
        self._configure_splitters()
        
        self._main_h_splitter.addWidget(self._center_v_splitter)
        
        self._right_panel_widget, self._property_panel = builder.build_right_panel()
        self._main_h_splitter.addWidget(self._right_panel_widget)
        
        self._finalize_splitter_settings()
        
        layout.addWidget(self._main_h_splitter)
        
        self._connect_signals()
    
    def _setup_left_panel_content(self, builder: UIBuilder) -> None:
        """左パネルの中身を構築（上下分割）"""
        
        # 1. 上部: ノード・テンプレート用タブ
        self._left_top_tabs = QTabWidget()
        
        # ノードリスト構築
        self._node_list = builder.build_node_list()
        self._node_list.itemClicked.connect(self._on_node_list_clicked)
        self._node_list.itemDoubleClicked.connect(self._on_node_list_double_clicked)
        self._left_top_tabs.addTab(self._node_list, "ノード")
        
        # テンプレートパネル構築
        self._template_panel = TemplatePanel()
        self._template_panel.template_double_clicked.connect(self._instantiate_template)
        self._template_panel.register_clicked.connect(self._register_as_template)
        self._template_panel.remove_clicked.connect(self._remove_template_by_id)
        self._template_panel.rename_clicked.connect(self._rename_template)
        self._template_panel.preview_clicked.connect(self._preview_template)
        self._left_top_tabs.addTab(self._template_panel, "テンプレート")

        # 2. 下部: プロジェクト（ファイル）パネル
        # ProjectPanelはNoneを渡すと自動的に絶対パスを取得
        self._project_panel = ProjectPanel(root_path=None)
        
        # --- 接続の更新 ---
        # ファイルを開く
        self._project_panel.file_double_clicked.connect(self._load_graph_from_path)
        # 新規作成
        self._project_panel.new_project_clicked.connect(self._create_new_project)
        # 削除
        self._project_panel.delete_project_clicked.connect(self._delete_project)
        # 名前変更
        self._project_panel.rename_project_clicked.connect(self._rename_project)

        # 3. スプリッター（self._left_panel_widget）に追加
        # self._left_panel_widget は UIBuilder で QSplitter として生成されている
        self._left_panel_widget.addWidget(self._left_top_tabs)
        self._left_panel_widget.addWidget(self._project_panel)
        
        # 初期サイズ比率の設定 (上部 2 : 下部 1 くらい)
        self._left_panel_widget.setStretchFactor(0, 2)
        self._left_panel_widget.setStretchFactor(1, 1)
    
    def _open_project_file(self, path: Path):
        """プロジェクトパネルからのファイル読み込み"""
        # FileOperationsMixin の _open_graph ロジックを再利用するか、
        # 直接 load を呼ぶヘルパーを使用する
        if hasattr(self, '_load_graph_from_path'):
            self._load_graph_from_path(path)
        else:
            # 簡易実装（FileOperationsMixinのリファクタリングがまだの場合）
            try:
                self._graph = self._serializer.load(path)
                self._hierarchy_path = [self._graph]
                self._current_graph = self._graph
                self._current_file = path
                if hasattr(self, '_undo_stack'):
                    self._undo_stack.clear()
                self._canvas.set_graph(self._current_graph)
                self._update_all()
                self._canvas.fit_in_view()
                self._log(f"プロジェクトを開きました: {path.name}")
            except Exception as e:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.critical(self, "エラー", f"開けませんでした: {e}")
    
    def _setup_bottom_panel_content(self, builder: UIBuilder) -> None:
        """下部パネルの中身を構築"""
        self._validation_panel = ValidationPanel()
        self._bottom_panel_widget.addTab(self._validation_panel, "検証")
        
        self._history_panel = HistoryPanel()
        self._bottom_panel_widget.addTab(self._history_panel, "履歴")
        
        self._log_text = builder.build_log_text()
        self._bottom_panel_widget.addTab(self._log_text, "ログ")
    
    def _configure_splitters(self) -> None:
        """スプリッターの基本設定"""
        self._center_v_splitter.setStretchFactor(0, 1)
        self._center_v_splitter.setStretchFactor(1, 0)
        self._center_v_splitter.setCollapsible(0, False)
        self._center_v_splitter.setCollapsible(1, True)
    
    def _finalize_splitter_settings(self) -> None:
        """スプリッターの最終設定"""
        self._main_h_splitter.setStretchFactor(0, 0)
        self._main_h_splitter.setStretchFactor(1, 1)
        self._main_h_splitter.setStretchFactor(2, 0)
        
        self._main_h_splitter.setCollapsible(0, True)
        self._main_h_splitter.setCollapsible(1, False)
        self._main_h_splitter.setCollapsible(2, True)
        
        self._main_h_splitter.setSizes([
            PanelConfig.DEFAULT_LEFT_WIDTH,
            PanelConfig.DEFAULT_CENTER_WIDTH,
            PanelConfig.DEFAULT_RIGHT_WIDTH
        ])
        self._center_v_splitter.setSizes([
            PanelConfig.DEFAULT_CANVAS_HEIGHT,
            PanelConfig.DEFAULT_BOTTOM_HEIGHT
        ])
        
        self._main_h_splitter.splitterMoved.connect(self._on_h_splitter_moved)
        self._center_v_splitter.splitterMoved.connect(self._on_v_splitter_moved)
    
    def _connect_signals(self) -> None:
        """シグナル接続"""
        self._canvas.graph_scene.node_added.connect(self._on_node_added)
        self._canvas.graph_scene.node_removed.connect(self._on_node_removed)
        self._canvas.graph_scene.edge_added.connect(self._on_edge_added)
        self._canvas.graph_scene.edge_removed.connect(self._on_edge_removed)
        self._canvas.graph_scene.graph_modified.connect(self._on_graph_modified)
        self._canvas.graph_scene.selection_changed.connect(self._on_selection_changed)
        self._canvas.enter_node_requested.connect(self._enter_node)
        
        # コンテキストメニューからのリクエスト接続
        self._canvas.register_template_requested.connect(self._register_as_template)
        self._canvas.group_nodes_requested.connect(self._group_selected)
        self._canvas.expand_node_requested.connect(self._expand_node)
        
        self._property_panel.port_order_changed.connect(self._on_port_order_changed)

        # 移動・再接続等のインタラクション完了イベントを接続
        if hasattr(self._canvas.graph_scene, "node_moved"):
            self._canvas.graph_scene.node_moved.connect(self._on_node_moved)
        if hasattr(self._canvas.graph_scene, "edge_reconnected"):
            self._canvas.graph_scene.edge_reconnected.connect(self._on_edge_reconnected)
    
    def _setup_dock_widgets(self) -> None:
        """Dock設定（パネルトグルアクション登録）"""
        if hasattr(self, '_panel_menu'):
            self._left_toggle_action = QAction("左サイドバー(&L)", self)
            self._left_toggle_action.setCheckable(True)
            self._left_toggle_action.setChecked(True)
            self._left_toggle_action.triggered.connect(self._toggle_left_panel)
            self._panel_menu.addAction(self._left_toggle_action)

            self._right_toggle_action = QAction("右サイドバー(&R)", self)
            self._right_toggle_action.setCheckable(True)
            self._right_toggle_action.setChecked(True)
            self._right_toggle_action.triggered.connect(self._toggle_right_panel)
            self._panel_menu.addAction(self._right_toggle_action)
        
        toggle_action = QAction("パネルの切替", self)
        toggle_action.setShortcut(QKeySequence("Ctrl+J"))
        toggle_action.triggered.connect(self._panel_toggle_btn.click)
        self.addAction(toggle_action)
        
        self._add_default_templates()
    
    def _setup_menu(self) -> None:
        """メニューを構築"""
        menu_builder = MenuBuilder(self)
        menubar = self.menuBar()
        
        menu_builder.build_file_menu(menubar)
        menu_builder.build_edit_menu(menubar)
        menu_builder.build_node_menu(menubar)
        menu_builder.build_validate_menu(menubar)
        self._view_menu, self._panel_menu = menu_builder.build_view_menu(menubar)
        menu_builder.build_help_menu(menubar)
    
    def _setup_toolbar(self) -> None:
        """ツールバーを構築"""
        toolbar_builder = ToolbarBuilder(self)
        toolbar, self._back_action, self._forward_action = toolbar_builder.build_main_toolbar()
        self.addToolBar(toolbar)
    
    def _add_default_templates(self) -> None:
        """デフォルトテンプレートを追加"""
        for name, role, ports in DEFAULT_TEMPLATES:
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
    
    def _setup_statusbar(self) -> None:
        """ステータスバーを構築"""
        builder = UIBuilder(self)
        
        self._statusbar = QStatusBar()
        self.setStatusBar(self._statusbar)
        
        self._panel_toggle_btn = builder.build_panel_toggle_button(self._toggle_bottom_panel)
        self._statusbar.addWidget(self._panel_toggle_btn)
        
        labels = builder.build_status_labels()
        self._status_label = labels["status"]
        self._level_label = labels["level"]
        self._graph_hash_label = labels["graph_hash"]
        self._node_count_label = labels["node_count"]
        self._edge_count_label = labels["edge_count"]
        
        self._statusbar.addWidget(self._status_label, 1)
        self._statusbar.addPermanentWidget(self._level_label)
        self._statusbar.addPermanentWidget(self._graph_hash_label)
        self._statusbar.addPermanentWidget(self._node_count_label)
        self._statusbar.addPermanentWidget(self._edge_count_label)
    
    def _toggle_left_panel(self) -> None:
        """左パネルの表示切替"""
        sizes = self._main_h_splitter.sizes()
        current_width = sizes[0]
        
        if current_width > 0:
            self._last_left_width = current_width
            sizes[0] = 0
        else:
            sizes[0] = max(self._last_left_width, PanelConfig.MIN_RESTORE_WIDTH)
            
        self._main_h_splitter.setSizes(sizes)
        self._update_panel_actions_state()

    def _toggle_right_panel(self) -> None:
        """右パネルの表示切替"""
        sizes = self._main_h_splitter.sizes()
        current_width = sizes[2]
        
        if current_width > 0:
            self._last_right_width = current_width
            sizes[2] = 0
        else:
            sizes[2] = max(self._last_right_width, PanelConfig.MIN_RESTORE_WIDTH)
            
        self._main_h_splitter.setSizes(sizes)
        self._update_panel_actions_state()

    def _toggle_bottom_panel(self) -> None:
        """下部パネルの表示切替"""
        sizes = self._center_v_splitter.sizes()
        current_height = sizes[1]
        
        if current_height > 0:
            self._last_bottom_height = current_height
            sizes[1] = 0
        else:
            sizes[1] = max(self._last_bottom_height, PanelConfig.MIN_RESTORE_HEIGHT)
            
        self._center_v_splitter.setSizes(sizes)
        self._update_panel_actions_state()
    
    def _on_h_splitter_moved(self, pos: int, index: int) -> None:
        """水平スプリッターが動かされたとき"""
        sizes = self._main_h_splitter.sizes()
        if sizes[0] > 0:
            self._last_left_width = sizes[0]
        if sizes[2] > 0:
            self._last_right_width = sizes[2]
        self._update_panel_actions_state()

    def _on_v_splitter_moved(self, pos: int, index: int) -> None:
        """垂直スプリッターが動かされたとき"""
        sizes = self._center_v_splitter.sizes()
        if sizes[1] > 0:
            self._last_bottom_height = sizes[1]
        self._update_panel_actions_state()

    def _update_panel_actions_state(self) -> None:
        """パネルのサイズに基づいてボタン状態を同期"""
        h_sizes = self._main_h_splitter.sizes()
        v_sizes = self._center_v_splitter.sizes()
        
        is_left_visible = h_sizes[0] > 0
        is_right_visible = h_sizes[2] > 0
        is_bottom_visible = v_sizes[1] > 0
        
        if hasattr(self, '_left_toggle_action'):
            with QSignalBlocker(self._left_toggle_action): 
                self._left_toggle_action.setChecked(is_left_visible)
                
        if hasattr(self, '_right_toggle_action'):
            with QSignalBlocker(self._right_toggle_action):
                self._right_toggle_action.setChecked(is_right_visible)
                
        if hasattr(self, '_panel_toggle_btn'):
            with QSignalBlocker(self._panel_toggle_btn):
                self._panel_toggle_btn.setChecked(is_bottom_visible)
    
    def _reset_layout(self) -> None:
        """レイアウトのリセット"""
        if hasattr(self, '_default_h_state') and hasattr(self, '_default_v_state'):
            self._main_h_splitter.restoreState(self._default_h_state)
            self._center_v_splitter.restoreState(self._default_v_state)
            
            self._panel_toggle_btn.setChecked(True)
            if hasattr(self, '_left_toggle_action'):
                self._left_toggle_action.setChecked(True)
            if hasattr(self, '_right_toggle_action'):
                self._right_toggle_action.setChecked(True)
            
            self._log("レイアウトをリセットしました")
    
    # ==================== 更新 ====================
    
    def _update_all(self) -> None:
        """全体を更新"""
        self._update_title()
        self._update_breadcrumb()
        self._update_node_list()
        self._update_graph_hash()
        self._update_history_panel()
        self._level_label.setText(f"階層: {len(self._hierarchy_path) - 1}")
    
    def _update_title(self) -> None:
        """タイトルを更新"""
        title = "H-Graph Editor"
        if self._graph:
            title += f" - {self._graph.name}"
        if self._current_file:
            title += f" ({self._current_file.name})"
        
        # ★追加: 変更がある場合は [*] を付与（Qtが自動で置換・処理します）
        title += "[*]"
        
        self.setWindowTitle(title)
    
    def _update_breadcrumb(self) -> None:
        """パンくずリストを更新"""
        from PySide6.QtWidgets import QPushButton
        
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
    
    def _update_node_list(self) -> None:
        """ノードリストを更新（Interface Nodeは除外）"""
        self._node_list.clear()
        for node in self._current_graph.nodes:
            if node.role == NodeRole.INTERFACE:
                continue
            
            has_content = self._has_inner_content(node)
            prefix = "[+] " if has_content else ""
            
            item = QListWidgetItem(f"{prefix}{node.name}")
            item.setData(Qt.ItemDataRole.UserRole, node.instance_id)
            item.setToolTip(
                f"Instance ID: {node.instance_id[:16]}...\n"
                f"Semantic Hash: {node.semantic_hash[:16]}..."
            )
            self._node_list.addItem(item)
        
        non_interface_nodes = [
            n for n in self._current_graph.nodes
            if n.role != NodeRole.INTERFACE
        ]
        
        self._node_count_label.setText(f"ノード: {len(non_interface_nodes)}")
        self._edge_count_label.setText(f"エッジ: {len(self._current_graph.edges)}")
    
    def _has_inner_content(self, node: Node) -> bool:
        """内部グラフに実際のコンテンツがあるか判定"""
        if node.inner_graph is None:
            return False
        non_interface = [
            n for n in node.inner_graph.nodes
            if n.role != NodeRole.INTERFACE
        ]
        return len(non_interface) > 0 or len(node.inner_graph.edges) > 0
    
    def _update_graph_hash(self) -> None:
        """グラフハッシュを更新"""
        hash_val = self._graph.semantic_hash
        self._graph_hash_label.setText(f"Hash: {hash_val[:12]}...")
        self._graph_hash_label.setToolTip(f"Semantic Hash: {hash_val}")
    
    def _update_history_panel(self) -> None:
        """履歴パネルを更新"""
        self._history_panel.update_history(self._undo_stack)
    
    def _log(self, message: str) -> None:
        """ログを追加"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
        self._status_label.setText(message)

    def _record_snapshot_command(self, description: str) -> None:
        """
        現在のグラフ状態をスナップショットとして記録し、
        UndoStackにコマンドを積む。
        """
        current_data = self._serializer.serialize(self._graph)
        
        cmd = GenericSnapshotCommand(
            self,
            self._last_snapshot_data, # Pre
            current_data,             # Post
            description
        )
        self._undo_stack.execute(cmd)
        
        # 次回のために状態を更新
        self._last_snapshot_data = current_data
        
        # 従来のSnapshotManagerにも一応記録しておく（ログ用途など）
        # ただし、UndoStackと二重管理にならないように注意が必要だが、
        # SnapshotManagerはリスト管理、UndoStackはコマンド管理なので共存自体は可能。
        # _snapshot_manager.undo() は呼ばない前提。
        self._snapshot_manager.save(self._graph, description)
    
    # ==================== イベントハンドラ ====================
    
    def _on_node_added(self, node: Node) -> None:
        """ノード追加時"""
        self._update_node_list()
        self._update_graph_hash()
        self._record_snapshot_command(f"ノード追加: {node.name}")
        self._log(f"ノード追加: {node.name} (Hash: {node.semantic_hash[:8]}...)")
    
    def _on_node_removed(self, node: Node) -> None:
        """ノード削除時"""
        self._update_node_list()
        self._update_graph_hash()
        self._record_snapshot_command(f"ノード削除: {node.name}")
        self._log(f"ノード削除: {node.name}")
    
    def _on_edge_added(self, edge) -> None:
        """エッジ追加時"""
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._record_snapshot_command(f"エッジ追加: {src_name} → {tgt_name}")
        self._log(f"エッジ追加: {src_name} → {tgt_name}")
    
    def _on_edge_removed(self, edge) -> None:
        """エッジ削除時"""
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._record_snapshot_command(f"エッジ削除: {src_name} → {tgt_name}")
        self._log(f"エッジ削除: {src_name} → {tgt_name}")
    
    def _on_graph_modified(self, description: str) -> None:
        """グラフ変更時"""
        self._update_graph_hash()
        self._record_snapshot_command(description)
        self._log(description)
        
        # ★追加: ウィンドウを変更あり状態にする
        if not self.isWindowModified():
            self.setWindowModified(True)
            self._update_title()

    def _on_node_moved(self, node_id: str) -> None:
        """ノード移動時"""
        node = next((n for n in self._current_graph.nodes if n.instance_id == node_id), None)
        name = node.name if node else node_id
        self._record_snapshot_command(f"ノード移動: {name}")
        self._log(f"ノード移動: {name}")

    def _on_edge_reconnected(self, edge_id: str) -> None:
        """エッジ付け替え時"""
        self._record_snapshot_command("エッジ付け替え")
        self._log("エッジ付け替え")
    
    def _on_selection_changed(self) -> None:
        """選択変更時"""
        from h_graph.gui.items import NodeItem
        
        selected = self._canvas.graph_scene.selectedItems()
        for item in selected:
            if isinstance(item, NodeItem):
                self._property_panel.update_properties(item.node)
                return
        
        self._property_panel.update_properties(None)
    
    def _on_node_list_clicked(self, item: QListWidgetItem) -> None:
        """ノードリストクリック時"""
        node_id = item.data(Qt.ItemDataRole.UserRole)
        node_item = self._canvas.graph_scene.get_node_item(node_id)
        if node_item:
            self._canvas.graph_scene.clearSelection()
            node_item.setSelected(True)
            self._canvas.centerOn(node_item)
            self._property_panel.update_properties(node_item.node)
    
    def _on_node_list_double_clicked(self, item: QListWidgetItem) -> None:
        """ノードリストダブルクリック時"""
        node_id = item.data(Qt.ItemDataRole.UserRole)
        for node in self._current_graph.nodes:
            if node.instance_id == node_id and node.is_composite:
                self._enter_node(node)
                break
    
    def _on_port_order_changed(self, node_id: str, port_name: str, direction: str) -> None:
        """ポート順序変更時"""
        node = None
        for n in self._current_graph.nodes:
            if n.instance_id == node_id:
                node = n
                break
        
        if node is None:
            return
        
        if node.move_port(port_name, direction):
            node_item = self._canvas.graph_scene.get_node_item(node_id)
            if node_item:
                self._canvas.graph_scene._rebuild_node_item(node_item)
                self._property_panel.update_properties(node)
                self._record_snapshot_command(f"ポート順序変更: {node.name}")
                self._log(f"ポート '{port_name}' を{direction}へ移動")
    
    # ==================== ダイアログ ====================
    
    def _show_about(self) -> None:
        """Aboutダイアログを表示"""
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
    
    # ==================== サンプルグラフ ====================
    
    def _create_sample_graph(self) -> None:
        """サンプルグラフを作成"""
        from .sample_graph import create_sample_graph
        create_sample_graph(self)


    def closeEvent(self, event) -> None:
        """アプリ終了時のイベント"""
        if self._check_unsaved_changes():
            # プロジェクトのログを保存
            self._save_project_log()
            event.accept()
        else:
            event.ignore()