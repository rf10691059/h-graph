"""
Validation Service: 構造整合性チェック

システムは常時監視として以下を検証する：
- 構造的整合性（同型性チェック、更新追従）
- 階層循環の禁止
- 型不整合の禁止
- 幾何学的制約の準守
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional, Set
from enum import Enum, auto

if TYPE_CHECKING:
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node
    from h_graph.core.domain.models.edge import Edge
    from h_graph.core.domain.models.port import Port


class ValidationSeverity(Enum):
    """検証結果の深刻度"""
    ERROR = auto()    # 致命的エラー（操作を中断すべき）
    WARNING = auto()  # 警告（操作は可能だが注意が必要）
    INFO = auto()     # 情報（参考情報）


class ValidationType(Enum):
    """検証の種類"""
    CYCLE_DETECTION = auto()        # 循環検知
    TYPE_MISMATCH = auto()          # 型不整合
    PORT_OVERFLOW = auto()          # ポート多重度超過
    INVALID_CONNECTION = auto()     # 無効な接続
    ORPHAN_EDGE = auto()            # 孤立エッジ
    HASH_MISMATCH = auto()          # ハッシュ不一致
    TEMPLATE_DIVERGENCE = auto()    # テンプレートからの乖離


@dataclass
class ValidationIssue:
    """検証で発見された問題"""
    severity: ValidationSeverity
    validation_type: ValidationType
    message: str
    element_id: Optional[str] = None
    details: Optional[dict] = None


@dataclass
class ValidationResult:
    """検証結果"""
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    
    @property
    def errors(self) -> List[ValidationIssue]:
        """エラーのみを取得"""
        return [i for i in self.issues if i.severity == ValidationSeverity.ERROR]
    
    @property
    def warnings(self) -> List[ValidationIssue]:
        """警告のみを取得"""
        return [i for i in self.issues if i.severity == ValidationSeverity.WARNING]
    
    @property
    def has_errors(self) -> bool:
        """エラーがあるかどうか"""
        return len(self.errors) > 0
    
    def add_issue(self, issue: ValidationIssue) -> None:
        """問題を追加"""
        self.issues.append(issue)
        if issue.severity == ValidationSeverity.ERROR:
            self.is_valid = False
    
    def merge(self, other: ValidationResult) -> None:
        """他の検証結果をマージ"""
        self.issues.extend(other.issues)
        if not other.is_valid:
            self.is_valid = False


class ValidationService:
    """
    構造整合性チェックサービス
    
    グラフ構造の制約違反を検出する。
    """
    
    def __init__(self):
        self._strict_mode = True  # 厳密モード
    
    def validate(self, graph: Graph) -> ValidationResult:
        """
        グラフ全体を検証
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        # 各種検証を実行
        result.merge(self.check_cycles(graph))
        result.merge(self.check_port_connections(graph))
        result.merge(self.check_edge_validity(graph))
        result.merge(self.check_type_compatibility(graph))
        
        return result
    
    def check_cycles(self, graph: Graph) -> ValidationResult:
        """
        循環参照をチェック
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        if graph.has_cycle():
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                validation_type=ValidationType.CYCLE_DETECTION,
                message="グラフに循環が検出されました",
                element_id=graph.instance_id
            ))
        
        # 階層構造内の循環もチェック
        for node in graph.nodes:
            if node.inner_graph is not None:
                inner_result = self.check_cycles(node.inner_graph)
                result.merge(inner_result)
        
        return result
    
    def check_port_connections(self, graph: Graph) -> ValidationResult:
        """
        ポート接続の多重度をチェック
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        for node in graph.nodes:
            for port in node.ports:
                if port.connection_count > port.multiplicity:
                    result.add_issue(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        validation_type=ValidationType.PORT_OVERFLOW,
                        message=f"ポート '{port.name}' の接続数が多重度を超えています "
                               f"({port.connection_count}/{port.multiplicity})",
                        element_id=port.instance_id,
                        details={"count": port.connection_count, "max": port.multiplicity}
                    ))
        
        return result
    
    def check_edge_validity(self, graph: Graph) -> ValidationResult:
        """
        エッジの有効性をチェック
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        for edge in graph.edges:
            # エッジの両端が有効かチェック
            if edge.source_port is None or edge.target_port is None:
                result.add_issue(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    validation_type=ValidationType.ORPHAN_EDGE,
                    message="エッジの端点が見つかりません",
                    element_id=edge.instance_id
                ))
                continue
            
            # 同一階層チェック
            if not edge.is_valid():
                result.add_issue(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    validation_type=ValidationType.INVALID_CONNECTION,
                    message="エッジが異なる階層のポート間を接続しています",
                    element_id=edge.instance_id
                ))
        
        return result
    
    def check_type_compatibility(self, graph: Graph) -> ValidationResult:
        """
        型の互換性をチェック
        
        Args:
            graph: 検証するグラフ
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        for edge in graph.edges:
            source_port = edge.source_port
            target_port = edge.target_port
            
            if not source_port.is_compatible_with(target_port):
                result.add_issue(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    validation_type=ValidationType.TYPE_MISMATCH,
                    message=f"ポート '{source_port.name}' と '{target_port.name}' "
                           f"の型が互換性を持ちません",
                    element_id=edge.instance_id,
                    details={
                        "source_type": source_port.port_type.name,
                        "target_type": target_port.port_type.name
                    }
                ))
        
        return result
    
    def check_template_divergence(
        self, 
        instance: Node, 
        template: Node
    ) -> ValidationResult:
        """
        インスタンスとテンプレートの乖離をチェック
        
        Args:
            instance: インスタンスノード
            template: テンプレートノード
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        # Semantic Hashで構造的同一性をチェック
        if instance.semantic_hash != template.semantic_hash:
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                validation_type=ValidationType.TEMPLATE_DIVERGENCE,
                message=f"ノード '{instance.name}' がテンプレートから乖離しています",
                element_id=instance.instance_id,
                details={
                    "instance_hash": instance.semantic_hash,
                    "template_hash": template.semantic_hash,
                    "source_id": instance.source_id
                }
            ))
        
        return result
    
    def can_connect(self, source_port: Port, target_port: Port) -> ValidationResult:
        """
        2つのポートが接続可能かチェック
        
        Args:
            source_port: 接続元ポート
            target_port: 接続先ポート
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        # 多重度チェック
        if not source_port.can_connect():
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                validation_type=ValidationType.PORT_OVERFLOW,
                message=f"ポート '{source_port.name}' の接続上限に達しています",
                element_id=source_port.instance_id
            ))
        
        if not target_port.can_connect():
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                validation_type=ValidationType.PORT_OVERFLOW,
                message=f"ポート '{target_port.name}' の接続上限に達しています",
                element_id=target_port.instance_id
            ))
        
        # 型互換性チェック
        if not source_port.is_compatible_with(target_port):
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                validation_type=ValidationType.TYPE_MISMATCH,
                message="ポート間の型が互換性を持ちません",
                details={
                    "source_type": source_port.port_type.name,
                    "source_direction": source_port.direction.name,
                    "target_type": target_port.port_type.name,
                    "target_direction": target_port.direction.name
                }
            ))
        
        return result
    
    def can_add_child(self, parent: Node, child: Node) -> ValidationResult:
        """
        子ノードを追加可能かチェック
        
        Args:
            parent: 親ノード
            child: 追加する子ノード
        
        Returns:
            検証結果
        """
        result = ValidationResult(is_valid=True)
        
        # 循環参照チェック
        if parent.contains_cycle(child):
            result.add_issue(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                validation_type=ValidationType.CYCLE_DETECTION,
                message="この操作は循環参照を引き起こします",
                element_id=child.instance_id
            ))
        
        return result
