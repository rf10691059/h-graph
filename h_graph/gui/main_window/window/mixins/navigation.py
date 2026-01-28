"""
ナビゲーション関連のミックスイン
"""

from __future__ import annotations
from typing import TYPE_CHECKING, List, Optional
import traceback
import uuid

from h_graph import Graph, Node, NodeRole
from h_graph.application.commands.base import Command, CommandResult
from ..constants import ROOT_PATH_ID

if TYPE_CHECKING:
    from ..main import MainWindow


class NavigationCommand(Command):
    """ナビゲーション操作を記録するコマンド"""
    
    CMD_ID = 10001
    
    def __init__(self, window: "MainWindow", target_path_ids: List[str], description: str):
        super().__init__(window._graph)
        self._window = window
        self._target_path_ids = list(target_path_ids)
        self._desc = description
        self._uuid = uuid.uuid4()
        
        try:
            self._previous_path_ids = list(window._get_current_path_ids())
        except Exception as e:
            print(f"[ERROR] Failed to get current path: {e}")
            self._previous_path_ids = [ROOT_PATH_ID]
            
        print(f"[DEBUG] NavCmd Init: Prev={self._previous_path_ids} -> Tgt={self._target_path_ids}")

    def _do_execute(self) -> CommandResult:
        print(f"[DEBUG] Nav Execute: -> {self._target_path_ids}")
        self._window._navigate_to_path_ids_internal(self._target_path_ids)
        # 安全のためキーワード引数を使用、かつメッセージも含める
        return CommandResult(success=True, message="Navigation executed")

    def _do_undo(self) -> CommandResult:
        print(f"[DEBUG] Nav Undo: -> {self._previous_path_ids}")
        self._window._navigate_to_path_ids_internal(self._previous_path_ids)
        return CommandResult(success=True, message="Navigation undone")
        
    def _do_redo(self) -> CommandResult:
        print(f"[DEBUG] Nav Redo: -> {self._target_path_ids}")
        self._window._navigate_to_path_ids_internal(self._target_path_ids)
        return CommandResult(success=True, message="Navigation redone")
    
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
    
    def merge(self, other: Command):
        return None
        
    @property
    def description(self) -> str:
        return self._desc


