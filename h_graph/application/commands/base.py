"""
Base Command: コマンドパターンの基底クラス

Undo/Redoは不可分なコマンド単位で管理し、
状態のスナップショットまたは差分を保持する。
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional, Any, Dict
from datetime import datetime

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph


@dataclass
class CommandResult:
    """コマンド実行結果"""
    success: bool
    message: str = ""
    data: Optional[Dict[str, Any]] = None
    error: Optional[Exception] = None
    
    @classmethod
    def ok(cls, message: str = "", data: Optional[Dict[str, Any]] = None) -> CommandResult:
        """成功結果を作成"""
        return cls(success=True, message=message, data=data)
    
    @classmethod
    def fail(cls, message: str, error: Optional[Exception] = None) -> CommandResult:
        """失敗結果を作成"""
        return cls(success=False, message=message, error=error)


class Command(ABC):
    """
    コマンド基底クラス
    
    全ての編集操作はこのクラスを継承し、execute/undoを実装する。
    """
    
    def __init__(self, graph: Graph, description: str = ""):
        """
        Args:
            graph: 操作対象のグラフ
            description: コマンドの説明（UI表示用）
        """
        self._graph = graph
        self._description = description
        self._executed = False
        self._timestamp: Optional[datetime] = None
        self._snapshot: Optional[Dict[str, Any]] = None
    
    @property
    def graph(self) -> Graph:
        """操作対象のグラフ"""
        return self._graph
    
    @property
    def description(self) -> str:
        """コマンドの説明"""
        return self._description
    
    @property
    def is_executed(self) -> bool:
        """実行済みかどうか"""
        return self._executed
    
    @property
    def timestamp(self) -> Optional[datetime]:
        """実行時刻"""
        return self._timestamp
    
    def execute(self) -> CommandResult:
        """
        コマンドを実行
        
        Returns:
            実行結果
        """
        if self._executed:
            return CommandResult.fail("コマンドは既に実行されています")
        
        try:
            # 実行前のスナップショットを保存
            self._save_snapshot()
            
            # 実際の実行
            result = self._do_execute()
            
            if result.success:
                self._executed = True
                self._timestamp = datetime.now()
            else:
                # 失敗時はスナップショットをクリア
                self._snapshot = None
            
            return result
            
        except Exception as e:
            self._snapshot = None
            return CommandResult.fail(f"コマンド実行中にエラーが発生しました: {e}", e)
    
    def undo(self) -> CommandResult:
        """
        コマンドを取り消し
        
        Returns:
            取り消し結果
        """
        if not self._executed:
            return CommandResult.fail("コマンドは実行されていません")
        
        try:
            result = self._do_undo()
            
            if result.success:
                self._executed = False
            
            return result
            
        except Exception as e:
            return CommandResult.fail(f"Undo中にエラーが発生しました: {e}", e)
    
    def redo(self) -> CommandResult:
        """
        コマンドを再実行
        
        Returns:
            再実行結果
        """
        if self._executed:
            return CommandResult.fail("コマンドは既に実行されています")
        
        return self.execute()
    
    @abstractmethod
    def _do_execute(self) -> CommandResult:
        """
        実際の実行処理（サブクラスで実装）
        
        Returns:
            実行結果
        """
        pass
    
    @abstractmethod
    def _do_undo(self) -> CommandResult:
        """
        実際の取り消し処理（サブクラスで実装）
        
        Returns:
            取り消し結果
        """
        pass
    
    def _save_snapshot(self) -> None:
        """実行前のスナップショットを保存"""
        # デフォルトではスナップショットを保存しない
        # 必要に応じてサブクラスでオーバーライド
        pass
    
    def can_merge(self, other: Command) -> bool:
        """
        他のコマンドとマージ可能かどうか
        
        連続した同種の操作をまとめてUndoするために使用。
        
        Args:
            other: マージ候補のコマンド
        
        Returns:
            マージ可能かどうか
        """
        return False
    
    def merge(self, other: Command) -> Optional[Command]:
        """
        他のコマンドとマージ
        
        Args:
            other: マージするコマンド
        
        Returns:
            マージされたコマンド（マージ不可の場合はNone）
        """
        return None
    
    def __repr__(self) -> str:
        status = "executed" if self._executed else "not executed"
        return f"{self.__class__.__name__}('{self._description}', {status})"


class CompositeCommand(Command):
    """
    複合コマンド
    
    複数のコマンドを1つのUndo単位としてまとめる。
    """
    
    def __init__(self, graph: Graph, commands: list[Command], description: str = ""):
        super().__init__(graph, description)
        self._commands = commands
        self._executed_count = 0
    
    @property
    def commands(self) -> list[Command]:
        """含まれるコマンドのリスト"""
        return list(self._commands)
    
    def _do_execute(self) -> CommandResult:
        """全てのコマンドを順番に実行"""
        self._executed_count = 0
        
        for cmd in self._commands:
            result = cmd.execute()
            if not result.success:
                # 失敗したら、既に実行したコマンドをUndoする
                for i in range(self._executed_count - 1, -1, -1):
                    self._commands[i].undo()
                return result
            self._executed_count += 1
        
        return CommandResult.ok(f"{len(self._commands)}個のコマンドを実行しました")
    
    def _do_undo(self) -> CommandResult:
        """全てのコマンドを逆順にUndo"""
        for cmd in reversed(self._commands):
            if cmd.is_executed:
                result = cmd.undo()
                if not result.success:
                    return result
        
        return CommandResult.ok(f"{len(self._commands)}個のコマンドを取り消しました")
