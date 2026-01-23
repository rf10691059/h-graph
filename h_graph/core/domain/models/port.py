"""
Port: 入出力ポート定義

ポートは型（Type）、方向（Direction）、役割（Role）を持つ接続インターフェース。
外部との接続は、必ず境界に定義された「ポート」を通じて行う。
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from h_graph.core.domain.ids import Identity, SemanticHash, compute_hash
from h_graph.core.domain.models.base import GraphElement
from h_graph.core.domain.values.geometry import Point
from h_graph.core.domain.values.types import PortDirection, PortType

if TYPE_CHECKING:
    from h_graph.core.domain.models.edge import Edge
    from h_graph.core.domain.models.node import Node


class Port(GraphElement):
    """
    入出力ポート
    
    ノードの境界に配置され、エッジによる接続点となる。
    型（Type）、方向（Direction）、役割（Role）を持つ接続インターフェース。
    
    Attributes:
        name: ポート名
        port_type: ポートの型（Qubit, Classical, Bus等）
        direction: ポートの方向（Input/Output/Duplex）
        multiplicity: 多重度（接続可能なエッジ数）
        position: ノード境界上の相対位置
    """
    
    def __init__(
        self,
        name: str,
        port_type: PortType = PortType.GENERIC,
        direction: PortDirection = PortDirection.INPUT,
        multiplicity: int = 1,
        position: Optional[Point] = None,
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            name: ポート名
            port_type: ポートの型
            direction: ポートの方向
            multiplicity: 多重度
            position: ノード境界上の相対位置
            identity: Identity（省略時は自動生成）
            metadata: 追加のメタデータ
        """
        super().__init__(identity=identity, metadata=metadata)
        self._name = name
        self._port_type = port_type
        self._direction = direction
        self._multiplicity = multiplicity
        self._position = position or Point(0, 0)
        self._connected_edges: List[Edge] = []
        self._owner: Optional[Node] = None
    
    @property
    def name(self) -> str:
        """ポート名を取得"""
        return self._name
    
    @name.setter
    def name(self, value: str) -> None:
        """ポート名を設定"""
        self._name = value
        self._mark_dirty()
    
    @property
    def port_type(self) -> PortType:
        """ポートの型を取得"""
        return self._port_type
    
    @port_type.setter
    def port_type(self, value: PortType) -> None:
        """ポートの型を設定"""
        self._port_type = value
        self._mark_dirty()
    
    @property
    def direction(self) -> PortDirection:
        """ポートの方向を取得"""
        return self._direction
    
    @direction.setter
    def direction(self, value: PortDirection) -> None:
        """ポートの方向を設定"""
        self._direction = value
        self._mark_dirty()
    
    @property
    def multiplicity(self) -> int:
        """多重度を取得"""
        return self._multiplicity
    
    @multiplicity.setter
    def multiplicity(self, value: int) -> None:
        """多重度を設定"""
        self._multiplicity = max(1, value)
        self._mark_dirty()
    
    @property
    def position(self) -> Point:
        """位置を取得"""
        return self._position
    
    @position.setter
    def position(self, value: Point) -> None:
        """位置を設定（構造に影響しないためdirtyにしない）"""
        self._position = value
    
    @property
    def owner(self) -> Optional[Node]:
        """所有ノードを取得"""
        return self._owner
    
    @owner.setter
    def owner(self, value: Optional[Node]) -> None:
        """所有ノードを設定"""
        self._owner = value
    
    @name.setter
    def name(self, value: str) -> None:
        """ポート名を設定"""
        if self._name == value:
            return
            
        if self._owner is not None:
            # 名前重複チェック
            for p in self._owner.ports:
                if p is not self and p.name == value:
                    raise ValueError(f"Port with name '{value}' already exists in node '{self._owner.name}'.")
                    
        self._name = value
        self._mark_dirty()
    
    @property
    def connected_edges(self) -> List[Edge]:
        """接続されているエッジのリストを取得"""
        return list(self._connected_edges)
    
    @property
    def is_connected(self) -> bool:
        """接続されているかどうか"""
        return len(self._connected_edges) > 0
    
    @property
    def connection_count(self) -> int:
        """接続数を取得"""
        return len(self._connected_edges)
    
    def can_connect(self) -> bool:
        """追加の接続が可能かどうか"""
        return self.connection_count < self._multiplicity
    
    def add_edge(self, edge: Edge) -> bool:
        """
        エッジを追加
        
        Args:
            edge: 追加するエッジ
        
        Returns:
            追加に成功したかどうか
        """
        if not self.can_connect():
            return False
        if edge not in self._connected_edges:
            self._connected_edges.append(edge)
            self._mark_dirty()
        return True
    
    def remove_edge(self, edge: Edge) -> bool:
        """
        エッジを削除
        
        Args:
            edge: 削除するエッジ
        
        Returns:
            削除に成功したかどうか
        """
        if edge in self._connected_edges:
            self._connected_edges.remove(edge)
            self._mark_dirty()
            return True
        return False
    
    def disconnect_all(self) -> List[Edge]:
        """
        全てのエッジを切断
        
        Returns:
            切断されたエッジのリスト
        """
        edges = list(self._connected_edges)
        self._connected_edges.clear()
        if edges:
            self._mark_dirty()
        return edges
    
    def is_compatible_with(self, other: Port) -> bool:
        """
        他のポートと接続可能かどうかをチェック
        
        Args:
            other: 接続先のポート
        
        Returns:
            接続可能かどうか
        """
        # 同じノードのポート同士は接続不可
        if self._owner is not None and self._owner == other._owner:
            return False
        
        # 方向の互換性チェック
        if self._direction == PortDirection.INPUT and other._direction == PortDirection.INPUT:
            return False
        if self._direction == PortDirection.OUTPUT and other._direction == PortDirection.OUTPUT:
            return False
        
        # 型の互換性チェック（GENERICは全ての型と互換）
        if self._port_type != PortType.GENERIC and other._port_type != PortType.GENERIC:
            if self._port_type != other._port_type:
                return False
        
        return True
    
    def compute_hash_data(self) -> str:
        """ハッシュ計算用のデータ文字列を生成"""
        data = {
            "name": self._name,
            "type": self._port_type.name,
            "direction": self._direction.name,
            "multiplicity": self._multiplicity,
        }
        # キーでソートしてJSON化
        return json.dumps(data, sort_keys=True)
    
    def update_hash(self) -> SemanticHash:
        """ハッシュを再計算"""
        hash_data = self.compute_hash_data()
        new_hash = compute_hash(hash_data)
        self._identity = self._identity.with_updated_hash(new_hash)
        self._clear_dirty()
        return new_hash
    
    def clone(self) -> Port:
        """
        ポートの複製を作成
        
        Returns:
            複製されたポート
        """
        cloned = Port(
            name=self._name,
            port_type=self._port_type,
            direction=self._direction,
            multiplicity=self._multiplicity,
            position=self._position,
            identity=Identity.from_copy(self._identity),
            metadata=dict(self._metadata)
        )
        return cloned
    
    def __repr__(self) -> str:
        return f"Port(name='{self._name}', type={self._port_type.name}, dir={self._direction.name})"
