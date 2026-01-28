"""
Registry: テンプレート/コンポーネント ライブラリ管理

再利用可能なコンポーネントをテンプレートとして管理し、
インスタンス化やバージョン追跡を提供する。
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Optional, Any, Callable
from datetime import datetime

from h_graph.core.domain.ids import Identity
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.values.types import NodeRole

if TYPE_CHECKING:
    pass


@dataclass
class TemplateEntry:
    """テンプレートエントリ"""
    node: Node
    name: str
    category: str
    description: str
    version: str
    created_at: datetime
    updated_at: datetime
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def source_id(self) -> str:
        """テンプレートのSource ID"""
        return self.node.source_id
    
    @property
    def semantic_hash(self) -> str:
        """テンプレートのSemantic Hash"""
        return self.node.semantic_hash


class TemplateRegistry:
    """
    テンプレートレジストリ
    
    再利用可能なコンポーネント（テンプレート）を管理する。
    """
    
    def __init__(self):
        self._templates: Dict[str, TemplateEntry] = {}  # source_id -> entry
        self._by_name: Dict[str, str] = {}  # name -> source_id
        self._by_category: Dict[str, List[str]] = {}  # category -> [source_ids]
        self._on_change_callbacks: List[Callable[[str, str], None]] = []  # (action, source_id)
    
    @property
    def count(self) -> int:
        """登録されているテンプレート数"""
        return len(self._templates)
    
    @property
    def categories(self) -> List[str]:
        """カテゴリのリスト"""
        return list(self._by_category.keys())
    
    def register(
        self,
        node: Node,
        name: str,
        category: str = "Default",
        description: str = "",
        version: str = "1.0.0",
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> TemplateEntry:
        """
        テンプレートを登録
        
        Args:
            node: テンプレートとするノード
            name: テンプレート名
            category: カテゴリ
            description: 説明
            version: バージョン
            tags: タグ
            metadata: 追加メタデータ
        
        Returns:
            作成されたテンプレートエントリ
        """
        # ノードをテンプレートとしてマーク
        node.role = NodeRole.TEMPLATE
        
        now = datetime.now()
        entry = TemplateEntry(
            node=node,
            name=name,
            category=category,
            description=description,
            version=version,
            created_at=now,
            updated_at=now,
            tags=tags or [],
            metadata=metadata or {}
        )
        
        source_id = node.source_id
        self._templates[source_id] = entry
        self._by_name[name] = source_id
        
        if category not in self._by_category:
            self._by_category[category] = []
        self._by_category[category].append(source_id)
        
        self._notify_change("register", source_id)
        
        return entry
    
    def unregister(self, source_id: str) -> bool:
        """
        テンプレートを登録解除
        
        Args:
            source_id: テンプレートのSource ID
        
        Returns:
            登録解除に成功したかどうか
        """
        if source_id not in self._templates:
            return False
        
        entry = self._templates[source_id]
        
        # インデックスから削除
        if entry.name in self._by_name:
            del self._by_name[entry.name]
        
        if entry.category in self._by_category:
            self._by_category[entry.category].remove(source_id)
            if not self._by_category[entry.category]:
                del self._by_category[entry.category]
        
        del self._templates[source_id]
        
        self._notify_change("unregister", source_id)
        
        return True
    
    def rename(self, source_id: str, new_name: str) -> bool:
        """
        テンプレートの名前を変更
        
        Args:
            source_id: テンプレートのSource ID
            new_name: 新しい名前
        
        Returns:
            変更に成功したかどうか
        """
        if source_id not in self._templates:
            return False
        
        # 同名のテンプレートが既に存在する場合は失敗
        if new_name in self._by_name and self._by_name[new_name] != source_id:
            return False
        
        entry = self._templates[source_id]
        old_name = entry.name
        
        # 名前インデックスを更新
        if old_name in self._by_name:
            del self._by_name[old_name]
        self._by_name[new_name] = source_id
        
        # エントリの名前を更新
        entry.name = new_name
        entry.updated_at = datetime.now()
        
        self._notify_change("rename", source_id)
        
        return True

    def get(self, source_id: str) -> Optional[TemplateEntry]:
        """
        Source IDでテンプレートを取得
        
        Args:
            source_id: テンプレートのSource ID
        
        Returns:
            テンプレートエントリ（見つからない場合はNone）
        """
        return self._templates.get(source_id)
    
    def get_by_name(self, name: str) -> Optional[TemplateEntry]:
        """
        名前でテンプレートを取得
        
        Args:
            name: テンプレート名
        
        Returns:
            テンプレートエントリ（見つからない場合はNone）
        """
        source_id = self._by_name.get(name)
        if source_id:
            return self._templates.get(source_id)
        return None
    
    def list_by_category(self, category: str) -> List[TemplateEntry]:
        """
        カテゴリでテンプレートを取得
        
        Args:
            category: カテゴリ名
        
        Returns:
            テンプレートエントリのリスト
        """
        source_ids = self._by_category.get(category, [])
        return [self._templates[sid] for sid in source_ids if sid in self._templates]
    
    def list_all(self) -> List[TemplateEntry]:
        """
        全てのテンプレートを取得
        
        Returns:
            テンプレートエントリのリスト
        """
        return list(self._templates.values())
    
    def search(
        self,
        query: str = "",
        category: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> List[TemplateEntry]:
        """
        テンプレートを検索
        
        Args:
            query: 検索クエリ（名前または説明に含まれる文字列）
            category: カテゴリフィルタ
            tags: タグフィルタ（全て含むものを検索）
        
        Returns:
            マッチするテンプレートエントリのリスト
        """
        results = []
        
        for entry in self._templates.values():
            # カテゴリフィルタ
            if category and entry.category != category:
                continue
            
            # タグフィルタ
            if tags and not all(tag in entry.tags for tag in tags):
                continue
            
            # クエリフィルタ
            if query:
                query_lower = query.lower()
                if (query_lower not in entry.name.lower() and
                    query_lower not in entry.description.lower()):
                    continue
            
            results.append(entry)
        
        return results
    
    def instantiate(self, source_id: str) -> Optional[Node]:
        """
        テンプレートからインスタンスを作成
        
        Args:
            source_id: テンプレートのSource ID
        
        Returns:
            作成されたノード（テンプレートが見つからない場合はNone）
        """
        entry = self._templates.get(source_id)
        if entry is None:
            return None
        
        # テンプレートを複製
        instance = entry.node.clone()
        
        # Identityを更新（テンプレートからのインスタンス化）
        instance._identity = Identity.from_template(
            template_source_id=entry.node.identity.source_id,
            template_hash=entry.node.identity.semantic_hash
        )
        
        # 役割をインスタンスに変更
        instance.role = NodeRole.INSTANCE
        
        return instance
    
    def update_template(
        self,
        source_id: str,
        new_node: Optional[Node] = None,
        **kwargs
    ) -> bool:
        """
        テンプレートを更新
        
        Args:
            source_id: テンプレートのSource ID
            new_node: 新しいノード（省略時は属性のみ更新）
            **kwargs: 更新する属性
        
        Returns:
            更新に成功したかどうか
        """
        entry = self._templates.get(source_id)
        if entry is None:
            return False
        
        # ノードを更新
        if new_node is not None:
            entry.node = new_node
            new_node.role = NodeRole.TEMPLATE
        
        # 属性を更新
        for key, value in kwargs.items():
            if hasattr(entry, key):
                setattr(entry, key, value)
        
        entry.updated_at = datetime.now()
        
        self._notify_change("update", source_id)
        
        return True
    
    def on_change(self, callback: Callable[[str, str], None]) -> None:
        """
        変更通知コールバックを登録
        
        Args:
            callback: コールバック関数 (action, source_id)
        """
        self._on_change_callbacks.append(callback)
    
    def _notify_change(self, action: str, source_id: str) -> None:
        """変更を通知"""
        for callback in self._on_change_callbacks:
            try:
                callback(action, source_id)
            except Exception:
                pass
    
    def clear(self) -> None:
        """レジストリをクリア"""
        self._templates.clear()
        self._by_name.clear()
        self._by_category.clear()
        self._notify_change("clear", "")
    
    def export_catalog(self) -> Dict[str, Any]:
        """
        テンプレートカタログをエクスポート
        
        Returns:
            カタログデータ
        """
        return {
            "version": "1.0",
            "exported_at": datetime.now().isoformat(),
            "templates": [
                {
                    "source_id": entry.source_id,
                    "name": entry.name,
                    "category": entry.category,
                    "description": entry.description,
                    "version": entry.version,
                    "tags": entry.tags,
                    "semantic_hash": entry.semantic_hash,
                    "created_at": entry.created_at.isoformat(),
                    "updated_at": entry.updated_at.isoformat(),
                }
                for entry in self._templates.values()
            ]
        }
