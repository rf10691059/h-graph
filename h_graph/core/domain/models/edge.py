"""
Edge: エッジ（接続）定義

同一階層内でポート同士を接続する有向リンク。
階層を跨ぐ直接エッジ（Jump Edge）は禁止。
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Dict, Optional

from h_graph.core.domain.ids import Identity, SemanticHash, compute_hash
from h_graph.core.domain.models.base import GraphElement
from h_graph.core.domain.values.types import EdgeType

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.port import Port


class Edge(GraphElement):
    """
    エッジ（接続）
    
    同一階層内でポート同士を接続する有向リンク。
    メタデータとして遅延（Delay）、重み（Weight）、位相（Phase）、
    クロック領域（Clock Domain）などを持つことができる。
    
    Attributes:
        source_port: 接続元ポート
        target_port: 接続先ポート
        edge_type: エッジの種類
        weight: 重み
        delay: 遅延
        phase: 位相
        clock_domain: クロック領域
    """
    
    def __init__(
        self,
        source_port: Port,
        target_port: Port,
        edge_type: EdgeType = EdgeType.DATA,
        weight: float = 1.0,
        delay: float = 0.0,
        phase: float = 0.0,
        clock_domain: Optional[str] = None,
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            source_port: 接続元ポート
            target_port: 接続先ポート
            edge_type: エッジの種類
            weight: 重み
            delay: 遅延
            phase: 位相
            clock_domain: クロック領域
            identity: Identity（省略時は自動生成）
            metadata: 追加のメタデータ
        """
        super().__init__(identity=identity, metadata=metadata)
        self._source_port = source_port
        self._target_port = target_port
        self._edge_type = edge_type
        self._weight = weight
        self._delay = delay
        self._phase = phase
        self._clock_domain = clock_domain
        self._owner_graph: Optional[Graph] = None
        
        # ポートにエッジを登録
        self._source_port.add_edge(self)
        self._target_port.add_edge(self)
    
    @property
    def source_port(self) -> Port:
        """接続元ポートを取得"""
        return self._source_port
    
    @property
    def target_port(self) -> Port:
        """接続先ポートを取得"""
        return self._target_port
    
    @property
    def edge_type(self) -> EdgeType:
        """エッジの種類を取得"""
        return self._edge_type
    
    @edge_type.setter
    def edge_type(self, value: EdgeType) -> None:
        """エッジの種類を設定"""
        self._edge_type = value
        self._mark_dirty()
    
    @property
    def weight(self) -> float:
        """重みを取得"""
        return self._weight
    
    @weight.setter
    def weight(self, value: float) -> None:
        """重みを設定"""
        self._weight = value
        self._mark_dirty()
    
    @property
    def delay(self) -> float:
        """遅延を取得"""
        return self._delay
    
    @delay.setter
    def delay(self, value: float) -> None:
        """遅延を設定"""
        self._delay = value
        self._mark_dirty()
    
    @property
    def phase(self) -> float:
        """位相を取得"""
        return self._phase
    
    @phase.setter
    def phase(self, value: float) -> None:
        """位相を設定"""
        self._phase = value
        self._mark_dirty()
    
    @property
    def clock_domain(self) -> Optional[str]:
        """クロック領域を取得"""
        return self._clock_domain
    
    @clock_domain.setter
    def clock_domain(self, value: Optional[str]) -> None:
        """クロック領域を設定"""
        self._clock_domain = value
        self._mark_dirty()
    
    @property
    def owner_graph(self) -> Optional[Graph]:
        """所属グラフを取得"""
        return self._owner_graph
    
    @owner_graph.setter
    def owner_graph(self, value: Optional[Graph]) -> None:
        """所属グラフを設定"""
        self._owner_graph = value
    
    def disconnect(self) -> None:
        """
        エッジを切断（両端のポートから削除）
        """
        self._source_port.remove_edge(self)
        self._target_port.remove_edge(self)
        if self._owner_graph is not None:
            self._owner_graph.remove_edge(self)
    
    def reconnect(self, new_source: Optional[Port] = None, new_target: Optional[Port] = None) -> bool:
        """
        エッジを再接続
        
        Args:
            new_source: 新しい接続元ポート（省略時は変更なし）
            new_target: 新しい接続先ポート（省略時は変更なし）
        
        Returns:
            再接続に成功したかどうか
        """
        if new_source is not None:
            self._source_port.remove_edge(self)
            if not new_source.add_edge(self):
                self._source_port.add_edge(self)  # ロールバック
                return False
            self._source_port = new_source
        
        if new_target is not None:
            self._target_port.remove_edge(self)
            if not new_target.add_edge(self):
                self._target_port.add_edge(self)  # ロールバック
                return False
            self._target_port = new_target
        
        self._mark_dirty()
        return True
    
    def is_valid(self) -> bool:
        """
        エッジが有効かどうかをチェック
        
        Returns:
            両端のポートが互換性を持ち、同一階層にあればTrue
        """
        if not self._source_port.is_compatible_with(self._target_port):
            return False
        
        # 同一階層チェック（両方のポートの所有ノードが同じグラフ内にあるか）
        source_owner = self._source_port.owner
        target_owner = self._target_port.owner
        
        if source_owner is None or target_owner is None:
            return True  # 所有者が不明な場合は許容
        
        # 同じ親を持つかチェック
        return source_owner.parent == target_owner.parent
    
    def compute_hash_data(self) -> str:
        """ハッシュ計算用のデータ文字列を生成"""
        data = {
            "source": self._source_port.instance_id,
            "target": self._target_port.instance_id,
            "type": self._edge_type.name,
            "weight": self._weight,
            "delay": self._delay,
            "phase": self._phase,
            "clock_domain": self._clock_domain or "",
        }
        return json.dumps(data, sort_keys=True)
    
    def update_hash(self) -> SemanticHash:
        """ハッシュを再計算"""
        hash_data = self.compute_hash_data()
        new_hash = compute_hash(hash_data)
        self._identity = self._identity.with_updated_hash(new_hash)
        self._clear_dirty()
        return new_hash
    
    def clone(self, new_source: Port, new_target: Port) -> Edge:
        """
        エッジの複製を作成
        
        Args:
            new_source: 新しい接続元ポート
            new_target: 新しい接続先ポート
        
        Returns:
            複製されたエッジ
        """
        return Edge(
            source_port=new_source,
            target_port=new_target,
            edge_type=self._edge_type,
            weight=self._weight,
            delay=self._delay,
            phase=self._phase,
            clock_domain=self._clock_domain,
            identity=Identity.from_copy(self._identity),
            metadata=dict(self._metadata)
        )
    
    def __repr__(self) -> str:
        src = self._source_port.name if self._source_port else "?"
        tgt = self._target_port.name if self._target_port else "?"
        return f"Edge({src} -> {tgt}, type={self._edge_type.name})"
