"""
History: Undo/Redo機構とLineage管理

Command Patternを用いたUndo/Redoスタックと、
Source IDの連鎖を辿るLineage追跡機能を提供。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional, Dict, Any, Callable
from datetime import datetime
from collections import deque
import traceback

from h_graph.application.commands.base import Command, CommandResult

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node


@dataclass
class HistoryEntry:
    """履歴エントリ"""
    command: Command
    timestamp: datetime
    description: str
    semantic_hash_before: Optional[str] = None
    semantic_hash_after: Optional[str] = None
    
    @classmethod
    def from_command(cls, command: Command, hash_before: Optional[str] = None) -> HistoryEntry:
        """コマンドから履歴エントリを作成"""
        return cls(
            command=command,
            timestamp=datetime.now(),
            description=command.description,
            semantic_hash_before=hash_before
        )


class UndoStack:
    """
    Undo/Redoスタック
    """
    
    def __init__(self, max_size: int = 100):
        self._max_size = max_size
        self._undo_stack: deque[HistoryEntry] = deque(maxlen=max_size)
        self._redo_stack: deque[HistoryEntry] = deque()
        self._is_executing = False
        self._merge_window_ms = 500
        self._on_change_callbacks: List[Callable[[], None]] = []
    
    @property
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0
    
    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0
    
    @property
    def undo_count(self) -> int:
        return len(self._undo_stack)
    
    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)
    
    @property
    def history(self) -> List[HistoryEntry]:
        return list(self._undo_stack)
    
    def execute(self, command: Command, graph: Optional[Graph] = None) -> CommandResult:
        """コマンドを実行して履歴に追加"""
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        
        try:
            # 実行前のハッシュ
            hash_before = graph.semantic_hash if graph else None
            
            # コマンド実行
            result = command.execute()
            
            if result.success:
                entry = HistoryEntry.from_command(command, hash_before)
                if graph:
                    entry.semantic_hash_after = graph.semantic_hash
                
                # マージ判定
                is_merged = False
                if self._should_merge(entry):
                    merged_entry = self._merge_with_last(entry)
                    if merged_entry:
                        # マージ成功：最後のエントリを置き換える
                        print(f"[DEBUG] UndoStack: Merged command '{command.description}'")
                        self._undo_stack.pop()
                        self._undo_stack.append(merged_entry)
                        is_merged = True
                
                if not is_merged:
                    # 通常追加
                    self._undo_stack.append(entry)
                    print(f"[DEBUG] UndoStack: Pushed '{command.description}'. New Count: {len(self._undo_stack)}")
                
                # Redoスタックはクリア
                self._redo_stack.clear()
                self._notify_change()
            else:
                print(f"[ERROR] UndoStack: Command execution failed: {result.message}")
            
            return result
            
        except Exception as e:
            print(f"[CRITICAL] UndoStack: Exception in execute: {e}")
            traceback.print_exc()
            return CommandResult.fail(str(e))
            
        finally:
            self._is_executing = False
    
    def undo(self) -> CommandResult:
        if not self.can_undo:
            return CommandResult.fail("取り消す操作がありません")
        
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        try:
            entry = self._undo_stack.pop()
            print(f"[DEBUG] UndoStack: Undoing '{entry.description}'")
            
            result = entry.command.undo()
            
            if result.success:
                self._redo_stack.append(entry)
                self._notify_change()
            else:
                self._undo_stack.append(entry) # 戻す
                print(f"[ERROR] UndoStack: Undo failed: {result.message}")
            
            return result
        except Exception as e:
            print(f"[CRITICAL] UndoStack: Exception in undo: {e}")
            traceback.print_exc()
            # エラー時はスタックに戻しておくのが安全
            self._undo_stack.append(entry)
            return CommandResult.fail(str(e))
        finally:
            self._is_executing = False
    
    def redo(self) -> CommandResult:
        if not self.can_redo:
            return CommandResult.fail("やり直す操作がありません")
        
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        try:
            entry = self._redo_stack.pop()
            print(f"[DEBUG] UndoStack: Redoing '{entry.description}'")
            
            result = entry.command.redo()
            
            if result.success:
                self._undo_stack.append(entry)
                self._notify_change()
            else:
                self._redo_stack.append(entry) # 戻す
            
            return result
        finally:
            self._is_executing = False
    
    def clear(self) -> None:
        print("[DEBUG] UndoStack: Cleared")
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._notify_change()
    
    def get_undo_description(self) -> Optional[str]:
        if self._undo_stack:
            return self._undo_stack[-1].description
        return None
    
    def get_redo_description(self) -> Optional[str]:
        if self._redo_stack:
            return self._redo_stack[-1].description
        return None
    
    def on_change(self, callback: Callable[[], None]) -> None:
        self._on_change_callbacks.append(callback)
    
    def _notify_change(self) -> None:
        for callback in self._on_change_callbacks:
            try:
                callback()
            except Exception:
                pass
    
    def _should_merge(self, entry: HistoryEntry) -> bool:
        if not self._undo_stack:
            return False
        
        last_entry = self._undo_stack[-1]
        
        # クラスが違う場合はマージしない（安全策）
        if type(last_entry.command) != type(entry.command):
            return False

        # 時間窓チェック
        time_diff = (entry.timestamp - last_entry.timestamp).total_seconds() * 1000
        if time_diff > self._merge_window_ms:
            return False
        
        # コマンド自身の判定
        return last_entry.command.can_merge(entry.command)
    
    def _merge_with_last(self, entry: HistoryEntry) -> Optional[HistoryEntry]:
        if not self._undo_stack:
            return None
        
        last_entry = self._undo_stack[-1]
        merged_command = last_entry.command.merge(entry.command)
        
        if merged_command is None:
            return None
        
        return HistoryEntry(
            command=merged_command,
            timestamp=entry.timestamp,
            description=merged_command.description,
            semantic_hash_before=last_entry.semantic_hash_before,
            semantic_hash_after=entry.semantic_hash_after
        )

# LineageTrackerは変更なし
class LineageTracker:
    def __init__(self):
        self._lineage_map: Dict[str, List[str]] = {}

    def register(self, node: Node) -> None:
        source_id = node.source_id
        if source_id not in self._lineage_map:
            self._lineage_map[source_id] = []
        if node.instance_id not in self._lineage_map[source_id]:
            self._lineage_map[source_id].append(node.instance_id)
    
    def unregister(self, node: Node) -> None:
        source_id = node.source_id
        if source_id in self._lineage_map:
            if node.instance_id in self._lineage_map[source_id]:
                self._lineage_map[source_id].remove(node.instance_id)
    
    def get_siblings(self, node: Node) -> List[str]:
        source_id = node.source_id
        if source_id not in self._lineage_map:
            return []
        return [iid for iid in self._lineage_map[source_id] if iid != node.instance_id]
    
    def get_all_instances(self, source_id: str) -> List[str]:
        return list(self._lineage_map.get(source_id, []))
    
    def get_impact_analysis(self, template_source_id: str) -> Dict[str, Any]:
        affected = self.get_all_instances(template_source_id)
        return {"source_id": template_source_id, "affected_count": len(affected), "affected_instances": affected}
    
    def clear(self) -> None:
        self._lineage_map.clear()