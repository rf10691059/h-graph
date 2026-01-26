"""
Undo/Redo関連のミックスイン
"""

from __future__ import annotations
from typing import TYPE_CHECKING, List
import traceback

from PySide6.QtWidgets import QMessageBox

from h_graph import Graph
from h_graph.application.commands.base import Command, CommandResult
from h_graph.gui.main_window.window.constants import ROOT_PATH_ID

if TYPE_CHECKING:
    from ..main import MainWindow


class GenericSnapshotCommand(Command):
    """スナップショットベースの変更コマンド"""
    
    CMD_ID = 10002

    def __init__(self, window: "MainWindow", pre_data: str, post_data: str, description: str):
        super().__init__(window._graph)
        self._window = window
        self._pre_data = pre_data
        self._post_data = post_data
        self._desc = description
        
        try:
            self._context_path_ids = window._get_current_path_ids()
        except:
            self._context_path_ids = [ROOT_PATH_ID]

    def _do_execute(self) -> CommandResult:
        # 初回は適用済みなので成功を返すのみ
        return CommandResult(success=True, message="Snapshot recorded")

    def _do_undo(self) -> CommandResult:
        try:
            print(f"[DEBUG] Undo Snapshot: {self._desc}")
            
            graph = self._window._serializer.deserialize(self._pre_data)
            
            target_path = self._context_path_ids
            self._window._restore_graph_state(graph, target_path)
            self._window._update_snapshot_state(self._pre_data)
            return CommandResult(success=True, message=f"Undo: {self._desc}")
            
        except Exception as e:
            print(f"Undo Error (Snapshot): {e}")
            traceback.print_exc()
            return CommandResult(success=False, message=str(e))

    def _do_redo(self) -> CommandResult:
        try:
            print(f"[DEBUG] Redo Snapshot: {self._desc}")
            
            graph = self._window._serializer.deserialize(self._post_data)
            
            target_path = self._context_path_ids
            self._window._restore_graph_state(graph, target_path)
            self._window._update_snapshot_state(self._post_data)
            return CommandResult(success=True, message=f"Redo: {self._desc}")
            
        except Exception as e:
            print(f"Redo Error (Snapshot): {e}")
            traceback.print_exc()
            return CommandResult(success=False, message=str(e))

    def redo(self) -> CommandResult:
        """コマンドを再実行（_do_redoを呼び出す）"""
        self._executed = True
        return self._do_redo()

    def id(self) -> int:
        return self.CMD_ID

    def mergeWith(self, other: Command) -> bool:
        return False
        
    def can_merge(self, other: Command) -> bool:
        return False

    @property
    def description(self) -> str:
        return self._desc


class UndoRedoMixin:
    """Undo/Redo機能"""
    
    def _undo(self: "MainWindow") -> None:
        """元に戻す"""
        if self._undo_stack.can_undo:
            self._undo_stack.undo()
            self._update_all()
    
    def _redo(self: "MainWindow") -> None:
        """やり直す"""
        if self._undo_stack.can_redo:
            self._undo_stack.redo()
            self._update_all()

    def _restore_graph_state(self: "MainWindow", restored_root: Graph, target_path_ids: List[str] = None) -> None:
        """
        復元されたグラフ全体を適用し、階層位置を再構築する
        """
        print(f"[DEBUG] Restoring graph state... Target Path: {target_path_ids}")
        
        self._graph = restored_root
        
        new_hierarchy = [self._graph]
        current_scope = self._graph
        
        if target_path_ids and len(target_path_ids) > 1:
            for node_id in target_path_ids[1:]:
                if node_id == "UNKNOWN" or node_id == "UNKNOWN_LINK":
                    break
                    
                found = False
                for node in current_scope.nodes:
                    # 堅牢なID比較
                    if str(node.instance_id) == str(node_id):
                        if node.inner_graph:
                            new_hierarchy.append(node.inner_graph)
                            current_scope = node.inner_graph
                            found = True
                        break
                
                if not found:
                    print(f"[WARN] Restore path: Node {node_id} not found in restored graph. Attempting recovery...")
                    # ここで名前によるフォールバック等が考えられるが、
                    # まずは不整合な状態で深入りせず、有効な階層までで止める
                    break 
        
        self._hierarchy_path = new_hierarchy
        self._current_graph = new_hierarchy[-1]
        
        self._canvas.set_graph(self._current_graph)
        
        if hasattr(self._canvas, 'graph_scene'):
            self._canvas.graph_scene.refresh_all_node_styles()
            
        print(f"[DEBUG] Restore complete. Hierarchy Depth: {len(self._hierarchy_path)}")

    def _update_snapshot_state(self: "MainWindow", snapshot_data: str) -> None:
        self._last_snapshot_data = snapshot_data