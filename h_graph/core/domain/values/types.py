"""
Types: 列挙型定義

ポートタイプ、方向、ノードの役割などを定義する。
"""

from enum import Enum, auto


class PortDirection(Enum):
    """
    ポートの方向を表す列挙型
    
    Attributes:
        INPUT: 入力ポート
        OUTPUT: 出力ポート
        DUPLEX: 双方向ポート
    """
    INPUT = auto()
    OUTPUT = auto()
    DUPLEX = auto()


class PortType(Enum):
    """
    ポートの型を表す列挙型
    
    主に量子回路や論理回路での信号タイプを表現する。
    
    Attributes:
        QUBIT: 量子ビット
        CLASSICAL: 古典ビット
        BUS: バス（複数ビット）
        GENERIC: 汎用（型なし）
    """
    QUBIT = auto()
    CLASSICAL = auto()
    BUS = auto()
    GENERIC = auto()


class NodeRole(Enum):
    """
    ノードの役割を表す列挙型
    
    Attributes:
        PRIMITIVE: プリミティブノード（内部構造を持たない基本要素）
        COMPOSITE: 複合ノード（内部にグラフを持つコンテナ）
        TEMPLATE: テンプレート（再利用可能な雛形）
        INSTANCE: インスタンス（テンプレートから生成された実体）
        INTERFACE: インターフェースノード（親ノードのポートと内部を接続する境界要素）
    """
    PRIMITIVE = auto()
    COMPOSITE = auto()
    TEMPLATE = auto()
    INSTANCE = auto()
    INTERFACE = auto()


class EdgeType(Enum):
    """
    エッジの種類を表す列挙型
    
    Attributes:
        DATA: データフロー
        CONTROL: 制御フロー
        DEPENDENCY: 依存関係
    """
    DATA = auto()
    CONTROL = auto()
    DEPENDENCY = auto()


class ValidationLevel(Enum):
    """
    検証レベルを表す列挙型
    
    Attributes:
        STRICT: 厳密な検証（全制約をチェック）
        RELAXED: 緩い検証（基本制約のみチェック）
        NONE: 検証なし
    """
    STRICT = auto()
    RELAXED = auto()
    NONE = auto()
