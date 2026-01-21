"""
Main Window: 設計書準拠のメインウィンドウ

階層型グラフ編集エンジン (H-Graph GUI) 基本設計書 Rev.2 に基づく実装:
- 3層ID体系の可視化（Instance ID, Source ID, Semantic Hash）
- テンプレート管理
- 階層ナビゲーション（パンくずリスト）
- 検証・制約チェック
- 履歴・系譜追跡
"""

from __future__ import annotations
from typing import Optional, List
from pathlib import Path
from datetime import datetime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QToolBar,
    QDockWidget, QListWidget, QListWidgetItem, QLabel, QSplitter,
    QMenuBar, QMenu, QStatusBar, QFileDialog, QMessageBox,
    QInputDialog, QTreeWidget, QTreeWidgetItem, QTextEdit,
    QTabWidget, QGroupBox, QFormLayout, QLineEdit, QPushButton,
    QComboBox, QFrame, QScrollArea, QGridLayout, QToolButton,
    QSizePolicy, QProgressBar, QApplication
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QAction, QIcon, QKeySequence, QFont, QColor, QPalette

from h_graph.gui.canvas import GraphCanvas
from h_graph import (
    Graph, Node, Port, Edge,
    PortDirection, PortType, NodeRole, Point, Size,
    JsonSerializer, UndoStack, AddNodeCommand, RemoveNodeCommand,
    GroupNodesCommand, UngroupNodeCommand, ConnectCommand,
    ValidationService, ValidationResult, MerkleHashService,
    TemplateRegistry, TemplateEntry, StructuralDiff
)