class NavigationMixin:
    """階層ナビゲーション機能"""
    
    def _navigate_to_level(self: "MainWindow", level: int) -> None:
        """指定レベルに移動"""
        if level < len(self._hierarchy_path):
            target_ids = self._extract_path_ids_from_hierarchy(level + 1)
            self._execute_navigation_command(target_ids, f"階層移動: Level {level}")

    def _execute_navigation_command(self: "MainWindow", target_ids: List[str], desc: str) -> None:
        """ナビゲーションコマンドを作成して実行"""
        try:
            current_ids = self._get_current_path_ids()
            
            if target_ids == current_ids:
                return

            cmd = NavigationCommand(self, target_ids, desc)
            self._undo_stack.execute(cmd)
            self._log(f"移動: {desc}")
            
        except Exception as e:
            self._log(f"Navigation Error: {e}")
            traceback.print_exc()

    def _get_current_path_ids(self: "MainWindow") -> List[str]:
        """現在の階層パスをノードIDのリストとして取得"""
        return self._extract_path_ids_from_hierarchy(len(self._hierarchy_path))

    def _extract_path_ids_from_hierarchy(self: "MainWindow", depth: int) -> List[str]:
        """指定した深さまでの階層パスIDを抽出"""
        path_ids = [ROOT_PATH_ID]
        
        if not self._hierarchy_path or self._hierarchy_path[0] is not self._graph:
            print("[WARN] Hierarchy Root Mismatch! Resetting hierarchy base.")
            self._hierarchy_path = [self._graph]
            return path_ids

        safe_depth = min(depth, len(self._hierarchy_path))
        if safe_depth <= 1:
            return path_ids

        for i in range(safe_depth - 1):
            parent_graph = self._hierarchy_path[i]
            expected_child_graph = self._hierarchy_path[i + 1]
            
            found_id = None
            
            # 1. オブジェクト同一性
            for node in parent_graph.nodes:
                if node.inner_graph is expected_child_graph:
                    found_id = node.instance_id
                    break
            
            # 2. ID照合と修復
            if not found_id:
                expected_id = getattr(expected_child_graph, 'instance_id', None)
                if expected_id:
                    for node in parent_graph.nodes:
                        if node.inner_graph and str(node.inner_graph.instance_id) == str(expected_id):
                            found_id = node.instance_id
                            self._hierarchy_path[i+1] = node.inner_graph
                            print(f"[INFO] Hierarchy repaired at level {i+1}")
                            break

            if found_id:
                path_ids.append(found_id)
            else:
                print(f"[WARN] Hierarchy link broken at level {i}. Cannot find child graph.")
                break
                
        return path_ids

    def _navigate_to_path_ids_internal(self: "MainWindow", path_ids: List[str]) -> None:
        """IDリストからグラフに移動（履歴操作なし・内部用）"""
        self._hierarchy_path = [self._graph] 
        current_graph = self._graph
        
        for i, path_id in enumerate(path_ids):
            if path_id == ROOT_PATH_ID:
                continue
            
            found_node = None
            for node in current_graph.nodes:
                if str(node.instance_id) == str(path_id):
                    found_node = node
                    break
            
            if found_node and found_node.inner_graph:
                current_graph = found_node.inner_graph
                self._hierarchy_path.append(current_graph)
            else:
                break
        
        self._current_graph = self._hierarchy_path[-1]
        self._canvas.set_graph(self._current_graph)
        self._update_breadcrumb()
        self._update_node_list()
        
        if hasattr(self._canvas, 'graph_scene'):
            self._canvas.graph_scene.refresh_all_node_styles()
        
        # 内部グラフ全体が見えるようにビューをフィット
        self._canvas.fit_in_view()

    def _go_back(self: "MainWindow") -> None:
        """履歴を1つ戻る"""
        if self._undo_stack.can_undo:
            self._undo()
        else:
            self._log("これ以上戻れません")

    def _go_forward(self: "MainWindow") -> None:
        """履歴を1つ進む"""
        if self._undo_stack.can_redo:
            self._redo()
        else:
            self._log("これ以上進めません")

    # --- Helper Methods ---

    def _cleanup_empty_inner_graphs(self: "MainWindow") -> None:
        for i in range(len(self._hierarchy_path) - 1, 0, -1):
            current = self._hierarchy_path[i]
            parent = self._hierarchy_path[i - 1]
            for node in parent.nodes:
                if node.inner_graph is current:
                    non_interface_nodes = [n for n in current.nodes if n.role != NodeRole.INTERFACE]
                    if len(non_interface_nodes) == 0 and len(current.edges) == 0:
                        node.inner_graph = None
                    break

    def _navigate_to_path_ids(self: "MainWindow", path_ids: List[str]) -> None:
        self._execute_navigation_command(path_ids, "ナビゲーション")
    
    def _navigate_to_graph(self: "MainWindow", target: Graph) -> None:
        path_ids = self._calculate_path_ids_to_graph(target)
        if path_ids:
            self._execute_navigation_command(path_ids, f"移動: {target.name}")

    def _calculate_path_ids_to_graph(self: "MainWindow", target: Graph) -> Optional[List[str]]:
        def find_path(curr: Graph, tgt: Graph, path_ids: List[str]) -> Optional[List[str]]:
            if curr is tgt:
                return path_ids
            cid = getattr(curr, 'instance_id', None)
            tid = getattr(tgt, 'instance_id', None)
            if cid and tid and str(cid) == str(tid):
                return path_ids

            for node in curr.nodes:
                if node.inner_graph:
                    res = find_path(node.inner_graph, tgt, path_ids + [node.instance_id])
                    if res: return res
            return None
        
        return find_path(self._graph, target, [ROOT_PATH_ID])

    def _enter_node(self: "MainWindow", node: Node) -> None:
        if node.inner_graph is None:
            node.inner_graph = Graph(name=f"{node.name}_内部")
            self._log(f"内部グラフを作成: {node.name}")
        
        current_ids = self._get_current_path_ids()
        target_ids = current_ids + [node.instance_id]
        
        self._execute_navigation_command(target_ids, f"内部へ移動: {node.name}")
    
    def _enter_selected_node(self: "MainWindow") -> None:
        from h_graph.gui.items import NodeItem
        selected = self._canvas.graph_scene.selectedItems()
        for item in selected:
            if isinstance(item, NodeItem):
                self._enter_node(item.node)
                return
    
    def _exit_to_parent(self: "MainWindow") -> None:
        if len(self._hierarchy_path) > 1:
            self._navigate_to_level(len(self._hierarchy_path) - 2)