"""
Base: 抽象基底クラスとMixins

グラフ構造特有の「親が子を持ち、子が親を知る」双方向参照による
インポートエラーを防ぐため、TYPE_CHECKINGフラグと抽象基底クラスを活用する。
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional, Dict, Any, List
from dataclasses import dataclass, field

from h_graph.core.domain.ids import Identity, SemanticHash

if TYPE_CHECKING:
    from h_graph.core.domain.models.node import Node


class Identifiable(ABC):
    """
    Identity（3層ID体系）を持つ要素のインターフェース
    """
    
    @property
    @abstractmethod
    def identity(self) -> Identity:
        """Identityを取得"""
        pass
    
    @property
    def instance_id(self) -> str:
        """Instance IDを取得"""
        return self.identity.instance_id
    
    @property
    def source_id(self) -> str:
        """Source IDを取得"""
        return self.identity.source_id
    
    @property
    def semantic_hash(self) -> SemanticHash:
        """Semantic Hashを取得"""
        return self.identity.semantic_hash


class GraphElement(Identifiable, ABC):
    """
    全てのグラフ要素の基底クラス
    
    ノード、エッジ、ポートなど、グラフを構成する全ての要素が継承する。
    
    Attributes:
        _identity: 3層ID体系
        _parent: 親ノード（階層構造の場合）
        _metadata: 追加のメタデータ
    """
    
    def __init__(
        self,
        identity: Optional[Identity] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            identity: 3層ID体系（省略時は自動生成）
            metadata: 追加のメタデータ
        """
        self._identity = identity or Identity.create_new()
        self._parent: Optional[Node] = None
        self._metadata: Dict[str, Any] = metadata or {}
        self._dirty: bool = False  # ハッシュ再計算が必要かどうか
    
    @property
    def identity(self) -> Identity:
        """Identityを取得"""
        return self._identity
    
    @property
    def parent(self) -> Optional[Node]:
        """親ノードを取得"""
        return self._parent
    
    @parent.setter
    def parent(self, value: Optional[Node]) -> None:
        """親ノードを設定"""
        self._parent = value
        self._mark_dirty()
    
    @property
    def metadata(self) -> Dict[str, Any]:
        """メタデータを取得"""
        return self._metadata
    
    @property
    def is_dirty(self) -> bool:
        """ハッシュ再計算が必要かどうか"""
        return self._dirty
    
    def set_metadata(self, key: str, value: Any) -> None:
        """
        メタデータを設定
        
        Args:
            key: キー
            value: 値
        """
        self._metadata[key] = value
        self._mark_dirty()
    
    def get_metadata(self, key: str, default: Any = None) -> Any:
        """
        メタデータを取得
        
        Args:
            key: キー
            default: デフォルト値
        
        Returns:
            メタデータの値
        """
        return self._metadata.get(key, default)
    
    def _mark_dirty(self) -> None:
        """
        ダーティフラグを設定し、親に伝播
        
        変更が発生した瞬間、当該ノードからルートノードまでの
        パス上の全 Semantic Hash を再計算・更新する必要がある。
        """
        self._dirty = True
        if self._parent is not None:
            self._parent._mark_dirty()
    
    def _clear_dirty(self) -> None:
        """ダーティフラグをクリア"""
        self._dirty = False
    
    @abstractmethod
    def compute_hash_data(self) -> str:
        """
        ハッシュ計算用のデータ文字列を生成
        
        子クラスで実装し、構造を一意に表現する文字列を返す。
        辞書のキーでソートしてからハッシュ化することで、
        順序によるハッシュのブレを防ぐ。
        
        Returns:
            ハッシュ計算用の文字列
        """
        pass
    
    @abstractmethod
    def update_hash(self) -> SemanticHash:
        """
        構造変更時にハッシュを再計算する (Merkle Tree)
        
        Returns:
            計算されたSemantic Hash
        """
        pass
    
    def get_root(self) -> GraphElement:
        """
        ルート要素を取得
        
        Returns:
            親を持たない最上位の要素
        """
        if self._parent is None:
            return self
        return self._parent.get_root()
    
    def get_path_to_root(self) -> List[GraphElement]:
        """
        ルートまでのパスを取得
        
        Returns:
            自身からルートまでの要素リスト
        """
        path = [self]
        current = self._parent
        while current is not None:
            path.append(current)
            current = current._parent
        return path
    
    def __eq__(self, other: object) -> bool:
        """同一インスタンスかどうかの判定"""
        if not isinstance(other, GraphElement):
            return False
        return self._identity == other._identity
    
    def __hash__(self) -> int:
        """ハッシュ値（辞書のキーとして使用可能にする）"""
        return hash(self._identity.instance_id)
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self.instance_id[:8]}...)"
