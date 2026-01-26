"""
Main Window パッケージ

リファクタリングされたMainWindowの構成:
- main.py: MainWindowクラス本体
- constants.py: 定数定義
- ui_builder.py: UI構築ユーティリティ
- sample_graph.py: サンプルグラフ作成
- mixins/: 機能ごとのミックスイン
    - navigation.py: ナビゲーション機能
    - file_operations.py: ファイル操作
    - node_operations.py: ノード操作
    - template_operations.py: テンプレート操作
    - validation_operations.py: 検証操作
    - undo_redo.py: Undo/Redo機能
"""

from .main import MainWindow
from .sample_graph import create_sample_graph

__all__ = ["MainWindow", "create_sample_graph"]
