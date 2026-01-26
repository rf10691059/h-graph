"""
定数定義モジュール
"""

from dataclasses import dataclass
from typing import Final


# ==================== UI定数 ====================

@dataclass(frozen=True)
class WindowConfig:
    """ウィンドウ設定"""
    TITLE: str = "H-Graph Editor - 階層型グラフ編集エンジン"
    MIN_WIDTH: int = 1400
    MIN_HEIGHT: int = 900


@dataclass(frozen=True)
class PanelConfig:
    """パネル設定"""
    DEFAULT_LEFT_WIDTH: int = 250
    DEFAULT_RIGHT_WIDTH: int = 250
    DEFAULT_BOTTOM_HEIGHT: int = 200
    DEFAULT_CANVAS_HEIGHT: int = 800
    DEFAULT_CENTER_WIDTH: int = 1000
    MIN_RESTORE_WIDTH: int = 200
    MIN_RESTORE_HEIGHT: int = 150


@dataclass(frozen=True)
class ValidationConfig:
    """検証設定"""
    TIMER_INTERVAL_MS: int = 2000


# ==================== スタイル定数 ====================

BREADCRUMB_STYLE: Final[str] = """
    QFrame {
        background-color: #2D2D2D;
        border-bottom: 1px solid #3D3D3D;
        padding: 4px;
    }
    QPushButton {
        background-color: transparent;
        border: none;
        color: #90CAF9;
        padding: 4px 8px;
        font-size: 12px;
    }
    QPushButton:hover {
        background-color: #3D3D3D;
        border-radius: 4px;
    }
    QLabel {
        color: #666;
        padding: 0 4px;
    }
"""

PANEL_TOGGLE_BUTTON_STYLE: Final[str] = """
    QPushButton {
        background-color: transparent;
        color: #FFFFFF;
        border: none;
        padding: 0px 8px;
        font-weight: bold;
    }
    QPushButton:checked {
        background-color: #444444;
    }
    QPushButton:hover {
        background-color: #3D3D3D;
    }
"""


# ==================== 履歴定数 ====================

ROOT_PATH_ID: Final[str] = "__ROOT__"


# ==================== デフォルトテンプレート ====================

from h_graph import PortDirection, NodeRole

DEFAULT_TEMPLATES = [
    ("入力ノード", NodeRole.PRIMITIVE, [("out", PortDirection.OUTPUT)]),
    ("出力ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT)]),
    ("処理ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT), ("out", PortDirection.OUTPUT)]),
    ("分岐ノード", NodeRole.PRIMITIVE, [("in", PortDirection.INPUT), ("out1", PortDirection.OUTPUT), ("out2", PortDirection.OUTPUT)]),
    ("合流ノード", NodeRole.PRIMITIVE, [("in1", PortDirection.INPUT), ("in2", PortDirection.INPUT), ("out", PortDirection.OUTPUT)]),
]
