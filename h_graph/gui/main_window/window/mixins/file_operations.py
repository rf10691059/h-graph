"""
ファイル操作関連のミックスイン
"""

from __future__ import annotations
from pathlib import Path
from typing import TYPE_CHECKING
from datetime import datetime

from PySide6.QtWidgets import QFileDialog, QMessageBox, QInputDialog

from h_graph import Graph
from ..constants import ProjectConfig

if TYPE_CHECKING:
    from ..main import MainWindow


class FileOperationsMixin:
    """ファイル操作機能"""
    
    def _get_projects_dir(self: "MainWindow") -> Path:
        """プロジェクトディレクトリを取得"""
        return ProjectConfig.get_projects_dir()
    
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
            
            # ログをクリア
            if hasattr(self, '_log_text'):
                self._log_text.clear()
            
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
    
    def _open_graph(self: "MainWindow") -> None:
        """グラフファイルを開く（ダイアログ経由）"""
        # 保存確認などのロジックがあればここに追加
        
        path, _ = QFileDialog.getOpenFileName(
            self, "グラフを開く", "", "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            self._load_graph_from_path(Path(path))

    def _load_graph_from_path(self: "MainWindow", path: Path) -> None:
        """指定パスからグラフを読み込む（変更チェック付き）"""
        # ★追加: 未保存の変更があれば確認
        if not self._check_unsaved_changes():
            return

        # 現在のプロジェクトのログを保存
        self._save_project_log()

        try:
            self._graph = self._serializer.load(path)
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._current_file = path
            
            if hasattr(self, '_undo_stack'):
                self._undo_stack.clear()
            
            # ログをクリアして読み込み
            if hasattr(self, '_log_text'):
                self._log_text.clear()
            
            # プロジェクトのログを読み込み
            self._load_project_log()
            
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            self._canvas.fit_in_view()
            
            # ★追加: 読み込み直後は「変更なし」状態にする
            self.setWindowModified(False)
            self._update_title()
            
            self._log(f"プロジェクトを開きました: {path.name}")
            
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"ファイルを開けませんでした:\n{e}")
    
    def _save_graph(self: "MainWindow") -> None:
        """グラフを保存（プロジェクトとして保存）"""
        if self._current_file:
            self._do_save(self._current_file)
        else:
            # ファイルがない場合は新規プロジェクトとして保存
            self._save_as_project()
    
    def _save_as_project(self: "MainWindow") -> None:
        """新規プロジェクトとして保存"""
        name, ok = QInputDialog.getText(
            self, "プロジェクトとして保存", 
            "プロジェクト名:",
            text=self._graph.name
        )
        if not ok or not name.strip():
            return
        
        safe_name = name.strip()
        project_dir = self._get_projects_dir()
        project_dir.mkdir(exist_ok=True)
        
        file_path = project_dir / f"{safe_name}.json"
        
        if file_path.exists():
            ret = QMessageBox.question(
                self, "上書き確認",
                f"プロジェクト '{safe_name}' は既に存在します。上書きしますか？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if ret != QMessageBox.StandardButton.Yes:
                return
        
        # グラフ名を更新
        self._graph.name = safe_name
        self._do_save(file_path)
        
        # プロジェクトパネルを更新
        if hasattr(self, '_project_panel'):
            self._project_panel.refresh()

    def _save_graph_as(self: "MainWindow") -> None:
        """名前を付けてグラフを保存（従来の機能を保持）"""
        project_dir = self._get_projects_dir()
        path, _ = QFileDialog.getSaveFileName(
            self, "グラフを保存", 
            str(project_dir / f"{self._graph.name}.json"), 
            "H-Graph JSON (*.json);;すべてのファイル (*)"
        )
        if path:
            self._do_save(Path(path))
            # プロジェクトパネルを更新
            if hasattr(self, '_project_panel'):
                self._project_panel.refresh()
    
    def _do_save(self: "MainWindow", path: Path) -> None:
        """実際の保存処理"""
        try:
            self._serializer.save(self._graph, path)
            self._current_file = path
            
            # プロジェクトのログも保存
            self._save_project_log()
            
            # ★追加: 保存成功したら「変更なし」状態にする
            self.setWindowModified(False)
            self._update_title()
            
            self._log(f"プロジェクトを保存しました: {path.stem}")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"ファイルを保存できませんでした:\n{e}")
    
    def _create_new_project(self: "MainWindow") -> None:
        """新規プロジェクトを作成"""
        # ★追加: 現在の作業内容を確認
        if not self._check_unsaved_changes():
            return

        # プロジェクト名の入力
        name, ok = QInputDialog.getText(self, "新規プロジェクト", "プロジェクト名:")
        if not ok or not name.strip():
            return
        
        safe_name = name.strip()
        project_dir = self._get_projects_dir()
        project_dir.mkdir(exist_ok=True)
        
        file_path = project_dir / f"{safe_name}.json"
        
        if file_path.exists():
            QMessageBox.warning(self, "エラー", "同名のプロジェクトが既に存在します。")
            return
            
        try:
            # 新規グラフを作成して保存
            new_graph = Graph(name=safe_name)
            self._serializer.save(new_graph, file_path)
            
            # 現在の状態をリセット
            self._graph = new_graph
            self._hierarchy_path = [self._graph]
            self._current_graph = self._graph
            self._current_file = file_path
            
            # 履歴とログをクリア
            if hasattr(self, '_undo_stack'):
                self._undo_stack.clear()
            if hasattr(self, '_log_text'):
                self._log_text.clear()
            
            # キャンバスを更新
            self._canvas.set_graph(self._current_graph)
            self._update_all()
            
            # 変更なし状態に
            self.setWindowModified(False)
            self._update_title()
            
            # プロジェクトパネルを更新
            if hasattr(self, '_project_panel'):
                self._project_panel.refresh()
            
            self._log(f"プロジェクトを作成しました: {safe_name}")
            
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"プロジェクトの作成に失敗しました:\n{e}")

    def _rename_project(self: "MainWindow", path: Path) -> None:
        """プロジェクト名を変更"""
        current_name = path.stem
        new_name, ok = QInputDialog.getText(
            self, "プロジェクト名変更", 
            "新しいプロジェクト名:",
            text=current_name
        )
        
        if not ok or not new_name.strip():
            return
        
        new_name = new_name.strip()
        if new_name == current_name:
            return
        
        new_path = path.parent / f"{new_name}.json"
        
        if new_path.exists():
            QMessageBox.warning(self, "エラー", "同名のプロジェクトが既に存在します。")
            return
        
        try:
            # まずグラフを読み込んで名前を変更してから保存
            graph = self._serializer.load(path)
            graph.name = new_name
            self._serializer.save(graph, path)
            
            # ファイル名変更
            path.rename(new_path)
            
            # 関連ファイル（ログ、履歴）も名前変更
            log_path = path.with_suffix('.log')
            if log_path.exists():
                log_path.rename(new_path.with_suffix('.log'))
            
            history_path = path.with_suffix('.history')
            if history_path.exists():
                history_path.rename(new_path.with_suffix('.history'))
            
            # 現在開いているプロジェクトだった場合
            if self._current_file and self._current_file.resolve() == path.resolve():
                self._current_file = new_path
                # グラフ名も更新
                self._graph.name = new_name
                self._update_title()
            
            # プロジェクトパネルを更新
            if hasattr(self, '_project_panel'):
                self._project_panel.refresh()
            
            self._log(f"プロジェクト名を変更: {current_name} → {new_name}")
            
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"名前の変更に失敗しました:\n{e}")

    def _delete_project(self: "MainWindow", path: Path) -> None:
        """プロジェクトファイルの削除"""
        ret = QMessageBox.question(
            self, "削除の確認", 
            f"プロジェクト '{path.stem}' を削除しますか？\nこの操作は元に戻せません。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if ret == QMessageBox.StandardButton.Yes:
            try:
                # ファイル削除
                path.unlink()
                
                # 関連ファイル（ログ、履歴）も削除
                log_path = path.with_suffix('.log')
                if log_path.exists():
                    log_path.unlink()
                
                history_path = path.with_suffix('.history')
                if history_path.exists():
                    history_path.unlink()
                
                self._log(f"プロジェクトを削除しました: {path.stem}")
                
                # プロジェクトパネルを更新
                if hasattr(self, '_project_panel'):
                    self._project_panel.refresh()
                
                # もし現在開いているファイルだったら、新規画面にリセット
                if self._current_file and self._current_file.resolve() == path.resolve():
                    self._graph = Graph(name="New Graph")
                    self._hierarchy_path = [self._graph]
                    self._current_graph = self._graph
                    self._current_file = None
                    if hasattr(self, '_undo_stack'):
                        self._undo_stack.clear()
                    if hasattr(self, '_log_text'):
                        self._log_text.clear()
                    self._canvas.set_graph(self._current_graph)
                    self._update_all()
                    self.setWindowModified(False)
                    
            except Exception as e:
                QMessageBox.critical(self, "エラー", f"削除できませんでした:\n{e}")

    def _check_unsaved_changes(self: "MainWindow") -> bool:
        """
        未保存の変更があるか確認する
        Returns: True=続行OK, False=キャンセル
        """
        # ウィンドウの変更フラグをチェック
        has_changes = self.isWindowModified()
        
        # 未保存の新規プロジェクトでノードがある場合も確認対象
        if not has_changes and self._current_file is None:
            if len(self._graph.nodes) > 0 or len(self._graph.edges) > 0:
                has_changes = True
        
        # 変更がない場合はそのまま続行
        if not has_changes:
            return True
        
        # 新規プロジェクト（未保存）の場合は特別なメッセージ
        if self._current_file is None:
            ret = QMessageBox.question(
                self, "未保存のプロジェクト",
                f"現在のプロジェクト '{self._graph.name}' はまだ保存されていません。\n新規プロジェクトとして保存しますか？",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
            )
        else:
            ret = QMessageBox.question(
                self, "未保存の変更",
                f"現在のプロジェクト '{self._graph.name}' には未保存の変更があります。\n保存しますか？",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
            )
        
        if ret == QMessageBox.StandardButton.Save:
            self._save_graph()
            return True
        elif ret == QMessageBox.StandardButton.Discard:
            return True
        else:
            return False
    
    def _save_project_log(self: "MainWindow") -> None:
        """現在のプロジェクトのログを保存"""
        if not self._current_file:
            return
        
        if not hasattr(self, '_log_text'):
            return
        
        try:
            log_path = self._current_file.with_suffix('.log')
            log_content = self._log_text.toPlainText()
            
            # ログの最大行数を制限（最新1000行を保持）
            lines = log_content.split('\n')
            if len(lines) > 1000:
                lines = lines[-1000:]
                log_content = '\n'.join(lines)
            
            log_path.write_text(log_content, encoding='utf-8')
        except Exception:
            pass  # ログ保存の失敗は無視
    
    def _load_project_log(self: "MainWindow") -> None:
        """現在のプロジェクトのログを読み込み"""
        if not self._current_file:
            return
        
        if not hasattr(self, '_log_text'):
            return
        
        try:
            log_path = self._current_file.with_suffix('.log')
            if log_path.exists():
                log_content = log_path.read_text(encoding='utf-8')
                self._log_text.setPlainText(log_content)
                
                # ログの末尾にスクロール
                cursor = self._log_text.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                self._log_text.setTextCursor(cursor)
        except Exception:
            pass  # ログ読み込みの失敗は無視