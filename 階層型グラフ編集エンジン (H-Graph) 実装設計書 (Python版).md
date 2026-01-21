階層型グラフ編集エンジン (H-Graph) 実装設計書 (Python版)
Version: 1.0 (Draft) Language: Python 3.10+ Framework Focus: Computational Science & Backend Logic

1. アーキテクチャ選定理由と方針
1.1 技術スタックの転換
Webフロントエンド指向（TypeScript/React）の構成から、計算科学・バックエンドロジック重視の構成へシフトする 。


言語特性の活用: Pythonの強みである「データ構造の表現力」と「数値計算ライブラリとの親和性」を最大限に活かす 。


堅牢性: 厳密な型ヒント（Type Hints）を用いた堅牢な設計を採用する 。

1.2 GUI/Core分離原則
Core層（ドメインロジック）の純粋性を最優先し、以下のどちらのユースケースにも対応可能な疎結合設計とする 。

Desktop App: PySide6 (Qt for Python) を用いた、量子計測器制御画面や学術用途向けの実装。

Web API: 将来的なWeb化を見据え、FastAPI等でロジックをAPI化できる構成。

2. モジュール構成 (Directory Structure)
「数理的な仕様」と「物理的な制約」を両立させるための推奨パッケージ構成 。
+1

Plaintext

h_graph/                         # パッケージルート
├── __init__.py
├── core/                        # [Domain Layer] 純粋な数理モデルとロジック [cite: 6]
│   ├── __init__.py
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── ids.py               # Identity (InstanceID, SourceID, SemanticHash) の定義 [cite: 6]
│   │   ├── models/              # Entity定義 [cite: 7]
│   │   │   ├── __init__.py
│   │   │   ├── base.py          # ABC (Abstract Base Classes), Mixins [cite: 7]
│   │   │   ├── node.py          # 階層構造、コンテナロジック [cite: 7]
│   │   │   ├── edge.py          # 接続管理 [cite: 7]
│   │   │   ├── port.py          # 入出力ポート定義 [cite: 8]
│   │   │   └── graph.py         # ルートアグリゲート [cite: 8]
│   │   └── values/              # Value Objects (不変オブジェクト) [cite: 8]
│   │       ├── geometry.py      # 座標、サイズ (dataclass) [cite: 8]
│   │       └── types.py         # Enum (PortType, NodeRole) [cite: 8]
│   ├── services/                # Domain Services [cite: 9]
│   │   ├── __init__.py
│   │   ├── merkle.py            # ハッシュ計算ロジック (hashlib活用) [cite: 9]
│   │   ├── validation.py        # 構造整合性チェック、ループ検知 [cite: 9]
│   │   └── isomorphism.py       # 同型性判定アルゴリズム [cite: 9]
│   └── events/                  # Observer Pattern [cite: 9]
│       └── signals.py           # 変更通知 (PyQtのSignalまたは独自実装) [cite: 10]
├── application/                 # [Application Layer] ユースケース制御 [cite: 10]
│   ├── __init__.py
│   ├── commands/                # Command Pattern (Undo/Redoの実体) [cite: 10]
│   │   ├── __init__.py
│   │   ├── base.py              # Command基底クラス [cite: 11]
│   │   ├── node_ops.py          # Add, Remove, Encapsulate [cite: 11]
│   │   └── conn_ops.py          # Connect, Disconnect [cite: 11]
│   ├── history.py               # UndoStack, Lineage管理 [cite: 11]
│   └── registry.py              # Template/Component ライブラリ管理 [cite: 11]
├── infrastructure/              # [Infrastructure Layer] 入出力・変換 [cite: 12]
│   ├── __init__.py
│   ├── persistence/
│   │   └── json_serializer.py   # Pydantic等を用いたシリアライズ [cite: 12]
│   ├── adapters/
│   │   ├── networkx_adapter.py  # NetworkXグラフへの変換 (解析用) [cite: 12]
│   │   └── qiskit_adapter.py    # 量子回路へのコンパイル/エクスポート [cite: 12]
│   └── diffing/
│       └── structural_diff.py   # ハッシュ不一致時の詳細差分検出 [cite: 12]
└── ui/                          # [Presentation Layer] (例: PySide6) [cite: 12]
    ├── __init__.py
    ├── main_window.py           [cite: 13]
    ├── canvas/                  [cite: 13]
    │   ├── scene.py             # QGraphicsScene継承 [cite: 13]
    │   └── items.py             # QGraphicsItem継承 (NodeItem, EdgeItem) [cite: 13]
    └── widgets/                 # プロパティエディタ、ツールバー [cite: 13]
3. 実装詳細要件
3.1 ID体系と型定義 (Type Safety)
TypeScriptのInterfaceの代わりに、dataclasses または NamedTuple を採用し、メモリ効率と不変性を確保する 。


実装方針: core/domain/ids.py 


型定義: 型の取り違えを防ぐため NewType を使用 。


不変性: frozen=True なデータクラスとして実装 。

Python

from dataclasses import dataclass
from typing import NewType
import hashlib

# 型の取り違えを防ぐためのNewType
InstanceID = NewType('InstanceID', str)
SourceID = NewType('SourceID', str)
SemanticHash = NewType('SemanticHash', str)

@dataclass(frozen=True)
class Identity:
    """
    3層ID体系を表現するValue Object。
    frozen=Trueにより、一度生成したら変更できない(不変)ことを保証する。
    """
    instance_id: InstanceID
    source_id: SourceID
    semantic_hash: SemanticHash

    def __eq__(self, other):
        # 同値性判定は semantic_hash のみで行うか、完全一致で行うか
        # 仕様に応じてオーバーライド可能
        if not isinstance(other, Identity):
            return False
        return self.instance_id == other.instance_id


3.2 循環参照の回避と抽象化
グラフ構造特有の「親が子を持ち、子が親を知る」双方向参照によるインポートエラーを防ぐ 。


実装方針: core/domain/models/base.py 


テクニック: TYPE_CHECKING フラグと抽象基底クラス（ABC）を活用 。

Python

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .node import Node   # 実行時にはインポートされない

class GraphElement(ABC):
    """全てのグラフ要素の基底クラス"""
    
    def __init__(self, identity: 'Identity'):
        self._identity = identity
        self._parent: Optional['Node'] = None

    @property
    def semantic_hash(self) -> str:
        return self._identity.semantic_hash

    @abstractmethod
    def update_hash(self) -> None:
        """構造変更時にハッシュを再計算する (Merkle Tree)"""
        pass


3.3 変更検知とハッシュ伝播 (Merkle Tree)

実装方針: core/services/merkle.py 


ロジック: Pythonの hashlib を使用し、決定論的なハッシュ計算を行う 。


注意点: 辞書（Dictionary）の順序によるハッシュのブレを防ぐため、キーでソートしてからハッシュ化する処理を実装する 。

3.4 解析用ライブラリとの連携
Python採用の最大のメリットである、外部ライブラリとの連携を infrastructure/adapters で実現する 。


NetworkX連携: モデルを nx.DiGraph 等に変換し、最短経路探索、中心性解析、フロー計算などのアルゴリズムを適用可能にする 。


量子計算連携: メモリ内でのデータ変換により、QiskitやCirqへの高速なエクスポートを実現する 。