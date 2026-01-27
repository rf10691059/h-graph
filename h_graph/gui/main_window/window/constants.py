"""
定数定義モジュール
"""

from dataclasses import dataclass
from typing import Final
from pathlib import Path
import os


# ==================== プロジェクト設定 ====================

@dataclass(frozen=True)
class ProjectConfig:
    """プロジェクト設定"""
    # プロジェクトフォルダの絶対パス（グラフGUIフォルダの下に配置）
    # 現在のファイルから相対パスで「グラフGUI」フォルダを特定
    @staticmethod
    def get_projects_dir() -> Path:
        """プロジェクトディレクトリの絶対パスを取得"""
        # このファイルのパスから3階層上がguiフォルダ、さらに1つ上がh_graph、さらに1つ上がグラフGUI
        current_file = Path(__file__).resolve()
        # gui/main_window/window/constants.py -> gui/main_window/window -> gui/main_window -> gui -> h_graph -> グラフGUI
        graph_gui_root = current_file.parents[4]  # グラフGUIフォルダ
        projects_dir = graph_gui_root / "projects"
        projects_dir.mkdir(exist_ok=True)
        return projects_dir
    
    PROJECT_FILE_EXTENSION: str = ".json"
    LOG_FILE_EXTENSION: str = ".log"
    HISTORY_FILE_EXTENSION: str = ".history"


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
