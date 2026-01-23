"""
ダイアログ関連のクラス
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QGroupBox, QDialogButtonBox
)
from PySide6.QtCore import Qt

from h_graph.core.domain.values.types import PortDirection


class PortBindingDialog(QDialog):
    """ポートバインディングダイアログ - 内部ポートと外部ポートの対応付け"""
    
    def __init__(self, node, parent=None):
        super().__init__(parent)
        self.node = node
        self.bindings = {}
        
        self.setWindowTitle(f"'{node.name}' のポート設定")
        self.setMinimumWidth(500)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 説明
        desc = QLabel(
            "内部グラフのノードを外部ポートに対応付けます。\n"
            "内部の入力/出力ノードを選択してください。"
        )
        desc.setStyleSheet("color: #888;")
        layout.addWidget(desc)
        
        # 入力ポート
        input_group = QGroupBox("入力ポート")
        input_layout = QVBoxLayout(input_group)
        
        self._input_combos = {}
        for port in self.node.ports:
            if port.direction == PortDirection.INPUT:
                row = QHBoxLayout()
                row.addWidget(QLabel(f"{port.name}:"))
                combo = QComboBox()
                combo.addItem("(未設定)", None)
                if self.node.inner_graph:
                    for inner_node in self.node.inner_graph.nodes:
                        combo.addItem(f"📥 {inner_node.name}", inner_node)
                row.addWidget(combo)
                input_layout.addLayout(row)
                self._input_combos[port.instance_id] = combo
        
        layout.addWidget(input_group)
        
        # 出力ポート
        output_group = QGroupBox("出力ポート")
        output_layout = QVBoxLayout(output_group)
        
        self._output_combos = {}
        for port in self.node.ports:
            if port.direction == PortDirection.OUTPUT:
                row = QHBoxLayout()
                row.addWidget(QLabel(f"{port.name}:"))
                combo = QComboBox()
                combo.addItem("(未設定)", None)
                if self.node.inner_graph:
                    for inner_node in self.node.inner_graph.nodes:
                        combo.addItem(f"📤 {inner_node.name}", inner_node)
                row.addWidget(combo)
                output_layout.addLayout(row)
                self._output_combos[port.instance_id] = combo
        
        layout.addWidget(output_group)
        
        # ボタン
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | 
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def get_bindings(self):
        """設定されたバインディングを取得"""
        bindings = {}
        for port_id, combo in self._input_combos.items():
            inner_node = combo.currentData()
            if inner_node:
                bindings[port_id] = inner_node
        for port_id, combo in self._output_combos.items():
            inner_node = combo.currentData()
            if inner_node:
                bindings[port_id] = inner_node
        return bindings