class MainWindow(QMainWindow):
    """
    H-Graph Editor メインウィンドウ
    
    設計書の要件:
    - 3層ID体系の可視化（Section 3.1）
    - テンプレート管理（Section 6, 9）
    - 階層ナビゲーション（Section 2.1, 5）
    - 検証・制約チェック（Section 7）
    - 履歴・系譜追跡（Section 9）
    """
    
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
        
        # スナップショットベースのUndo/Redo
        self._snapshot_stack: List[dict] = []  # Undoスタック（グラフのスナップショット）
        self._redo_stack: List[dict] = []  # Redoスタック
        self._max_snapshots = 50  # 最大スナップショット数
        self._last_snapshot_time = 0  # 最後のスナップショット時刻
        
        # 階層ナビゲーション用
        self._hierarchy_path: List[Graph] = [self._graph]
        self._current_graph = self._graph
        
        # 履歴ナビゲーション用（ブラウザのような戻る/進む）
        self._history: List[Graph] = [self._graph]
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
        
        # 初期スナップショットを保存
        self._save_snapshot("初期状態")
        
        # 定期的な検証（Section 7: 常時監視デーモン）
        self._validation_timer = QTimer(self)
        self._validation_timer.timeout.connect(self._run_validation)
        self._validation_timer.start(2000)  # 2秒ごと
    
    def _setup_ui(self):
        """UIを構築"""
        central = QWidget()
        self.setCentralWidget(central)
        
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 階層ナビゲーション（パンくずリスト）
        self._breadcrumb_widget = self._create_breadcrumb()
        layout.addWidget(self._breadcrumb_widget)
        
        # キャンバス
        self._canvas = GraphCanvas()
        layout.addWidget(self._canvas)
        
        # シグナル接続
        self._canvas.graph_scene.node_added.connect(self._on_node_added)
        self._canvas.graph_scene.node_removed.connect(self._on_node_removed)
        self._canvas.graph_scene.edge_added.connect(self._on_edge_added)
        self._canvas.graph_scene.edge_removed.connect(self._on_edge_removed)
        self._canvas.graph_scene.graph_modified.connect(self._on_graph_modified)
        self._canvas.graph_scene.selection_changed.connect(self._on_selection_changed)
        self._canvas.enter_node_requested.connect(self._enter_node)  # ダブルクリックで内部表示
    
    def _create_breadcrumb(self) -> QWidget:
        """階層ナビゲーション（パンくずリスト）を作成 - Section 2.1"""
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
        # 既存のウィジェットをクリア（stretchを残す）
        while self._breadcrumb_layout.count() > 1:
            item = self._breadcrumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # パンくずを追加
        for i, graph in enumerate(self._hierarchy_path):
            if i > 0:
                sep = QLabel("›")
                self._breadcrumb_layout.insertWidget(i * 2 - 1, sep)
            
            btn = QPushButton(graph.name or f"Graph_{i}")
            btn.clicked.connect(lambda checked, idx=i: self._navigate_to_level(idx))
            
            if i == len(self._hierarchy_path) - 1:
                btn.setStyleSheet("color: #FFFFFF; font-weight: bold;")
            
            self._breadcrumb_layout.insertWidget(i * 2, btn)
    
    def _navigate_to_level(self, level: int):
        """指定レベルに移動 - Section 5.2"""
        if level < len(self._hierarchy_path):
            # 現在より上の階層に戻る場合、空の内部グラフを削除
            self._cleanup_empty_inner_graphs()
            
            self._hierarchy_path = self._hierarchy_path[:level + 1]
            self._current_graph = self._hierarchy_path[-1]
            self._canvas.set_graph(self._current_graph)
            # 親グラフのノードスタイルをリフレッシュ（内部グラフ削除を反映）
            self._canvas.graph_scene.refresh_all_node_styles()
            self._update_breadcrumb()
            self._update_node_list()
            self._add_to_history(self._current_graph)
    
    def _cleanup_empty_inner_graphs(self):
        """空の内部グラフを削除する"""
        # 現在のグラフの親ノードを探す
        for i in range(len(self._hierarchy_path) - 1, 0, -1):
            current = self._hierarchy_path[i]
            parent = self._hierarchy_path[i - 1]
            
            # 親グラフから現在のグラフを持つノードを探す
            for node in parent.nodes:
                if node.inner_graph is current:
                    # 空なら削除
                    if len(current.nodes) == 0 and len(current.edges) == 0:
                        node.inner_graph = None
                        self._log(f"空の内部グラフを削除: {node.name}")
                    break
    
    def _add_to_history(self, graph: Graph):
        """履歴に追加（ブラウザの履歴のように）"""
        # 現在位置より先の履歴を削除
        if self._history_index < len(self._history) - 1:
            self._history = self._history[:self._history_index + 1]
        # 同じグラフでなければ追加
        if not self._history or self._history[-1] is not graph:
            self._history.append(graph)
            self._history_index = len(self._history) - 1
    
    def _go_back(self):
        """履歴を戻る"""
        if self._history_index > 0:
            self._history_index -= 1
            target = self._history[self._history_index]
            self._navigate_to_graph(target)
    
    def _go_forward(self):
        """履歴を進む"""
        if self._history_index < len(self._history) - 1:
            self._history_index += 1
            target = self._history[self._history_index]
            self._navigate_to_graph(target)
    
    def _navigate_to_graph(self, target: Graph):
        """グラフに直接移動（履歴は更新しない）"""
        # hierarchy_pathを再構築
        self._rebuild_hierarchy_path(target)
        self._current_graph = target
        self._canvas.set_graph(self._current_graph)
        self._update_breadcrumb()
        self._update_node_list()
    
    def _rebuild_hierarchy_path(self, target: Graph):
        """ターゲットグラフへのパスを再構築"""
        # ルートから探索してパスを見つける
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
            # 見つからなければルートに戻る
            self._hierarchy_path = [self._graph]
    
    def _enter_node(self, node: Node):
        """ノード内部に入る - Section 2.1: 階層的カプセル化
        
        全てのノードは内部グラフを持つことができる。
        内部グラフがまだない場合は新規作成する。
        """
        # 内部グラフがない場合は新規作成
        if node.inner_graph is None:
            inner = Graph(name=f"{node.name}_内部")
            node.inner_graph = inner
            self._log(f"ノード '{node.name}' に内部グラフを作成")
        
        # 内部グラフに移動（親ノードを渡して境界ポートを表示）
        self._hierarchy_path.append(node.inner_graph)
        self._current_graph = node.inner_graph
        self._canvas.graph_scene.set_graph(self._current_graph, parent_node=node)
        self._update_breadcrumb()
        self._update_node_list()
        self._add_to_history(self._current_graph)
        self._log(f"ノード '{node.name}' の内部に移動")
    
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
        
        # 内部化（グループ化） - Section 5.1
        group_action = QAction("ノードを内部化(&G)", self)
        group_action.setShortcut(Qt.Modifier.CTRL | Qt.Key.Key_G)
        group_action.triggered.connect(self._group_selected)
        edit_menu.addAction(group_action)
        
        # 展開 - Section 5.2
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
        
        # テンプレート登録 - Section 6
        register_template_action = QAction("テンプレートとして登録(&T)...", self)
        register_template_action.triggered.connect(self._register_as_template)
        node_menu.addAction(register_template_action)
        
        # 検証メニュー - Section 7
        validate_menu = menubar.addMenu("検証(&V)")
        
        validate_now_action = QAction("今すぐ検証(&V)", self)
        validate_now_action.setShortcut(Qt.Modifier.CTRL | Qt.Key.Key_B)
        validate_now_action.triggered.connect(self._run_validation)
        validate_menu.addAction(validate_now_action)
        
        validate_menu.addSeparator()
        
        # 同型性チェック - Section 7
        compare_hash_action = QAction("Semantic Hash 比較(&H)...", self)
        compare_hash_action.triggered.connect(self._compare_hashes)
        validate_menu.addAction(compare_hash_action)
        
        # 差分検出 - Section 9
        diff_action = QAction("構造差分を検出(&D)...", self)
        diff_action.triggered.connect(self._show_structural_diff)
        validate_menu.addAction(diff_action)
        
        # 表示メニュー
        view_menu = menubar.addMenu("表示(&W)")
        
        fit_action = QAction("全体を表示(&F)", self)
        fit_action.setShortcut(Qt.Key.Key_F)
        fit_action.triggered.connect(self._canvas.fit_in_view)
        view_menu.addAction(fit_action)
        
        reset_zoom_action = QAction("ズームをリセット(&R)", self)
        reset_zoom_action.triggered.connect(self._canvas._reset_zoom)
        view_menu.addAction(reset_zoom_action)
        
        # ヘルプメニュー
        help_menu = menubar.addMenu("ヘルプ(&H)")
        
        about_action = QAction("H-Graphについて(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_toolbar(self):
        """ツールバーを構築"""
        # メインツールバー
        main_toolbar = QToolBar("メイン")
        main_toolbar.setIconSize(QSize(20, 20))
        main_toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(main_toolbar)
        
        # ナビゲーション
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
        main_toolbar.addAction("やり直す", self._redo)
        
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
        left_dock = QDockWidget("ブラウザ", self)
        left_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | 
                                  Qt.DockWidgetArea.RightDockWidgetArea)
        
        left_tabs = QTabWidget()
        
        # ノード一覧タブ
        self._node_list = QListWidget()
        self._node_list.itemClicked.connect(self._on_node_list_clicked)
        self._node_list.itemDoubleClicked.connect(self._on_node_list_double_clicked)
        left_tabs.addTab(self._node_list, "ノード")
        
        # テンプレートタブ - Section 6
        template_widget = self._create_template_panel()
        left_tabs.addTab(template_widget, "テンプレート")
        
        left_dock.setWidget(left_tabs)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left_dock)
        
        # 右側: プロパティ（3層ID表示）- Section 3.1
        prop_dock = QDockWidget("プロパティ", self)
        prop_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | 
                                  Qt.DockWidgetArea.RightDockWidgetArea)
        
        self._prop_widget = self._create_property_panel()
        prop_dock.setWidget(self._prop_widget)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, prop_dock)
        
        # 下部: 検証 + 履歴 + ログ
        bottom_dock = QDockWidget("情報", self)
        bottom_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        
        bottom_tabs = QTabWidget()
        
        # 検証タブ - Section 7
        self._validation_widget = self._create_validation_panel()
        bottom_tabs.addTab(self._validation_widget, "検証")
        
        # 履歴タブ - Section 9
        self._history_widget = self._create_history_panel()
        bottom_tabs.addTab(self._history_widget, "履歴")
        
        # ログタブ
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setFont(QFont("Menlo", 10))
        bottom_tabs.addTab(self._log_text, "ログ")
        
        bottom_dock.setWidget(bottom_tabs)
        bottom_dock.setMaximumHeight(200)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, bottom_dock)
    
    def _create_template_panel(self) -> QWidget:
        """テンプレートパネルを作成 - Section 6: テンプレートからの生成"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 説明ラベル
        desc = QLabel("ダブルクリックでインスタンス化")
        desc.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(desc)
        
        # テンプレートリスト
        self._template_list = QListWidget()
        self._template_list.itemDoubleClicked.connect(self._instantiate_template)
        layout.addWidget(self._template_list)
        
        # ボタン
        btn_layout = QHBoxLayout()
        
        add_btn = QPushButton("登録")
        add_btn.setToolTip("選択ノードをテンプレートとして登録")
        add_btn.clicked.connect(self._register_as_template)
        btn_layout.addWidget(add_btn)
        
        remove_btn = QPushButton("削除")
        remove_btn.clicked.connect(self._remove_template)
        btn_layout.addWidget(remove_btn)
        
        layout.addLayout(btn_layout)
        
        # 初期テンプレートを追加
        self._add_default_templates()
        
        return widget
    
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
        
        self._update_template_list()
    
    def _update_template_list(self):
        """テンプレートリストを更新"""
        self._template_list.clear()
        for entry in self._template_registry.list_all():
            item = QListWidgetItem(f"📋 {entry.name} [{entry.category}]")
            item.setData(Qt.ItemDataRole.UserRole, entry.source_id)
            item.setToolTip(
                f"{entry.description}\n"
                f"Source ID: {entry.source_id[:16]}...\n"
                f"Semantic Hash: {entry.semantic_hash[:16]}..."
            )
            self._template_list.addItem(item)
    
    def _create_property_panel(self) -> QWidget:
        """プロパティパネルを作成 - Section 3.1: 3層ID体系"""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 基本情報
        basic_group = QGroupBox("基本情報")
        basic_layout = QFormLayout(basic_group)
        
        self._prop_name = QLineEdit()
        self._prop_name.setReadOnly(True)
        basic_layout.addRow("名前:", self._prop_name)
        
        self._prop_role = QLineEdit()
        self._prop_role.setReadOnly(True)
        basic_layout.addRow("役割:", self._prop_role)
        
        self._prop_position = QLineEdit()
        self._prop_position.setReadOnly(True)
        basic_layout.addRow("位置:", self._prop_position)
        
        layout.addWidget(basic_group)
        
        # 3層ID体系（設計書 Section 3.1）
        id_group = QGroupBox("🔑 3層ID体系 (Section 3.1)")
        id_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        id_layout = QFormLayout(id_group)
        
        # Instance ID
        self._prop_instance_id = QLineEdit()
        self._prop_instance_id.setReadOnly(True)
        self._prop_instance_id.setStyleSheet("color: #64B5F6;")  # 青
        id_layout.addRow("Instance ID:", self._prop_instance_id)
        
        instance_help = QLabel("ランタイム上でユニークな個体識別子 (UUID)")
        instance_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", instance_help)
        
        # Source ID
        self._prop_source_id = QLineEdit()
        self._prop_source_id.setReadOnly(True)
        self._prop_source_id.setStyleSheet("color: #81C784;")  # 緑
        id_layout.addRow("Source ID:", self._prop_source_id)
        
        source_help = QLabel("系譜情報 - テンプレートID / 複製元への参照")
        source_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", source_help)
        
        # Semantic Hash
        self._prop_semantic_hash = QLineEdit()
        self._prop_semantic_hash.setReadOnly(True)
        self._prop_semantic_hash.setStyleSheet("color: #FFB74D;")  # オレンジ
        id_layout.addRow("Semantic Hash:", self._prop_semantic_hash)
        
        hash_help = QLabel("構造ハッシュ (Merkle Hash) - O(1)同型性判定")
        hash_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", hash_help)
        
        layout.addWidget(id_group)
        
        # ポート情報 - Section 2.2
        port_group = QGroupBox("ポート (Section 2.2)")
        port_layout = QVBoxLayout(port_group)
        
        self._prop_port_tree = QTreeWidget()
        self._prop_port_tree.setHeaderLabels(["名前", "方向", "型"])
        self._prop_port_tree.setMaximumHeight(120)
        port_layout.addWidget(self._prop_port_tree)
        
        layout.addWidget(port_group)
        
        # 系譜情報 - Section 9
        lineage_group = QGroupBox("系譜 (Lineage Tracking)")
        lineage_layout = QVBoxLayout(lineage_group)
        
        self._prop_lineage_list = QListWidget()
        self._prop_lineage_list.setMaximumHeight(80)
        lineage_layout.addWidget(self._prop_lineage_list)
        
        lineage_help = QLabel("Source IDチェーンを辿り派生履歴を追跡")
        lineage_help.setStyleSheet("color: #888; font-size: 10px;")
        lineage_layout.addWidget(lineage_help)
        
        layout.addWidget(lineage_group)
        
        layout.addStretch()
        
        scroll.setWidget(widget)
        return scroll
    
    def _create_validation_panel(self) -> QWidget:
        """検証パネルを作成 - Section 7"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # ステータス
        status_layout = QHBoxLayout()
        
        self._validation_status = QLabel("⏳ 検証待機中")
        self._validation_status.setStyleSheet("font-weight: bold;")
        status_layout.addWidget(self._validation_status)
        
        status_layout.addStretch()
        
        self._validation_count = QLabel("問題: 0件")
        status_layout.addWidget(self._validation_count)
        
        layout.addLayout(status_layout)
        
        # 問題リスト
        self._validation_list = QTreeWidget()
        self._validation_list.setHeaderLabels(["深刻度", "種類", "メッセージ", "要素ID"])
        self._validation_list.setColumnWidth(0, 60)
        self._validation_list.setColumnWidth(1, 120)
        self._validation_list.setColumnWidth(2, 300)
        layout.addWidget(self._validation_list)
        
        return widget
    
    def _create_history_panel(self) -> QWidget:
        """履歴パネルを作成 - Section 9: Command Pattern"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 説明
        desc = QLabel("Undo/Redo履歴 (Command Pattern)")
        desc.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(desc)
        
        # 履歴リスト
        self._history_list = QListWidget()
        layout.addWidget(self._history_list)
        
        return widget
    
    def _setup_statusbar(self):
        """ステータスバーを構築"""
        self._statusbar = QStatusBar()
        self.setStatusBar(self._statusbar)
        
        self._status_label = QLabel("準備完了")
        self._statusbar.addWidget(self._status_label, 1)
        
        # 階層レベル表示
        self._level_label = QLabel("階層: 0")
        self._level_label.setStyleSheet("color: #90CAF9;")
        self._statusbar.addPermanentWidget(self._level_label)
        
        # グラフハッシュ表示 - Section 3.1
        self._graph_hash_label = QLabel()
        self._graph_hash_label.setStyleSheet("color: #FFB74D;")
        self._statusbar.addPermanentWidget(self._graph_hash_label)
        
        self._node_count_label = QLabel("ノード: 0")
        self._statusbar.addPermanentWidget(self._node_count_label)
        
        self._edge_count_label = QLabel("エッジ: 0")
        self._statusbar.addPermanentWidget(self._edge_count_label)
    
    def _update_all(self):
        """全体を更新"""
        self._update_title()
        self._update_breadcrumb()
        self._update_node_list()
        self._update_graph_hash()
        self._update_history()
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
        """ノードリストを更新"""
        self._node_list.clear()
        for node in self._current_graph.nodes:
            # 内部グラフの内容があるかを判定 - 空ならプリミティブ扱い
            has_content = (
                node.inner_graph is not None and 
                (len(node.inner_graph.nodes) > 0 or len(node.inner_graph.edges) > 0)
            )
            if has_content:
                prefix = "📦 "  # 複合（内部グラフあり）
            else:
                prefix = "⬡ "  # プリミティブ（内部なしまたは空）
            
            item = QListWidgetItem(f"{prefix}{node.name}")
            item.setData(Qt.ItemDataRole.UserRole, node.instance_id)
            item.setToolTip(
                f"Instance ID: {node.instance_id[:16]}...\n"
                f"Semantic Hash: {node.semantic_hash[:16]}..."
            )
            self._node_list.addItem(item)
        
        self._node_count_label.setText(f"ノード: {len(self._current_graph.nodes)}")
        self._edge_count_label.setText(f"エッジ: {len(self._current_graph.edges)}")
    
    def _update_graph_hash(self):
        """グラフハッシュを更新 - Section 3.1"""
        hash_val = self._graph.semantic_hash
        self._graph_hash_label.setText(f"Hash: {hash_val[:12]}...")
        self._graph_hash_label.setToolTip(f"Semantic Hash: {hash_val}")
    
    def _update_properties(self, node: Optional[Node] = None):
        """プロパティを更新 - Section 3.1: 3層ID表示"""
        if node is None:
            self._prop_name.clear()
            self._prop_role.clear()
            self._prop_position.clear()
            self._prop_instance_id.clear()
            self._prop_source_id.clear()
            self._prop_semantic_hash.clear()
            self._prop_port_tree.clear()
            self._prop_lineage_list.clear()
            return
        
        # 基本情報
        self._prop_name.setText(node.name)
        self._prop_role.setText(node.role.name)
        self._prop_position.setText(f"({node.position.x:.0f}, {node.position.y:.0f})")
        
        # 3層ID
        self._prop_instance_id.setText(node.instance_id[:20] + "...")
        self._prop_instance_id.setToolTip(f"完全なID: {node.instance_id}")
        
        self._prop_source_id.setText(node.source_id[:20] + "..." if node.source_id else "(新規作成)")
        self._prop_source_id.setToolTip(node.source_id or "テンプレートからの生成ではありません")
        
        self._prop_semantic_hash.setText(node.semantic_hash[:20] + "...")
        self._prop_semantic_hash.setToolTip(f"完全なHash: {node.semantic_hash}")
        
        # ポート - Section 4.1
        self._prop_port_tree.clear()
        for port in node.ports:
            item = QTreeWidgetItem([
                port.name,
                port.direction.name,
                port.port_type.name
            ])
            # 方向で色分け
            if port.direction == PortDirection.INPUT:
                item.setForeground(0, QColor("#4CAF50"))
            elif port.direction == PortDirection.OUTPUT:
                item.setForeground(0, QColor("#2196F3"))
            else:
                item.setForeground(0, QColor("#FF9800"))
            
            self._prop_port_tree.addTopLevelItem(item)
        
        # 系譜 - Section 9: Lineage Tracking
        self._prop_lineage_list.clear()
        if node.source_id:
            self._prop_lineage_list.addItem(f"📋 テンプレート: {node.source_id[:24]}...")
            # 系譜チェーンがあれば追加
    
    def _update_history(self):
        """履歴を更新 - Section 9: Command Pattern"""
        self._history_list.clear()
        
        for i, entry in enumerate(self._undo_stack.history):
            timestamp = entry.timestamp.strftime("%H:%M:%S")
            label = entry.command.label if hasattr(entry.command, 'label') else type(entry.command).__name__
            
            prefix = "▶ " if i == self._undo_stack.current_index else "  "
            self._history_list.addItem(f"{prefix}[{timestamp}] {label}")
    
    def _log(self, message: str):
        """ログを追加"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{timestamp}] {message}")
        self._status_label.setText(message)
    
    # ==================== イベントハンドラ ====================
    
    def _on_node_added(self, node):
        self._update_node_list()
        self._update_graph_hash()
        self._save_snapshot(f"ノード追加: {node.name}")
        self._log(f"ノード追加: {node.name} (Hash: {node.semantic_hash[:8]}...)")
    
    def _on_node_removed(self, node):
        self._update_node_list()
        self._update_graph_hash()
        self._save_snapshot(f"ノード削除: {node.name}")
        self._log(f"ノード削除: {node.name}")
    
    def _on_edge_added(self, edge):
        """エッジ追加時"""
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._save_snapshot(f"エッジ追加: {src_name} → {tgt_name}")
        self._log(f"エッジ追加: {src_name} → {tgt_name}")
    
    def _on_edge_removed(self, edge):
        """エッジ削除時"""
        self._update_graph_hash()
        src_name = edge.source_port.owner.name if edge.source_port.owner else "?"
        tgt_name = edge.target_port.owner.name if edge.target_port.owner else "?"
        self._save_snapshot(f"エッジ削除: {src_name} → {tgt_name}")
        self._log(f"エッジ削除: {src_name} → {tgt_name}")
    
    def _on_graph_modified(self, description: str):
        """グラフが変更された時（ポート操作、リサイズなど）"""
        self._update_graph_hash()
        self._save_snapshot(description)
        self._log(description)
    
    def _on_selection_changed(self):
        """選択変更時"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        for item in selected:
            if isinstance(item, NodeItem):
                self._update_properties(item.node)
                return
        
        self._update_properties(None)
    
    def _on_node_list_clicked(self, item: QListWidgetItem):
        node_id = item.data(Qt.ItemDataRole.UserRole)
        node_item = self._canvas.graph_scene.get_node_item(node_id)
        if node_item:
            self._canvas.graph_scene.clearSelection()
            node_item.setSelected(True)
            self._canvas.centerOn(node_item)
            self._update_properties(node_item.node)
    
    def _on_node_list_double_clicked(self, item: QListWidgetItem):
        """ノードリストダブルクリック→内部に入る - Section 2.1"""
        node_id = item.data(Qt.ItemDataRole.UserRole)
        for node in self._current_graph.nodes:
            if node.instance_id == node_id and node.is_composite:
                self._enter_node(node)
                break
    
    # ==================== アクション ====================
    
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
    
    def _save_snapshot(self, description: str = "操作"):
        """グラフの状態をスナップショットとして保存"""
        import time
        
        # スナップショットを作成（JSON文字列として保存）
        snapshot = {
            'description': description,
            'timestamp': time.time(),
            'graph_json': self._serializer.serialize(self._graph),
            'hierarchy_path_names': [g.name for g in self._hierarchy_path],
            'current_graph_name': self._current_graph.name
        }
        
        # スタックに追加
        self._snapshot_stack.append(snapshot)
        
        # 最大数を超えたら古いものを削除
        while len(self._snapshot_stack) > self._max_snapshots:
            self._snapshot_stack.pop(0)
        
        # Redoスタックをクリア（新しい操作が行われたため）
        self._redo_stack.clear()
        
        self._last_snapshot_time = time.time()
        self._update_history()
    
    def _restore_snapshot(self, snapshot: dict):
        """スナップショットからグラフを復元"""
        # グラフを再構築（JSON文字列からデシリアライズ）
        self._graph = self._serializer.deserialize(snapshot['graph_json'])
        
        # 階層パスを再構築（ルートに戻る）
        self._hierarchy_path = [self._graph]
        self._current_graph = self._graph
        
        # UIを更新
        self._canvas.set_graph(self._current_graph)
        self._update_breadcrumb()
        self._update_all()
    
    def _undo(self):
        """元に戻す（スナップショットベース）"""
        if len(self._snapshot_stack) <= 1:
            self._log("元に戻す操作がありません")
            return
        
        # 現在の状態をRedoスタックに保存
        current = self._snapshot_stack.pop()
        self._redo_stack.append(current)
        
        # 前の状態を復元
        previous = self._snapshot_stack[-1]
        self._restore_snapshot(previous)
        
        self._log(f"元に戻しました: {current['description']}")
        self._update_history()
    
    def _redo(self):
        """やり直す（スナップショットベース）"""
        if len(self._redo_stack) == 0:
            self._log("やり直す操作がありません")
            return
        
        # Redoスタックから取り出して復元
        redo_snapshot = self._redo_stack.pop()
        self._snapshot_stack.append(redo_snapshot)
        self._restore_snapshot(redo_snapshot)
        
        self._log(f"やり直しました: {redo_snapshot['description']}")
        self._update_history()
    
    def _delete_selected(self):
        self._canvas.graph_scene.remove_selected()
    
    def _add_node_dialog(self):
        # デフォルト名を生成
        default_name = f"Node_{len(self._current_graph.nodes) + 1}"
        name, ok = QInputDialog.getText(self, "ノード追加", "ノード名:", text=default_name)
        if ok:
            # 空の場合はデフォルト名を使用
            if not name.strip():
                name = default_name
            
            # 重ならない位置を探す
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
        """選択ノードを内部化（グループ化）- Section 5.1"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        nodes = [item.node for item in selected if isinstance(item, NodeItem)]
        
        if len(nodes) < 2:
            QMessageBox.warning(self, "内部化", "2つ以上のノードを選択してください")
            return
        
        name, ok = QInputDialog.getText(self, "内部化", "新しいノード名:")
        if ok and name:
            cmd = GroupNodesCommand(self._current_graph, nodes, name)
            self._undo_stack.execute(cmd)
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._save_snapshot(f"内部化: {name}")
            self._log(f"内部化: {name} ({len(nodes)}ノードを内部グラフに移動)")
    
    def _ungroup_selected(self):
        """選択ノードを展開 - エッジのつながりを維持"""
        selected = self._canvas.graph_scene.selectedItems()
        from h_graph.gui.items import NodeItem
        
        for item in selected:
            if isinstance(item, NodeItem):
                node = item.node
                # 内部グラフに内容があるかチェック
                if node.inner_graph is None:
                    continue
                if len(node.inner_graph.nodes) == 0 and len(node.inner_graph.edges) == 0:
                    continue
                
                # 展開実行
                self._expand_node_with_edge_preservation(node)
                return
        
        QMessageBox.warning(self, "グループ展開", "内容のある複合ノードを選択してください")
    
    def _expand_node_with_edge_preservation(self, composite_node: Node):
        """ノードを展開してエッジのつながりを維持
        
        親ノードのポートと内部グラフのポートの対応を確実に保持し、
        展開後も外部との接続が維持されるようにする。
        """
        if composite_node.inner_graph is None:
            return
        
        inner_graph = composite_node.inner_graph
        
        # 外部から複合ノードへのエッジを記録（ポート名で記録）
        incoming_edges = []  # [(外部ポート, 複合ノードのポート名)]
        outgoing_edges = []  # [(複合ノードのポート名, 外部ポート)]
        
        for edge in self._current_graph.edges:
            if edge.target_port.owner is composite_node:
                incoming_edges.append((edge.source_port, edge.target_port.name))
            elif edge.source_port.owner is composite_node:
                outgoing_edges.append((edge.source_port.name, edge.target_port))
        
        self._log(f"展開開始: {composite_node.name}")
        self._log(f"  入力エッジ: {len(incoming_edges)}本, 出力エッジ: {len(outgoing_edges)}本")
        
        # ポートバインディングを取得（ポート名 -> 内部ノードID）
        port_bindings = getattr(composite_node, 'port_bindings', {})
        
        # 内部ノードの位置を複合ノードの位置からのオフセットで配置
        base_x = composite_node.position.x
        base_y = composite_node.position.y
        
        # 内部ノードを親グラフに追加
        inner_node_map = {}  # 内部ノードID -> 新しいノード
        new_nodes = []
        for inner_node in inner_graph.nodes:
            new_node = inner_node.clone()
            new_node.position = Point(
                base_x + inner_node.position.x,
                base_y + inner_node.position.y
            )
            self._current_graph.add_node(new_node)
            inner_node_map[inner_node.instance_id] = new_node
            new_nodes.append(new_node)
            self._log(f"  内部ノード追加: {new_node.name}")
        
        # 内部エッジを親グラフに追加
        for inner_edge in inner_graph.edges:
            src_node = inner_node_map.get(inner_edge.source_port.owner.instance_id)
            tgt_node = inner_node_map.get(inner_edge.target_port.owner.instance_id)
            
            if src_node and tgt_node:
                # 対応するポートを探す
                src_port = None
                tgt_port = None
                for p in src_node.ports:
                    if p.name == inner_edge.source_port.name:
                        src_port = p
                        break
                for p in tgt_node.ports:
                    if p.name == inner_edge.target_port.name:
                        tgt_port = p
                        break
                
                if src_port and tgt_port:
                    new_edge = Edge(source_port=src_port, target_port=tgt_port)
                    self._current_graph.add_edge(new_edge)
        
        # 外部エッジを内部ノードに接続
        # バインディングがなければ最初の入力/出力ポートを持つノードに接続
        def find_inner_node_with_input(nodes, port_bindings, comp_port_name):
            """入力ポートを持つ内部ノードを探す（バインディング優先）"""
            # ポート名でバインディングを探す
            for port_id, bound_node in port_bindings.items():
                if bound_node:
                    new_node = inner_node_map.get(bound_node.instance_id)
                    if new_node:
                        for p in new_node.ports:
                            if p.direction == PortDirection.INPUT:
                                return p
            # バインディングがなければ最初の入力ポートを持つノードを探す
            for node in nodes:
                for p in node.ports:
                    if p.direction == PortDirection.INPUT:
                        return p
            return None
        
        def find_inner_node_with_output(nodes, port_bindings, comp_port_name):
            """出力ポートを持つ内部ノードを探す（バインディング優先）"""
            # ポート名でバインディングを探す
            for port_id, bound_node in port_bindings.items():
                if bound_node:
                    new_node = inner_node_map.get(bound_node.instance_id)
                    if new_node:
                        for p in new_node.ports:
                            if p.direction == PortDirection.OUTPUT:
                                return p
            # バインディングがなければ最初の出力ポートを持つノードを探す
            for node in nodes:
                for p in node.ports:
                    if p.direction == PortDirection.OUTPUT:
                        return p
            return None
        
        # 入力エッジの接続（ポート名で対応を探す）
        for ext_port, comp_port_name in incoming_edges:
            target_port = find_inner_node_with_input(new_nodes, port_bindings, comp_port_name)
            if target_port:
                new_edge = Edge(source_port=ext_port, target_port=target_port)
                self._current_graph.add_edge(new_edge)
                self._log(f"  エッジ再接続: {ext_port.owner.name}.{ext_port.name} → {target_port.owner.name}.{target_port.name}")
        
        # 出力エッジの接続（ポート名で対応を探す）
        for comp_port_name, ext_port in outgoing_edges:
            source_port = find_inner_node_with_output(new_nodes, port_bindings, comp_port_name)
            if source_port:
                new_edge = Edge(source_port=source_port, target_port=ext_port)
                self._current_graph.add_edge(new_edge)
                self._log(f"  エッジ再接続: {source_port.owner.name}.{source_port.name} → {ext_port.owner.name}.{ext_port.name}")
        
        # 複合ノードに接続されていたエッジを削除
        edges_to_remove = [e for e in self._current_graph.edges 
                          if e.source_port.owner is composite_node or e.target_port.owner is composite_node]
        for edge in edges_to_remove:
            self._current_graph.remove_edge(edge)
        
        # 複合ノードを削除
        self._current_graph.remove_node(composite_node)
        
        # 更新
        self._canvas.set_graph(self._current_graph)
        self._update_all()
        self._save_snapshot(f"グループ展開: {composite_node.name}")
        self._log(f"グループ展開: {composite_node.name} ({len(inner_graph.nodes)}ノード)")
    
    def _enter_selected_node(self):
        """選択ノードの内部に入る - 全てのノードが対象"""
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
    
    def _register_as_template(self):
        """選択ノードをテンプレートとして登録 - Section 6"""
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
                    self._update_template_list()
                    self._log(f"テンプレート登録: {name} (Hash: {item.node.semantic_hash[:8]}...)")
                return
        
        QMessageBox.information(self, "テンプレート登録", "ノードを選択してください")
    
    def _remove_template(self):
        """テンプレートを削除"""
        item = self._template_list.currentItem()
        if item:
            source_id = item.data(Qt.ItemDataRole.UserRole)
            self._template_registry.unregister(source_id)
            self._update_template_list()
            self._log("テンプレートを削除しました")
    
    def _instantiate_template(self, item: QListWidgetItem):
        """テンプレートからインスタンスを生成 - Section 6"""
        source_id = item.data(Qt.ItemDataRole.UserRole)
        entry = self._template_registry.get(source_id)
        
        if entry:
            # テンプレートからインスタンス生成
            # Instance ID: 新規生成, Source ID: Template ID
            instance = entry.node.clone()
            instance.position = Point(200, 200)
            
            self._canvas.graph_scene.add_node(instance)
            self._log(f"テンプレートをインスタンス化: {entry.name} (Source: {source_id[:8]}...)")
    
    def _run_validation(self):
        """検証を実行 - Section 7"""
        result = self._validation_service.validate(self._graph)
        
        self._validation_list.clear()
        
        if result.is_valid:
            self._validation_status.setText("✓ 検証OK")
            self._validation_status.setStyleSheet("color: #81C784; font-weight: bold;")
            self._validation_count.setText("問題: 0件")
        else:
            self._validation_status.setText("✗ 問題あり")
            self._validation_status.setStyleSheet("color: #E57373; font-weight: bold;")
            self._validation_count.setText(f"問題: {len(result.issues)}件")
            
            for issue in result.issues:
                item = QTreeWidgetItem([
                    issue.severity.name,
                    issue.validation_type.name,
                    issue.message,
                    issue.element_id[:12] + "..." if issue.element_id else ""
                ])
                
                if issue.severity.name == "ERROR":
                    item.setForeground(0, QColor("#E57373"))
                elif issue.severity.name == "WARNING":
                    item.setForeground(0, QColor("#FFB74D"))
                
                self._validation_list.addTopLevelItem(item)
        
        return result
    
    def _reset_validation_status(self):
        """検証結果をリセット（問題が解決されたときに呼ぶ）"""
        self._validation_list.clear()
        self._validation_status.setText("⏳ 検証待機中")
        self._validation_status.setStyleSheet("color: #888; font-weight: bold;")
        self._validation_count.setText("問題: -")
    
    def _compare_hashes(self):
        """ハッシュ比較ダイアログ - Section 7: 同型性チェック"""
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
        """構造差分を表示 - Section 9: Diffing Strategy"""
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
            "<hr>"
            "<p><b>設計思想 (Section 2):</b></p>"
            "<ul>"
            "<li>階層的カプセル化 (Strict Encapsulation)</li>"
            "<li>ポート駆動トポロジー (Port-Based Topology)</li>"
            "<li>構造的同一性 (Structural Identity)</li>"
            "</ul>"
            "<hr>"
            "<p><b>3層ID体系 (Section 3.1):</b></p>"
            "<ul>"
            "<li>Instance ID (UUID) - 個体識別</li>"
            "<li>Source ID (Provenance) - 系譜情報</li>"
            "<li>Semantic Hash (Merkle) - 構造ハッシュ</li>"
            "</ul>"
        )


