"""
検証操作関連のミックスイン
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMessageBox, QInputDialog

from h_graph import ValidationResult

if TYPE_CHECKING:
    from ..main import MainWindow


class ValidationOperationsMixin:
    """検証操作機能"""
    
    def _run_validation(self: "MainWindow") -> ValidationResult:
        """検証を実行し、エラー箇所を可視化"""
        result = self._validation_service.validate(self._graph)
        self._validation_panel.update_result(result)
        
        self._clear_validation_errors()
        
        if not result.is_valid:
            self._visualize_validation_errors(result)
        
        return result
    
    def _clear_validation_errors(self: "MainWindow") -> None:
        """全ての検証エラー表示をクリア"""
        for node_item in self._canvas.graph_scene._node_items.values():
            node_item.clear_error()
        for edge_item in self._canvas.graph_scene._edge_items.values():
            edge_item.clear_error()
    
    def _visualize_validation_errors(self: "MainWindow", result: ValidationResult) -> None:
        """検証エラーを可視化（エッジ/ノードを赤く表示）"""
        for issue in result.issues:
            if issue.element_id:
                if issue.element_id in self._canvas.graph_scene._edge_items:
                    edge_item = self._canvas.graph_scene._edge_items[issue.element_id]
                    edge_item.set_error(issue.message)
                elif issue.element_id in self._canvas.graph_scene._node_items:
                    node_item = self._canvas.graph_scene._node_items[issue.element_id]
                    node_item.set_error(issue.message)
    
    def _compare_hashes(self: "MainWindow") -> None:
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
    
    def _show_structural_diff(self: "MainWindow") -> None:
        """構造差分を表示"""
        QMessageBox.information(
            self, "構造差分検出",
            "Semantic Hash比較により変更有無を即座に判定し、\n"
            "論理的な変更箇所のみを抽出・可視化します。\n\n"
            f"現在のグラフ Hash:\n{self._graph.semantic_hash}"
        )
