"""
Main Window: 設計書準拠のメインウィンドウ

階層型グラフ編集エンジン (H-Graph GUI) 基本設計書 Rev.2 に基づく実装

このファイルは後方互換性のためのエントリーポイントです。
実装は window/ パッケージに分割されています。

リファクタリング構成:
- window/main.py: MainWindowクラス本体
- window/constants.py: 定数定義
- window/ui_builder.py: UI構築ユーティリティ
- window/sample_graph.py: サンプルグラフ作成
- window/mixins/: 機能ごとのミックスイン
    - navigation.py: ナビゲーション機能
    - file_operations.py: ファイル操作
    - node_operations.py: ノード操作
    - template_operations.py: テンプレート操作
    - validation_operations.py: 検証操作
    - undo_redo.py: Undo/Redo機能
"""

# リファクタリング後のモジュールからインポート
from h_graph.gui.main_window.window import MainWindow, create_sample_graph

__all__ = ["MainWindow", "create_sample_graph", "main"]


def main():
    """エントリーポイント"""
    import sys
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QPalette, QColor
    from PySide6.QtCore import Qt
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # ダークテーマ
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Base, QColor(25, 25, 25))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ToolTipBase, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.ToolTipText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
    palette.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.black)
    app.setPalette(palette)
    
    window = MainWindow()
    window.show()
    
    window._create_sample_graph()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
