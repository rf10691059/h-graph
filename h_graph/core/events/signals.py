"""
Signals: 変更通知システム

Observer Patternを用いて、グラフの変更をUIや他のコンポーネントに通知する。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable, List, Any, Optional, Dict
from enum import Enum, auto
from weakref import WeakMethod, ref
import threading

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node
    from h_graph.core.domain.models.edge import Edge


class GraphEventType(Enum):
    """グラフイベントの種類"""
    # ノード関連
    NODE_ADDED = auto()
    NODE_REMOVED = auto()
    NODE_MODIFIED = auto()
    NODE_MOVED = auto()
    
    # エッジ関連
    EDGE_ADDED = auto()
    EDGE_REMOVED = auto()
    EDGE_MODIFIED = auto()
    
    # ポート関連
    PORT_ADDED = auto()
    PORT_REMOVED = auto()
    PORT_CONNECTED = auto()
    PORT_DISCONNECTED = auto()
    
    # 構造関連
    GRAPH_CLEARED = auto()
    NODES_GROUPED = auto()
    NODE_UNGROUPED = auto()
    
    # ハッシュ関連
    HASH_UPDATED = auto()
    
    # 選択関連
    SELECTION_CHANGED = auto()


@dataclass
class GraphEvent:
    """グラフイベント"""
    event_type: GraphEventType
    source: Any  # イベントの発生源
    data: Optional[Dict[str, Any]] = None
    
    @property
    def is_structural(self) -> bool:
        """構造的な変更かどうか"""
        return self.event_type in {
            GraphEventType.NODE_ADDED,
            GraphEventType.NODE_REMOVED,
            GraphEventType.EDGE_ADDED,
            GraphEventType.EDGE_REMOVED,
            GraphEventType.NODES_GROUPED,
            GraphEventType.NODE_UNGROUPED,
            GraphEventType.GRAPH_CLEARED,
        }


class Signal:
    """
    シグナル（イベント通知機構）
    
    Observerパターンを実装し、イベントの発行と購読を管理する。
    スレッドセーフな実装。
    
    Usage:
        signal = Signal()
        signal.connect(my_handler)
        signal.emit(some_data)
    """
    
    def __init__(self):
        self._handlers: List[Callable] = []
        self._lock = threading.Lock()
    
    def connect(self, handler: Callable) -> None:
        """
        ハンドラを接続
        
        Args:
            handler: イベントを受け取るコールバック関数
        """
        with self._lock:
            if handler not in self._handlers:
                self._handlers.append(handler)
    
    def disconnect(self, handler: Callable) -> bool:
        """
        ハンドラを切断
        
        Args:
            handler: 切断するコールバック関数
        
        Returns:
            切断に成功したかどうか
        """
        with self._lock:
            if handler in self._handlers:
                self._handlers.remove(handler)
                return True
            return False
    
    def disconnect_all(self) -> None:
        """全てのハンドラを切断"""
        with self._lock:
            self._handlers.clear()
    
    def emit(self, *args, **kwargs) -> None:
        """
        イベントを発行
        
        Args:
            *args: ハンドラに渡す位置引数
            **kwargs: ハンドラに渡すキーワード引数
        """
        with self._lock:
            handlers = list(self._handlers)
        
        for handler in handlers:
            try:
                handler(*args, **kwargs)
            except Exception as e:
                # ハンドラでのエラーは握りつぶさない
                print(f"Error in signal handler: {e}")
    
    @property
    def handler_count(self) -> int:
        """接続されているハンドラの数"""
        with self._lock:
            return len(self._handlers)


class GraphEventEmitter:
    """
    グラフイベント発行器
    
    グラフの変更を監視し、適切なイベントを発行する。
    """
    
    def __init__(self):
        self._signals: Dict[GraphEventType, Signal] = {
            event_type: Signal() for event_type in GraphEventType
        }
        self._global_signal = Signal()  # 全てのイベントを受け取る
    
    def on(self, event_type: GraphEventType, handler: Callable) -> None:
        """
        特定のイベントタイプにハンドラを接続
        
        Args:
            event_type: イベントタイプ
            handler: ハンドラ関数
        """
        self._signals[event_type].connect(handler)
    
    def on_any(self, handler: Callable) -> None:
        """
        全てのイベントにハンドラを接続
        
        Args:
            handler: ハンドラ関数
        """
        self._global_signal.connect(handler)
    
    def off(self, event_type: GraphEventType, handler: Callable) -> bool:
        """
        ハンドラを切断
        
        Args:
            event_type: イベントタイプ
            handler: ハンドラ関数
        
        Returns:
            切断に成功したかどうか
        """
        return self._signals[event_type].disconnect(handler)
    
    def emit(self, event: GraphEvent) -> None:
        """
        イベントを発行
        
        Args:
            event: 発行するイベント
        """
        # 特定のイベントタイプのハンドラに通知
        self._signals[event.event_type].emit(event)
        
        # グローバルハンドラに通知
        self._global_signal.emit(event)
    
    def emit_node_added(self, node: Node) -> None:
        """ノード追加イベントを発行"""
        self.emit(GraphEvent(
            event_type=GraphEventType.NODE_ADDED,
            source=node,
            data={"node_id": node.instance_id}
        ))
    
    def emit_node_removed(self, node: Node) -> None:
        """ノード削除イベントを発行"""
        self.emit(GraphEvent(
            event_type=GraphEventType.NODE_REMOVED,
            source=node,
            data={"node_id": node.instance_id}
        ))
    
    def emit_edge_added(self, edge: Edge) -> None:
        """エッジ追加イベントを発行"""
        self.emit(GraphEvent(
            event_type=GraphEventType.EDGE_ADDED,
            source=edge,
            data={"edge_id": edge.instance_id}
        ))
    
    def emit_edge_removed(self, edge: Edge) -> None:
        """エッジ削除イベントを発行"""
        self.emit(GraphEvent(
            event_type=GraphEventType.EDGE_REMOVED,
            source=edge,
            data={"edge_id": edge.instance_id}
        ))
    
    def emit_hash_updated(self, source: Any, old_hash: str, new_hash: str) -> None:
        """ハッシュ更新イベントを発行"""
        self.emit(GraphEvent(
            event_type=GraphEventType.HASH_UPDATED,
            source=source,
            data={"old_hash": old_hash, "new_hash": new_hash}
        ))
