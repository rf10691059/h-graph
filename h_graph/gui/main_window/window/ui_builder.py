"""
UI構築ユーティリティ
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Callable

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, 
    QPushButton, QTabWidget, QSplitter, QListWidget, 
    QTextEdit, QStatusBar, QToolBar, QMenuBar, QMenu
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QKeySequence, QFont

from h_graph.gui.canvas import GraphCanvas
from h_graph.gui.main_window.panels import (
    PropertyPanel, ValidationPanel, HistoryPanel, TemplatePanel
)
from .constants import (
    BREADCRUMB_STYLE, PANEL_TOGGLE_BUTTON_STYLE, PanelConfig
)

if TYPE_CHECKING:
    from .main import MainWindow


class UIBuilder:
    """UI構築ヘルパークラス"""
    
    def __init__(self, window: "MainWindow"):
        self._window = window
    
    def build_central_widget(self) -> QWidget:
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        return central
    
    def build_breadcrumb(self) -> QFrame:
        widget = QFrame()
        widget.setStyleSheet(BREADCRUMB_STYLE)
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(0)
        layout.addStretch()
        return widget
    
    def build_main_splitter(self) -> QSplitter:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(4)
        return splitter
    
    def build_center_splitter(self) -> QSplitter:
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(4)
        splitter.setMinimumWidth(0)
        return splitter
    
    def build_left_panel(self) -> QSplitter:  # 戻り値を変更
        # 垂直分割のスプリッターを作成
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(4)
        splitter.setMinimumWidth(0)
        return splitter
    
    def build_right_panel(self) -> tuple[QWidget, PropertyPanel]:
        widget = QWidget()
        widget.setMinimumWidth(0)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        property_panel = PropertyPanel()
        property_panel.setMinimumWidth(0)
        layout.addWidget(property_panel)
        return widget, property_panel
    
    def build_bottom_panel(self) -> QTabWidget:
        tab_widget = QTabWidget()
        tab_widget.setMinimumHeight(0)
        return tab_widget
    
    def build_canvas(self) -> GraphCanvas:
        return GraphCanvas()
    
    def build_node_list(self) -> QListWidget:
        return QListWidget()
    
    def build_log_text(self) -> QTextEdit:
        log_text = QTextEdit()
        log_text.setReadOnly(True)
        log_text.setFont(QFont("Menlo", 10))
        return log_text
    
    def build_panel_toggle_button(self, callback: Callable) -> QPushButton:
        btn = QPushButton("◫ パネル")
        btn.setCheckable(True)
        btn.setChecked(True)
        btn.setStyleSheet(PANEL_TOGGLE_BUTTON_STYLE)
        btn.setToolTip("パネルの表示/非表示 (Ctrl+J)")
        btn.clicked.connect(callback)
        return btn
    
    def build_status_labels(self) -> dict:
        labels = {
            "status": QLabel("準備完了"),
            "level": QLabel("階層: 0"),
            "graph_hash": QLabel(),
            "node_count": QLabel("ノード: 0"),
            "edge_count": QLabel("エッジ: 0"),
        }
        labels["level"].setStyleSheet("color: #90CAF9;")
        labels["graph_hash"].setStyleSheet("color: #FFB74D;")
        return labels


class MenuBuilder:
    """メニュー構築ヘルパークラス"""
    
    def __init__(self, window: "MainWindow"):
        self._window = window
    
    def build_file_menu(self, menubar: QMenuBar) -> QMenu:
        menu = menubar.addMenu("ファイル(&F)")
        actions = [
            ("新規プロジェクト(&N)", QKeySequence.StandardKey.New, self._window._create_new_project),
            ("開く(&O)...", QKeySequence.StandardKey.Open, self._window._open_graph),
            None,
            ("保存(&S)", QKeySequence.StandardKey.Save, self._window._save_graph),
            ("名前を付けて保存(&A)...", QKeySequence.StandardKey.SaveAs, self._window._save_graph_as),
            None,
            ("終了(&Q)", QKeySequence.StandardKey.Quit, self._window.close),
        ]
        self._add_menu_actions(menu, actions)
        return menu
    
    def build_edit_menu(self, menubar: QMenuBar) -> QMenu:
        menu = menubar.addMenu("編集(&E)")
        actions = [
            ("元に戻す(&U)", QKeySequence.StandardKey.Undo, self._window._undo),
            ("やり直す(&R)", QKeySequence.StandardKey.Redo, self._window._redo),
            None,
            ("削除(&D)", QKeySequence.StandardKey.Delete, self._window._delete_selected),
            None,
            ("ノードを内部化(&G)", Qt.Modifier.CTRL | Qt.Key.Key_G, self._window._group_selected),
            ("内部を展開(&U)", Qt.Modifier.CTRL | Qt.Modifier.SHIFT | Qt.Key.Key_G, self._window._ungroup_selected),
        ]
        self._add_menu_actions(menu, actions)
        return menu
    
    def build_node_menu(self, menubar: QMenuBar) -> QMenu:
        menu = menubar.addMenu("ノード(&N)")
        actions = [
            ("ノードを追加(&A)...", Qt.Modifier.CTRL | Qt.Key.Key_N, self._window._add_node_dialog),
            None,
            ("ノード内部へ(&E)", Qt.Key.Key_Return, self._window._enter_selected_node),
            ("親に戻る(&X)", Qt.Key.Key_Escape, self._window._exit_to_parent),
            None,
            ("テンプレートとして登録(&T)...", None, self._window._register_as_template),
        ]
        self._add_menu_actions(menu, actions)
        return menu
    
    def build_validate_menu(self, menubar: QMenuBar) -> QMenu:
        menu = menubar.addMenu("検証(&V)")
        actions = [
            ("今すぐ検証(&V)", Qt.Modifier.CTRL | Qt.Key.Key_B, self._window._run_validation),
            None,
            ("Semantic Hash 比較(&H)...", None, self._window._compare_hashes),
            ("構造差分を検出(&D)...", None, self._window._show_structural_diff),
        ]
        self._add_menu_actions(menu, actions)
        return menu
    
    def build_view_menu(self, menubar: QMenuBar) -> tuple[QMenu, QMenu]:
        menu = menubar.addMenu("表示(&W)")
        actions = [
            ("全体を表示(&F)", Qt.Key.Key_F, self._window._canvas.fit_in_view),
            ("ズームをリセット(&R)", None, self._window._canvas._reset_zoom),
            None,
        ]
        self._add_menu_actions(menu, actions)
        panel_menu = menu.addMenu("パネル表示(&P)")
        menu.addSeparator()
        reset_layout_action = QAction("レイアウトをリセット(&L)", self._window)
        reset_layout_action.triggered.connect(self._window._reset_layout)
        menu.addAction(reset_layout_action)
        return menu, panel_menu
    
    def build_help_menu(self, menubar: QMenuBar) -> QMenu:
        menu = menubar.addMenu("ヘルプ(&H)")
        about_action = QAction("H-Graphについて(&A)", self._window)
        about_action.triggered.connect(self._window._show_about)
        menu.addAction(about_action)
        return menu
    
    def _add_menu_actions(self, menu: QMenu, actions: list) -> None:
        for action_def in actions:
            if action_def is None:
                menu.addSeparator()
            else:
                name, shortcut, callback = action_def
                action = QAction(name, self._window)
                if shortcut is not None:
                    action.setShortcut(shortcut)
                action.triggered.connect(callback)
                menu.addAction(action)


class ToolbarBuilder:
    """ツールバー構築ヘルパークラス"""
    
    def __init__(self, window: "MainWindow"):
        self._window = window
    
    def build_main_toolbar(self) -> tuple[QToolBar, QAction, QAction]:
        """メインツールバーを構築"""
        toolbar = QToolBar("メイン")
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        
        # Back (Undo)
        back_action = QAction("◀ Back", self._window)
        back_action.setToolTip("前の状態に戻る (Undo)")
        back_action.triggered.connect(self._window._go_back)
        toolbar.addAction(back_action)
        
        # Forward (Redo)
        forward_action = QAction("Forward ▶", self._window)
        forward_action.setToolTip("次の状態に進む (Redo)")
        forward_action.triggered.connect(self._window._go_forward)
        toolbar.addAction(forward_action)
        
        # [cite_start]「親へ」ボタンを削除しました [cite: 122]
        
        toolbar.addSeparator()
        
        toolbar.addAction("新規プロジェクト", self._window._create_new_project)
        toolbar.addAction("開く", self._window._open_graph)
        toolbar.addAction("保存", self._window._save_graph)
        toolbar.addSeparator()
        
        toolbar.addAction("ノード追加", self._window._add_node_dialog)
        toolbar.addAction("内部化", self._window._group_selected)
        toolbar.addAction("展開", self._window._ungroup_selected)
        toolbar.addSeparator()
        
        toolbar.addAction("検証", self._window._run_validation)
        toolbar.addAction("全体表示", self._window._canvas.fit_in_view)
        
        return toolbar, back_action, forward_action