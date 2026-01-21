"""
Identity System: 3層ID体系の定義

- Instance ID: ランタイム上でユニークな個体識別子
- Source ID: 系譜情報（複製元やテンプレートへの参照）
- Semantic Hash: 内部構造から決定論的に生成されるハッシュ値
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import NewType, Optional
import uuid
import hashlib

# 型の取り違えを防ぐためのNewType
InstanceID = NewType('InstanceID', str)
SourceID = NewType('SourceID', str)
SemanticHash = NewType('SemanticHash', str)


def generate_instance_id() -> InstanceID:
    """新規InstanceIDを生成"""
    return InstanceID(str(uuid.uuid4()))


def generate_source_id() -> SourceID:
    """新規SourceIDを生成"""
    return SourceID(str(uuid.uuid4()))


def compute_hash(data: str) -> SemanticHash:
    """文字列からSemantic Hashを計算"""
    return SemanticHash(hashlib.sha256(data.encode('utf-8')).hexdigest()[:16])


@dataclass(frozen=True)
class Identity:
    """
    3層ID体系を表現するValue Object。
    
    frozen=Trueにより、一度生成したら変更できない(不変)ことを保証する。
    
    Attributes:
        instance_id: ランタイム上でユニークな個体識別子
        source_id: 系譜情報（どこから来たか）
        semantic_hash: 構造ハッシュ（内部構造の指紋）
    """
    instance_id: InstanceID
    source_id: SourceID
    semantic_hash: SemanticHash = field(default_factory=lambda: SemanticHash(""))
    
    @classmethod
    def create_new(cls, initial_hash: str = "") -> Identity:
        """
        新規Identityを生成
        
        Args:
            initial_hash: 初期ハッシュ値（省略時は空文字列）
        
        Returns:
            新しいIdentityインスタンス
        """
        return cls(
            instance_id=generate_instance_id(),
            source_id=generate_source_id(),
            semantic_hash=compute_hash(initial_hash) if initial_hash else SemanticHash("")
        )
    
    @classmethod
    def from_template(cls, template_source_id: SourceID, template_hash: SemanticHash) -> Identity:
        """
        テンプレートからインスタンスを生成
        
        Args:
            template_source_id: テンプレートのSourceID
            template_hash: テンプレートのSemantic Hash
        
        Returns:
            テンプレートを継承した新しいIdentity
        """
        return cls(
            instance_id=generate_instance_id(),
            source_id=template_source_id,
            semantic_hash=template_hash
        )
    
    @classmethod
    def from_copy(cls, original: Identity) -> Identity:
        """
        コピー（Deep Copy）時のIdentity生成
        
        Instance IDは新規発行、Source IDは元のものを継承（兄弟関係を維持）
        
        Args:
            original: コピー元のIdentity
        
        Returns:
            コピーされた新しいIdentity
        """
        return cls(
            instance_id=generate_instance_id(),
            source_id=original.source_id,  # 兄弟関係を維持
            semantic_hash=original.semantic_hash
        )
    
    def with_updated_hash(self, new_hash: SemanticHash) -> Identity:
        """
        ハッシュを更新した新しいIdentityを返す
        
        frozen=Trueのため、既存インスタンスは変更せず新規作成する
        
        Args:
            new_hash: 新しいSemantic Hash
        
        Returns:
            ハッシュが更新された新しいIdentity
        """
        return Identity(
            instance_id=self.instance_id,
            source_id=self.source_id,
            semantic_hash=new_hash
        )
    
    def is_structurally_equal(self, other: Identity) -> bool:
        """
        構造的同一性の判定（O(1)でのグラフ同型性判定）
        
        Args:
            other: 比較対象のIdentity
        
        Returns:
            Semantic Hashが一致すればTrue
        """
        return self.semantic_hash == other.semantic_hash
    
    def is_same_lineage(self, other: Identity) -> bool:
        """
        同一系譜かどうかの判定
        
        Args:
            other: 比較対象のIdentity
        
        Returns:
            Source IDが一致すればTrue
        """
        return self.source_id == other.source_id
    
    def __eq__(self, other: object) -> bool:
        """同一インスタンスかどうかの判定"""
        if not isinstance(other, Identity):
            return False
        return self.instance_id == other.instance_id
    
    def __hash__(self) -> int:
        """ハッシュ値（辞書のキーとして使用可能にする）"""
        return hash(self.instance_id)
