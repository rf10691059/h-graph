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
    
    コマンドの履歴を管理し、Undo/Redo操作を提供する。
    """
    
    def __init__(self, max_size: int = 100):
        """
        Args:
            max_size: 保持する履歴の最大数
        """
        self._max_size = max_size
        self._undo_stack: deque[HistoryEntry] = deque(maxlen=max_size)
        self._redo_stack: deque[HistoryEntry] = deque()
        self._is_executing = False
        self._merge_window_ms = 500  # マージ可能な時間窓（ミリ秒）
        self._on_change_callbacks: List[Callable[[], None]] = []
    
    @property
    def can_undo(self) -> bool:
        """Undo可能かどうか"""
        return len(self._undo_stack) > 0
    
    @property
    def can_redo(self) -> bool:
        """Redo可能かどうか"""
        return len(self._redo_stack) > 0
    
    @property
    def undo_count(self) -> int:
        """Undo可能な操作数"""
        return len(self._undo_stack)
    
    @property
    def redo_count(self) -> int:
        """Redo可能な操作数"""
        return len(self._redo_stack)
    
    @property
    def history(self) -> List[HistoryEntry]:
        """履歴のリスト（古い順）"""
        return list(self._undo_stack)
    
    def execute(self, command: Command, graph: Optional[Graph] = None) -> CommandResult:
        """
        コマンドを実行して履歴に追加
        
        Args:
            command: 実行するコマンド
            graph: ハッシュ記録用のグラフ（省略可）
        
        Returns:
            実行結果
        """
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        
        try:
            # 実行前のハッシュを記録
            hash_before = graph.semantic_hash if graph else None
            
            # コマンドを実行
            result = command.execute()
            
            if result.success:
                # 履歴エントリを作成
                entry = HistoryEntry.from_command(command, hash_before)
                
                # 実行後のハッシュを記録
                if graph:
                    entry.semantic_hash_after = graph.semantic_hash
                
                # マージ可能かチェック
                if self._should_merge(entry):
                    merged = self._merge_with_last(entry)
                    if merged:
                        entry = merged
                        self._undo_stack.pop()  # 前のエントリを削除
                
                self._undo_stack.append(entry)
                
                # Redoスタックをクリア
                self._redo_stack.clear()
                
                self._notify_change()
            
            return result
            
        finally:
            self._is_executing = False
    
    def undo(self) -> CommandResult:
        """
        直前の操作を取り消し
        
        Returns:
            取り消し結果
        """
        if not self.can_undo:
            return CommandResult.fail("取り消す操作がありません")
        
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        
        try:
            entry = self._undo_stack.pop()
            result = entry.command.undo()
            
            if result.success:
                self._redo_stack.append(entry)
                self._notify_change()
            else:
                # 失敗したら戻す
                self._undo_stack.append(entry)
            
            return result
            
        finally:
            self._is_executing = False
    
    def redo(self) -> CommandResult:
        """
        取り消した操作をやり直し
        
        Returns:
            やり直し結果
        """
        if not self.can_redo:
            return CommandResult.fail("やり直す操作がありません")
        
        if self._is_executing:
            return CommandResult.fail("別のコマンドを実行中です")
        
        self._is_executing = True
        
        try:
            entry = self._redo_stack.pop()
            result = entry.command.redo()
            
            if result.success:
                self._undo_stack.append(entry)
                self._notify_change()
            else:
                # 失敗したら戻す
                self._redo_stack.append(entry)
            
            return result
            
        finally:
            self._is_executing = False
    
    def clear(self) -> None:
        """履歴をクリア"""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._notify_change()
    
    def get_undo_description(self) -> Optional[str]:
        """次のUndo操作の説明を取得"""
        if self._undo_stack:
            return self._undo_stack[-1].description
        return None
    
    def get_redo_description(self) -> Optional[str]:
        """次のRedo操作の説明を取得"""
        if self._redo_stack:
            return self._redo_stack[-1].description
        return None
    
    def on_change(self, callback: Callable[[], None]) -> None:
        """
        履歴変更時のコールバックを登録
        
        Args:
            callback: コールバック関数
        """
        self._on_change_callbacks.append(callback)
    
    def _notify_change(self) -> None:
        """変更を通知"""
        for callback in self._on_change_callbacks:
            try:
                callback()
            except Exception:
                pass
    
    def _should_merge(self, entry: HistoryEntry) -> bool:
        """前の操作とマージすべきかチェック"""
        if not self._undo_stack:
            return False
        
        last_entry = self._undo_stack[-1]
        
        # 時間窓内かチェック
        time_diff = (entry.timestamp - last_entry.timestamp).total_seconds() * 1000
        if time_diff > self._merge_window_ms:
            return False
        
        # コマンドがマージ可能かチェック
        return last_entry.command.can_merge(entry.command)
    
    def _merge_with_last(self, entry: HistoryEntry) -> Optional[HistoryEntry]:
        """前のエントリとマージ"""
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


class LineageTracker:
    """
    Lineage追跡

    Source IDの連鎖を辿ることで、コンポーネントの由来を追跡する。
    """
    
    def __init__(self):
        self._lineage_map: Dict[str, List[str]] = {}  # source_id -> instance_ids
    
    def register(self, node: Node) -> None:
        """
        ノードをLineageマップに登録
        
        Args:
            node: 登録するノード
        """
        source_id = node.source_id
        if source_id not in self._lineage_map:
            self._lineage_map[source_id] = []
        
        if node.instance_id not in self._lineage_map[source_id]:
            self._lineage_map[source_id].append(node.instance_id)
    
    def unregister(self, node: Node) -> None:
        """
        ノードをLineageマップから削除
        
        Args:
            node: 削除するノード
        """
        source_id = node.source_id
        if source_id in self._lineage_map:
            if node.instance_id in self._lineage_map[source_id]:
                self._lineage_map[source_id].remove(node.instance_id)
    
    def get_siblings(self, node: Node) -> List[str]:
        """
        同じSource IDを持つ兄弟ノードのInstance IDを取得
        
        Args:
            node: 対象ノード
        
        Returns:
            兄弟ノードのInstance IDリスト
        """
        source_id = node.source_id
        if source_id not in self._lineage_map:
            return []
        
        return [
            iid for iid in self._lineage_map[source_id]
            if iid != node.instance_id
        ]
    
    def get_all_instances(self, source_id: str) -> List[str]:
        """
        特定のSource IDから派生した全インスタンスを取得
        
        Args:
            source_id: Source ID
        
        Returns:
            Instance IDのリスト
        """
        return list(self._lineage_map.get(source_id, []))
    
    def get_impact_analysis(self, template_source_id: str) -> Dict[str, Any]:
        """
        テンプレート変更の影響分析
        
        Args:
            template_source_id: テンプレートのSource ID
        
        Returns:
            影響分析結果
        """
        affected_instances = self.get_all_instances(template_source_id)
        
        return {
            "source_id": template_source_id,
            "affected_count": len(affected_instances),
            "affected_instances": affected_instances,
        }
    
    def clear(self) -> None:
        """Lineageマップをクリア"""
        self._lineage_map.clear()
