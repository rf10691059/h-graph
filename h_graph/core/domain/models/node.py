"""
Node: ノード定義

ノードは内部にグラフを保持可能な「固定枠コンポーネント」。
ポート集合、内部グラフ、および3種のIDを持つコンテナ。
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Dict, Iterator, List, Optional

from h_graph.core.domain.ids import Identity, SemanticHash, compute_hash
from h_graph.core.domain.models.base import GraphElement
from h_graph.core.domain.models.port import Port
from h_graph.core.domain.values.geometry import Point, Rect, Size
from h_graph.core.domain.values.types import NodeRole, PortDirection

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph


class Node(GraphElement):
    """
    ノード（グラフ要素のコンテナ）
    
    内部にグラフを保持可能な「固定枠コンポーネント」。
    親ノードは子ノードの内部構造を直接参照しない（階層的カプセル化）。
    
    Attributes:
        name: ノード名
        role: ノードの役割
        ports: ポートのリスト
        inner_graph: 内部グラフ（複合ノードの場合）
        position: 親グラフ内での位置
        size: ノードのサイズ
    """
    
    def __init__(
        self,
        name: str = "",
        role: NodeRole = NodeRole.PRIMITIVE,
        position: Optional[Point] = None,
        size: Optional[Size] = None,
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            name: ノード名
            role: ノードの役割
            position: 親グラフ内での位置
            size: ノードのサイズ
            identity: Identity（省略時は自動生成）
            metadata: 追加のメタデータ
        """
        super().__init__(identity=identity, metadata=metadata)
        self._name = name
        self._role = role
        self._position = position or Point(0, 0)
        self._size = size or Size(100, 60)
        self._ports: List[Port] = []
        self._inner_graph: Optional[Graph] = None
        self._children: List[Node] = []
    
    @property
    def name(self) -> str:
        """ノード名を取得"""
        return self._name
    
    @name.setter
    def name(self, value: str) -> None:
        """ノード名を設定"""
        self._name = value
        self._mark_dirty()
    
    @property
    def role(self) -> NodeRole:
        """ノードの役割を取得"""
        return self._role
    
    @role.setter
    def role(self, value: NodeRole) -> None:
        """ノードの役割を設定"""
        self._role = value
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
    def size(self) -> Size:
        """サイズを取得"""
        return self._size
    
    @size.setter
    def size(self, value: Size) -> None:
        """サイズを設定（構造に影響しないためdirtyにしない）"""
        self._size = value
    
    @property
    def bounds(self) -> Rect:
        """バウンディングボックスを取得"""
        return Rect(origin=self._position, size=self._size)
    
    @property
    def ports(self) -> List[Port]:
        """ポートのリストを取得"""
        return list(self._ports)
    
    @property
    def input_ports(self) -> List[Port]:
        """入力ポートのリストを取得"""
        return [p for p in self._ports if p.direction == PortDirection.INPUT]
    
    @property
    def output_ports(self) -> List[Port]:
        """出力ポートのリストを取得"""
        return [p for p in self._ports if p.direction == PortDirection.OUTPUT]
    
    @property
    def inner_graph(self) -> Optional[Graph]:
        """内部グラフを取得"""
        return self._inner_graph
    
    @inner_graph.setter
    def inner_graph(self, value: Optional[Graph]) -> None:
        """内部グラフを設定"""
        self._inner_graph = value
        if value is not None:
            value._owner_node = self
            self._role = NodeRole.COMPOSITE
        self._mark_dirty()
    
    @property
    def children(self) -> List[Node]:
        """子ノードのリストを取得"""
        if self._inner_graph is not None:
            return self._inner_graph.nodes
        return list(self._children)
    
    @property
    def is_composite(self) -> bool:
        """複合ノードかどうか"""
        return self._role == NodeRole.COMPOSITE or self._inner_graph is not None
    
    @property
    def is_template(self) -> bool:
        """テンプレートかどうか"""
        return self._role == NodeRole.TEMPLATE
    
    # ==================== ポート操作 ====================
    
    def add_port(self, port: Port) -> None:
        """
        ポートを追加
        
        Args:
            port: 追加するポート
        Raises:
            ValueError: 同名のポートが既に存在する場合
        """
        if port not in self._ports:
            # 名前重複チェック
            if self.get_port(port.name) is not None:
                raise ValueError(f"Port with name '{port.name}' already exists in node '{self.name}'.")

            self._ports.append(port)
            port.owner = self
            self._mark_dirty()
    
    def move_port(self, port_name: str, direction: str) -> bool:
        """
        ポートの順序を入れ替え
        
        Args:
            port_name: 移動するポートの名前
            direction: 'up' または 'down'
        
        Returns:
            移動に成功したかどうか
        """
        # ポートのインデックスを取得
        idx = -1
        for i, p in enumerate(self._ports):
            if p.name == port_name:
                idx = i
                break
        
        if idx == -1:
            return False
        
        if direction == 'up' and idx > 0:
            self._ports[idx], self._ports[idx - 1] = self._ports[idx - 1], self._ports[idx]
            self._mark_dirty()
            return True
        elif direction == 'down' and idx < len(self._ports) - 1:
            self._ports[idx], self._ports[idx + 1] = self._ports[idx + 1], self._ports[idx]
            self._mark_dirty()
            return True
        
        return False

    def remove_port(self, port: Port) -> bool:
        """
        ポートを削除
        
        Args:
            port: 削除するポート
        
        Returns:
            削除に成功したかどうか
        """
        if port in self._ports:
            port.disconnect_all()
            self._ports.remove(port)
            port.owner = None
            self._mark_dirty()
            return True
        return False
    
    def get_port(self, name: str) -> Optional[Port]:
        """
        名前でポートを取得
        
        Args:
            name: ポート名
        
        Returns:
            ポート（見つからない場合はNone）
        """
        for port in self._ports:
            if port.name == name:
                return port
        return None
    
    def create_port(
        self,
        name: str,
        direction: PortDirection = PortDirection.INPUT,
        **kwargs
    ) -> Port:
        """
        新しいポートを作成して追加
        
        Args:
            name: ポート名
            direction: ポートの方向
            **kwargs: その他のポートパラメータ
        
        Returns:
            作成されたポート
        """
        port = Port(name=name, direction=direction, **kwargs)
        self.add_port(port)
        return port
    
    # ==================== 子ノード操作 ====================
    
    def add_child(self, node: Node) -> None:
        """
        子ノードを追加
        
        Args:
            node: 追加するノード
        """
        if self._inner_graph is not None:
            self._inner_graph.add_node(node)
        else:
            if node not in self._children:
                self._children.append(node)
                node._parent = self
        self._mark_dirty()
    
    def remove_child(self, node: Node) -> bool:
        """
        子ノードを削除
        
        Args:
            node: 削除するノード
        
        Returns:
            削除に成功したかどうか
        """
        if self._inner_graph is not None:
            return self._inner_graph.remove_node(node)
        
        if node in self._children:
            self._children.remove(node)
            node._parent = None
            self._mark_dirty()
            return True
        return False
    
    def get_child(self, name: str) -> Optional[Node]:
        """
        名前で子ノードを取得
        
        Args:
            name: ノード名
        
        Returns:
            ノード（見つからない場合はNone）
        """
        for child in self.children:
            if child.name == name:
                return child
        return None
    
    # ==================== 階層操作 ====================
    
    def get_ancestors(self) -> List[Node]:
        """
        祖先ノードのリストを取得（自身を含まない）
        
        Returns:
            親から順に並んだ祖先ノードのリスト
        """
        ancestors = []
        current = self._parent
        while current is not None:
            ancestors.append(current)
            current = current._parent
        return ancestors
    
    def get_descendants(self) -> Iterator[Node]:
        """
        子孫ノードを再帰的に取得
        
        Yields:
            子孫ノード
        """
        for child in self.children:
            yield child
            yield from child.get_descendants()
    
    def get_depth(self) -> int:
        """
        階層の深さを取得（ルートは0）
        
        Returns:
            深さ
        """
        depth = 0
        current = self._parent
        while current is not None:
            depth += 1
            current = current._parent
        return depth
    
    def contains_cycle(self, target: Node) -> bool:
        """
        循環参照をチェック
        
        Args:
            target: チェック対象のノード
        
        Returns:
            targetを子として追加すると循環が発生する場合はTrue
        """
        if target == self:
            return True
        for ancestor in self.get_ancestors():
            if ancestor == target:
                return True
        return False
    
    # ==================== ハッシュ計算 ====================
    
    def compute_hash_data(self) -> str:
        """ハッシュ計算用のデータ文字列を生成"""
        # ポートのハッシュを収集
        port_hashes = sorted([p.semantic_hash for p in self._ports])
        
        # 子ノードのハッシュを収集（内部グラフがある場合）
        child_hashes = []
        if self._inner_graph is not None:
            child_hashes = sorted([n.semantic_hash for n in self._inner_graph.nodes])
        
        data = {
            "name": self._name,
            "role": self._role.name,
            "ports": port_hashes,
            "children": child_hashes,
        }
        return json.dumps(data, sort_keys=True)
    
    def update_hash(self) -> SemanticHash:
        """ハッシュを再計算（Merkle Tree）"""
        # まず子要素のハッシュを更新
        for port in self._ports:
            if port.is_dirty:
                port.update_hash()
        
        if self._inner_graph is not None:
            self._inner_graph.update_hash()
        
        # 自身のハッシュを計算
        hash_data = self.compute_hash_data()
        new_hash = compute_hash(hash_data)
        self._identity = self._identity.with_updated_hash(new_hash)
        self._clear_dirty()
        return new_hash
    
    # ==================== 複製 ====================
    
    def clone(self, deep: bool = True) -> Node:
        """
        ノードの複製を作成
        
        Args:
            deep: 内部グラフも含めて深くコピーするか
        
        Returns:
            複製されたノード
        """
        cloned = Node(
            name=self._name,
            role=self._role,
            position=self._position,
            size=self._size,
            identity=Identity.from_copy(self._identity),
            metadata=dict(self._metadata)
        )
        
        # ポートを複製
        for port in self._ports:
            cloned.add_port(port.clone())
        
        # 内部グラフを複製（deepコピーの場合）
        if deep and self._inner_graph is not None:
            cloned.inner_graph = self._inner_graph.clone()
        
        return cloned
    
    def __repr__(self) -> str:
        return f"Node(name='{self._name}', role={self._role.name}, ports={len(self._ports)})"
