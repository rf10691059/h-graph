"""
スナップショット管理: Undo/Redo用
"""

from __future__ import annotations
from typing import TYPE_CHECKING, List, Optional, Callable
import time

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.infrastructure.persistence.json_serializer import JsonSerializer


class SnapshotManager:
    """スナップショットベースのUndo/Redo管理"""
    
    def __init__(self, serializer: JsonSerializer, max_snapshots: int = 50):
        self._serializer = serializer
        self._max_snapshots = max_snapshots
        self._snapshot_stack: List[dict] = []
        self._redo_stack: List[dict] = []
        self._last_snapshot_time = 0.0
        self._on_changed: Optional[Callable] = None
    
    def set_on_changed(self, callback: Callable):
        """変更時のコールバックを設定"""
        self._on_changed = callback
    
    def save(self, graph: Graph, description: str = "操作"):
        """グラフの状態をスナップショットとして保存"""
        snapshot = {
            'description': description,
            'timestamp': time.time(),
            'graph_json': self._serializer.serialize(graph),
        }
        
        self._snapshot_stack.append(snapshot)
        
        while len(self._snapshot_stack) > self._max_snapshots:
            self._snapshot_stack.pop(0)
        
        self._redo_stack.clear()
        self._last_snapshot_time = time.time()
        
        if self._on_changed:
            self._on_changed()
    
    def undo(self) -> Optional[Graph]:
        """元に戻す"""
        if len(self._snapshot_stack) <= 1:
            return None
        
        current = self._snapshot_stack.pop()
        self._redo_stack.append(current)
        
        previous = self._snapshot_stack[-1]
        
        if self._on_changed:
            self._on_changed()
        
        return self._deserialize(previous)
    
    def redo(self) -> Optional[Graph]:
        """やり直す"""
        if len(self._redo_stack) == 0:
            return None
        
        redo_snapshot = self._redo_stack.pop()
        self._snapshot_stack.append(redo_snapshot)
        
        if self._on_changed:
            self._on_changed()
        
        return self._deserialize(redo_snapshot)
    
    def _deserialize(self, snapshot: dict) -> Graph:
        """スナップショットからグラフを復元"""
        return self._serializer.deserialize(snapshot['graph_json'])
    
    def can_undo(self) -> bool:
        """Undo可能かどうか"""
        return len(self._snapshot_stack) > 1
    
    def can_redo(self) -> bool:
        """Redo可能かどうか"""
        return len(self._redo_stack) > 0
    
    def get_current_description(self) -> str:
        """現在のスナップショットの説明を取得"""
        if self._snapshot_stack:
            return self._snapshot_stack[-1].get('description', '')
        return ''
    
    def get_redo_description(self) -> str:
        """Redoするスナップショットの説明を取得"""
        if self._redo_stack:
            return self._redo_stack[-1].get('description', '')
        return ''
    
    @property
    def undo_count(self) -> int:
        return len(self._snapshot_stack) - 1
    
    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)
