"""
パネル関連のウィジェット
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QTreeWidget, QTreeWidgetItem, QGroupBox, QFormLayout, QLineEdit,
    QPushButton, QScrollArea, QTabWidget,
    QTreeView, QFileSystemModel,
    QToolButton, QStyle, QMenu
)
from PySide6.QtCore import Qt, Signal, QDir
from PySide6.QtGui import QAction
from PySide6.QtGui import QColor, QFont

if TYPE_CHECKING:
    from h_graph.core.domain.models.node import Node

from h_graph.core.domain.values.types import PortDirection


class PropertyPanel(QScrollArea):
    """プロパティパネル - Section 3.1: 3層ID体系"""
    
    # ポート順序変更シグナル (node_instance_id, port_name, direction)
    port_order_changed = Signal(str, str, str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._current_node = None
        self._setup_ui()
    
    def _setup_ui(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # 基本情報
        basic_group = QGroupBox("基本情報")
        basic_layout = QFormLayout(basic_group)
        
        self.name_edit = QLineEdit()
        self.name_edit.setReadOnly(True)
        basic_layout.addRow("名前:", self.name_edit)
        
        self.role_edit = QLineEdit()
        self.role_edit.setReadOnly(True)
        basic_layout.addRow("役割:", self.role_edit)
        
        self.position_edit = QLineEdit()
        self.position_edit.setReadOnly(True)
        basic_layout.addRow("位置:", self.position_edit)
        
        layout.addWidget(basic_group)
        
        # 3層ID体系
        id_group = QGroupBox("3層ID体系 (Section 3.1)")
        id_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        id_layout = QFormLayout(id_group)
        
        self.instance_id_edit = QLineEdit()
        self.instance_id_edit.setReadOnly(True)
        self.instance_id_edit.setStyleSheet("color: #64B5F6;")
        id_layout.addRow("Instance ID:", self.instance_id_edit)
        
        instance_help = QLabel("ランタイム上でユニークな個体識別子 (UUID)")
        instance_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", instance_help)
        
        self.source_id_edit = QLineEdit()
        self.source_id_edit.setReadOnly(True)
        self.source_id_edit.setStyleSheet("color: #81C784;")
        id_layout.addRow("Source ID:", self.source_id_edit)
        
        source_help = QLabel("系譜情報 - テンプレートID / 複製元への参照")
        source_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", source_help)
        
        self.semantic_hash_edit = QLineEdit()
        self.semantic_hash_edit.setReadOnly(True)
        self.semantic_hash_edit.setStyleSheet("color: #FFB74D;")
        id_layout.addRow("Semantic Hash:", self.semantic_hash_edit)
        
        hash_help = QLabel("構造ハッシュ (Merkle Hash) - O(1)同型性判定")
        hash_help.setStyleSheet("color: #888; font-size: 10px;")
        id_layout.addRow("", hash_help)
        
        layout.addWidget(id_group)
        
        # ポート情報
        port_group = QGroupBox("ポート (Section 2.2)")
        port_layout = QVBoxLayout(port_group)
        
        self.port_tree = QTreeWidget()
        self.port_tree.setHeaderLabels(["名前", "方向", "型"])
        self.port_tree.setMaximumHeight(120)
        port_layout.addWidget(self.port_tree)
        
        # ポート順序入れ替えボタン
        port_btn_layout = QHBoxLayout()
        self.port_up_btn = QPushButton("▲ 上へ")
        self.port_up_btn.setMaximumWidth(80)
        self.port_up_btn.clicked.connect(self._on_port_move_up)
        port_btn_layout.addWidget(self.port_up_btn)
        
        self.port_down_btn = QPushButton("▼ 下へ")
        self.port_down_btn.setMaximumWidth(80)
        self.port_down_btn.clicked.connect(self._on_port_move_down)
        port_btn_layout.addWidget(self.port_down_btn)
        
        port_btn_layout.addStretch()
        port_layout.addLayout(port_btn_layout)
        
        layout.addWidget(port_group)
        
        # 系譜情報
        lineage_group = QGroupBox("系譜 (Lineage Tracking)")
        lineage_layout = QVBoxLayout(lineage_group)
        
        self.lineage_list = QListWidget()
        self.lineage_list.setMaximumHeight(80)
        lineage_layout.addWidget(self.lineage_list)
        
        lineage_help = QLabel("Source IDチェーンを辿り派生履歴を追跡")
        lineage_help.setStyleSheet("color: #888; font-size: 10px;")
        lineage_layout.addWidget(lineage_help)
        
        layout.addWidget(lineage_group)
        layout.addStretch()
        
        self.setWidget(widget)
    
    def update_properties(self, node: Optional[Node] = None):
        """プロパティを更新"""
        self._current_node = node
        
        if node is None:
            self.name_edit.clear()
            self.role_edit.clear()
            self.position_edit.clear()
            self.instance_id_edit.clear()
            self.source_id_edit.clear()
            self.semantic_hash_edit.clear()
            self.port_tree.clear()
            self.lineage_list.clear()
            return
        
        self.name_edit.setText(node.name)
        self.role_edit.setText(node.role.name)
        self.position_edit.setText(f"({node.position.x:.0f}, {node.position.y:.0f})")
        
        self.instance_id_edit.setText(node.instance_id[:20] + "...")
        self.instance_id_edit.setToolTip(f"完全なID: {node.instance_id}")
        
        self.source_id_edit.setText(node.source_id[:20] + "..." if node.source_id else "(新規作成)")
        self.source_id_edit.setToolTip(node.source_id or "テンプレートからの生成ではありません")
        
        self.semantic_hash_edit.setText(node.semantic_hash[:20] + "...")
        self.semantic_hash_edit.setToolTip(f"完全なHash: {node.semantic_hash}")
        
        self.port_tree.clear()
        for port in node.ports:
            item = QTreeWidgetItem([
                port.name,
                port.direction.name,
                port.port_type.name
            ])
            if port.direction == PortDirection.INPUT:
                item.setForeground(0, QColor("#4CAF50"))
            elif port.direction == PortDirection.OUTPUT:
                item.setForeground(0, QColor("#2196F3"))
            else:
                item.setForeground(0, QColor("#FF9800"))
            
            self.port_tree.addTopLevelItem(item)
        
        self.lineage_list.clear()
        if node.source_id:
            self.lineage_list.addItem(f"テンプレート: {node.source_id[:24]}...")
    
    def _on_port_move_up(self):
        """選択ポートを上へ移動"""
        self._move_selected_port('up')
    
    def _on_port_move_down(self):
        """選択ポートを下へ移動"""
        self._move_selected_port('down')
    
    def _move_selected_port(self, direction: str):
        """選択されたポートを移動"""
        if self._current_node is None:
            return
        
        current_item = self.port_tree.currentItem()
        if current_item is None:
            return
        
        port_name = current_item.text(0)
        self.port_order_changed.emit(
            self._current_node.instance_id,
            port_name,
            direction
        )


class ValidationPanel(QWidget):
    """検証パネル - Section 7"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # ステータス
        status_layout = QHBoxLayout()
        
        self.status_label = QLabel("⏳ 検証待機中")
        self.status_label.setStyleSheet("font-weight: bold;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        self.count_label = QLabel("問題: 0件")
        status_layout.addWidget(self.count_label)
        
        layout.addLayout(status_layout)
        
        # 問題リスト
        self.issue_tree = QTreeWidget()
        self.issue_tree.setHeaderLabels(["深刻度", "種類", "メッセージ", "要素ID"])
        self.issue_tree.setColumnWidth(0, 60)
        self.issue_tree.setColumnWidth(1, 120)
        self.issue_tree.setColumnWidth(2, 300)
        layout.addWidget(self.issue_tree)
    
    def update_result(self, result):
        """検証結果を更新"""
        self.issue_tree.clear()
        
        if result.is_valid:
            self.status_label.setText("✓ 検証OK")
            self.status_label.setStyleSheet("color: #81C784; font-weight: bold;")
            self.count_label.setText("問題: 0件")
        else:
            self.status_label.setText("✗ 問題あり")
            self.status_label.setStyleSheet("color: #E57373; font-weight: bold;")
            self.count_label.setText(f"問題: {len(result.issues)}件")
            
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
                
                self.issue_tree.addTopLevelItem(item)
    
    def reset(self):
        """検証結果をリセット"""
        self.issue_tree.clear()
        self.status_label.setText("⏳ 検証待機中")
        self.status_label.setStyleSheet("color: #888; font-weight: bold;")
        self.count_label.setText("問題: -")


class HistoryPanel(QWidget):
    """履歴パネル - Section 9: Command Pattern"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        desc = QLabel("Undo/Redo履歴 (Command Pattern)")
        desc.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(desc)
        
        self.history_list = QListWidget()
        layout.addWidget(self.history_list)
    
    def update_history(self, undo_stack):
        """履歴を更新"""
        self.history_list.clear()
        
        for i, entry in enumerate(undo_stack.history):
            timestamp = entry.timestamp.strftime("%H:%M:%S")
            label = entry.command.label if hasattr(entry.command, 'label') else type(entry.command).__name__
            
            # 【修正】 current_index ではなく undo_count を使用
            # undo_count は実行済みコマンド数であり、履歴リスト上の「現在位置（次のRedo対象）」を示す
            prefix = "▶ " if i == undo_stack.undo_count else "  "
            self.history_list.addItem(f"{prefix}[{timestamp}] {label}")


class TemplatePanel(QWidget):
    """テンプレートパネル - Section 6"""
    
    template_double_clicked = Signal(str)  # source_id
    register_clicked = Signal()
    remove_clicked = Signal(str)  # source_id
    rename_clicked = Signal(str, str)  # source_id, new_name
    preview_clicked = Signal(str)  # source_id
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        desc = QLabel("ダブルクリックでインスタンス化 / 右クリックでメニュー")
        desc.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(desc)
        
        self.template_list = QListWidget()
        self.template_list.itemDoubleClicked.connect(self._on_double_clicked)
        
        # 右クリックメニューを有効化
        self.template_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.template_list.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self.template_list)
    
    def _on_double_clicked(self, item: QListWidgetItem):
        source_id = item.data(Qt.ItemDataRole.UserRole)
        self.template_double_clicked.emit(source_id)
    
    def update_templates(self, entries):
        """テンプレートリストを更新"""
        self.template_list.clear()
        for entry in entries:
            item = QListWidgetItem(f"{entry.name} [{entry.category}]")
            item.setData(Qt.ItemDataRole.UserRole, entry.source_id)
            item.setToolTip(
                f"{entry.description}\n"
                f"Source ID: {entry.source_id[:16]}...\n"
                f"Semantic Hash: {entry.semantic_hash[:16]}..."
            )
            self.template_list.addItem(item)
    
    def get_current_source_id(self) -> Optional[str]:
        """現在選択されているテンプレートのsource_idを取得"""
        item = self.template_list.currentItem()
        if item:
            return item.data(Qt.ItemDataRole.UserRole)
        return None
    
    def _show_context_menu(self, position):
        """右クリックメニューを表示"""
        from PySide6.QtWidgets import QInputDialog
        
        menu = QMenu(self)
        
        # アイテムがある位置をクリックした場合
        item = self.template_list.itemAt(position)
        if item:
            source_id = item.data(Qt.ItemDataRole.UserRole)
            
            # プレビュー
            preview_action = QAction("プレビュー", self)
            preview_action.triggered.connect(lambda: self.preview_clicked.emit(source_id))
            menu.addAction(preview_action)
            
            menu.addSeparator()
            
            # 名前変更
            rename_action = QAction("名前を変更", self)
            rename_action.triggered.connect(lambda: self._on_rename_clicked(item, source_id))
            menu.addAction(rename_action)
            
            # 削除
            delete_action = QAction("削除", self)
            delete_action.triggered.connect(lambda: self.remove_clicked.emit(source_id))
            menu.addAction(delete_action)
        
        # メニューを表示（アイテムがある場合のみ）
        if item:
            menu.exec(self.template_list.mapToGlobal(position))
    
    def _on_rename_clicked(self, item, source_id: str):
        """名前変更ダイアログを表示"""
        from PySide6.QtWidgets import QInputDialog
        
        # 現在の名前を取得（[カテゴリ] を除去）
        current_text = item.text()
        # "名前 [カテゴリ]" 形式から名前を抽出
        if "[" in current_text:
            current_text = current_text[:current_text.rfind("[")].strip()
        
        new_name, ok = QInputDialog.getText(
            self, "テンプレート名の変更", "新しい名前:", text=current_text
        )
        if ok and new_name.strip():
            self.rename_clicked.emit(source_id, new_name.strip())

class ProjectPanel(QWidget):
    """プロジェクトパネル - プロジェクト管理機能付き"""
    
    file_double_clicked = Signal(Path)
    new_project_clicked = Signal()      # 新規作成シグナル
    delete_project_clicked = Signal(Path) # 削除シグナル
    rename_project_clicked = Signal(Path) # 名前変更シグナル
    
    def __init__(self, root_path: str = None, parent=None):
        super().__init__(parent)
        # root_pathがNoneの場合はProjectConfigから取得
        if root_path is None:
            from h_graph.gui.main_window.window.constants import ProjectConfig
            self._root_path = str(ProjectConfig.get_projects_dir())
        else:
            self._root_path = root_path
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        
        # --- ツールバーエリア (ヘッダーとボタン) ---
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setContentsMargins(4, 4, 4, 0)
        
        header = QLabel("プロジェクト")
        header.setStyleSheet("font-weight: bold; color: #BBB;")
        toolbar_layout.addWidget(header)
        
        toolbar_layout.addStretch()
        
        # 新規作成ボタン (+)
        self.btn_new = QToolButton()
        self.btn_new.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
        self.btn_new.setToolTip("新規プロジェクト作成")
        self.btn_new.clicked.connect(self.new_project_clicked.emit)
        toolbar_layout.addWidget(self.btn_new)
        
        # 名前変更ボタン
        self.btn_rename = QToolButton()
        self.btn_rename.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
        self.btn_rename.setToolTip("プロジェクト名を変更")
        self.btn_rename.clicked.connect(self._on_rename_clicked)
        toolbar_layout.addWidget(self.btn_rename)

        # 削除ボタン (Trash)
        self.btn_delete = QToolButton()
        self.btn_delete.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        self.btn_delete.setToolTip("選択したプロジェクトを削除")
        self.btn_delete.clicked.connect(self._on_delete_clicked)
        toolbar_layout.addWidget(self.btn_delete)
        
        layout.addLayout(toolbar_layout)
        
        # --- ファイルツリー ---
        self.model = QFileSystemModel()
        self.model.setRootPath(self._root_path)
        self.model.setNameFilters(["*.json"])
        self.model.setNameFilterDisables(False)
        
        # フォルダ確保
        target_dir = QDir(self._root_path)
        if not target_dir.exists():
            target_dir.mkpath(".")
        
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setRootIndex(self.model.index(self._root_path))
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(10)
        
        # 不要なカラムを隠す
        for i in range(1, 4):
            self.tree.hideColumn(i)
            
        self.tree.doubleClicked.connect(self._on_double_clicked)
        
        # 右クリックメニューを有効化
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self.tree)
    
    def get_selected_path(self) -> Optional[Path]:
        """選択されているプロジェクトファイルのパスを取得"""
        index = self.tree.currentIndex()
        if not index.isValid() or self.model.isDir(index):
            return None
        return Path(self.model.filePath(index))
    
    def refresh(self):
        """ファイルリストを更新"""
        # QFileSystemModelはファイル変更を自動検知しない場合があるので、
        # 一度別のパスを設定してから戻すことで強制更新
        self.model.setRootPath("")
        from PySide6.QtCore import QTimer
        QTimer.singleShot(50, self._do_refresh)
    
    def _do_refresh(self):
        """実際のリフレッシュ処理"""
        self.model.setRootPath(self._root_path)
        self.tree.setRootIndex(self.model.index(self._root_path))
        # 選択をクリア
        self.tree.clearSelection()

    def _on_double_clicked(self, index):
        if self.model.isDir(index):
            return
        file_path = self.model.filePath(index)
        self.file_double_clicked.emit(Path(file_path))
    
    def _on_rename_clicked(self):
        """名前変更ボタン押下時"""
        index = self.tree.currentIndex()
        if not index.isValid() or self.model.isDir(index):
            return
        file_path = Path(self.model.filePath(index))
        self.rename_project_clicked.emit(file_path)

    def _on_delete_clicked(self):
        """削除ボタン押下時"""
        index = self.tree.currentIndex()
        if not index.isValid():
            return
        
        # フォルダ選択時は無視（安全のため）
        if self.model.isDir(index):
            return

        file_path = Path(self.model.filePath(index))
        self.delete_project_clicked.emit(file_path)
    
    def _show_context_menu(self, position):
        """右クリックメニューを表示"""
        menu = QMenu(self)
        
        # 新規作成アクション（常に表示）
        new_action = QAction("新規プロジェクト作成", self)
        new_action.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
        new_action.triggered.connect(self.new_project_clicked.emit)
        menu.addAction(new_action)
        
        # ファイルが選択されている場合のみ名前変更・削除を表示
        index = self.tree.indexAt(position)
        if index.isValid() and not self.model.isDir(index):
            menu.addSeparator()
            
            # 名前変更アクション
            rename_action = QAction("名前を変更", self)
            rename_action.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
            rename_action.triggered.connect(lambda: self._context_rename(index))
            menu.addAction(rename_action)
            
            # 削除アクション
            delete_action = QAction("削除", self)
            delete_action.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
            delete_action.triggered.connect(lambda: self._context_delete(index))
            menu.addAction(delete_action)
        
        # メニューを表示
        menu.exec(self.tree.viewport().mapToGlobal(position))
    
    def _context_rename(self, index):
        """コンテキストメニューから名前変更"""
        file_path = Path(self.model.filePath(index))
        self.rename_project_clicked.emit(file_path)
    
    def _context_delete(self, index):
        """コンテキストメニューから削除"""
        file_path = Path(self.model.filePath(index))
        self.delete_project_clicked.emit(file_path)