def main():
    """エントリーポイント"""
    import sys
    from PySide6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # ダークテーマ
    from PySide6.QtGui import QPalette, QColor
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
    
    # サンプルグラフを作成
    window._create_sample_graph()
    
    sys.exit(app.exec())


def _create_sample_graph(self):
    """サンプルグラフを作成 - 複合ノードを含む"""
    # 入力ノード
    input_node = Node(
        name="Input",
        role=NodeRole.PRIMITIVE,
        position=Point(100, 200)
    )
    input_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    # 処理ノード（複合）- Section 2.1: 階層的カプセル化
    process_node = Node(
        name="Processor",
        role=NodeRole.COMPOSITE,
        position=Point(350, 200)
    )
    process_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    process_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    # 内部グラフを作成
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
    
    # 出力ノード
    output_node = Node(
        name="Output",
        role=NodeRole.PRIMITIVE,
        position=Point(600, 200)
    )
    output_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    
    # グラフに追加
    self._canvas.graph_scene.add_node(input_node)
    self._canvas.graph_scene.add_node(process_node)
    self._canvas.graph_scene.add_node(output_node)
    
    # エッジを追加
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
    
    # 更新
    self._canvas.set_graph(self._current_graph)
    self._update_all()
    self._canvas.fit_in_view()
    self._log("サンプルグラフを作成しました")
    self._log("📦 Processorは複合ノード - ダブルクリックで内部へ移動")
    self._log("ノードを選択すると右側に3層ID体系が表示されます")

MainWindow._create_sample_graph = _create_sample_graph


if __name__ == "__main__":
    main()
