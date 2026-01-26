"""
ファイル操作関連のミックスイン
"""

from __future__ import annotations
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog, QMessageBox, QInputDialog

from h_graph import Graph

if TYPE_CHECKING:
    from ..main import MainWindow


class FileOperationsMixin:
    """ファイル操作機能"""
    
    def _new_graph(self: "MainWindow") -> None:
        """新規グラフを作成"""
        name, ok = QInputDialog.getText(self, "新規グラフ", "グラフ名:")
        if ok and name:
            self._graph = Graph(name=name)
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._current_file = None
            
            # 履歴をクリア (修正点)
            if hasattr(self, '_undo_stack'):
                self._undo_stack.clear()
            
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._log(f"新規グラフ作成: {name}")
    
    def _open_graph(self: "MainWindow") -> None:
        """グラフファイルを開く"""
        path, _ = QFileDialog.getOpenFileName(
            self, "グラフを開く", "", "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            try:
                self._graph = self._serializer.load(path)
                self._hierarchy_path = [self._graph]
                self._current_graph = self._graph
                self._current_file = Path(path)
                
                # 履歴をクリア (修正点)
                if hasattr(self, '_undo_stack'):
                    self._undo_stack.clear()
                
                self._canvas.set_graph(self._current_graph)
                self._update_all()
                self._canvas.fit_in_view()
                self._log(f"ファイルを開きました: {path}")
            except Exception as e:
                QMessageBox.critical(self, "エラー", f"ファイルを開けませんでした:\n{e}")
    
    def _save_graph(self: "MainWindow") -> None:
        """グラフを保存"""
        if self._current_file:
            self._do_save(self._current_file)
        else:
            self._save_graph_as()
    
    def _save_graph_as(self: "MainWindow") -> None:
        """名前を付けてグラフを保存"""
        path, _ = QFileDialog.getSaveFileName(
            self, "グラフを保存", f"{self._graph.name}.json", 
            "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            self._do_save(Path(path))
    
    def _do_save(self: "MainWindow", path: Path) -> None:
        """実際の保存処理"""
        try:
            self._serializer.save(self._graph, path)
            self._current_file = path
            self._update_title()
            self._log(f"ファイルを保存しました: {path}")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"ファイルを保存できませんでした:\n{e}")