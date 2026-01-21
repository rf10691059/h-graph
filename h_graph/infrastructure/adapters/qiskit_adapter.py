"""
Qiskit Adapter: 量子回路への変換

ZX-計算などの量子回路グラフをQiskitの量子回路に変換する。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum, auto
import math

if TYPE_CHECKING:
    from qiskit import QuantumCircuit as QiskitQuantumCircuit
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node
    from h_graph.core.domain.models.edge import Edge

# Qiskitがインストールされていない場合に備える
try:
    from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
    from qiskit.circuit import Parameter
    HAS_QISKIT = True
except ImportError:
    HAS_QISKIT = False
    QuantumCircuit = None  # type: ignore[assignment, misc]
    QuantumRegister = None  # type: ignore[assignment, misc]
    ClassicalRegister = None  # type: ignore[assignment, misc]
    Parameter = None  # type: ignore[assignment, misc]


class ZXNodeType(Enum):
    """ZX計算のノード種別"""
    Z_SPIDER = auto()      # Z-スパイダー（緑ノード）
    X_SPIDER = auto()      # X-スパイダー（赤ノード）
    HADAMARD = auto()      # アダマールボックス
    BOUNDARY = auto()      # 境界ノード（入力/出力）
    IDENTITY = auto()      # 恒等ワイヤ


@dataclass
class ZXSpider:
    """ZXスパイダー情報"""
    node_id: str
    spider_type: ZXNodeType
    phase: float  # ラジアン
    qubit_indices: List[int]
    position: Tuple[int, int]  # (layer, qubit)


class QiskitAdapter:
    """
    Qiskitアダプタ
    
    ZX計算などのグラフ表現をQiskit量子回路に変換する。
    """
    
    # ノードロールとZXノードタイプのマッピング
    ROLE_TO_ZX = {
        "Z_SPIDER": ZXNodeType.Z_SPIDER,
        "X_SPIDER": ZXNodeType.X_SPIDER,
        "HADAMARD": ZXNodeType.HADAMARD,
        "BOUNDARY_IN": ZXNodeType.BOUNDARY,
        "BOUNDARY_OUT": ZXNodeType.BOUNDARY,
        "INPUT": ZXNodeType.BOUNDARY,
        "OUTPUT": ZXNodeType.BOUNDARY,
    }
    
    def __init__(self):
        if not HAS_QISKIT:
            raise ImportError(
                "Qiskitがインストールされていません。"
                "pip install qiskit を実行してください。"
            )
    
    def to_quantum_circuit(
        self,
        graph: Graph,
        num_qubits: Optional[int] = None
    ) -> Any:
        """
        グラフをQuantumCircuitに変換 (戻り値: qiskit.QuantumCircuit)
        
        Args:
            graph: 変換するグラフ（ZX計算形式を想定）
            num_qubits: 量子ビット数（省略時は自動検出）
        
        Returns:
            Qiskit QuantumCircuit
        """
        # ZXスパイダー情報を抽出
        spiders = self._extract_spiders(graph)
        
        if not spiders:
            # 空の回路を返す
            return QuantumCircuit(num_qubits or 1)
        
        # 量子ビット数を決定
        if num_qubits is None:
            num_qubits = self._detect_qubit_count(spiders)
        
        # 量子回路を構築
        qc = QuantumCircuit(num_qubits)
        
        # レイヤーごとにゲートを配置
        layers = self._organize_by_layers(spiders)
        
        for layer_spiders in layers:
            self._apply_layer(qc, layer_spiders, num_qubits)
        
        return qc
    
    def _extract_spiders(self, graph: Graph) -> List[ZXSpider]:
        """グラフからZXスパイダー情報を抽出"""
        spiders = []
        
        for node in graph.nodes:
            # ノードのロールまたはメタデータからZXタイプを判定
            zx_type = self._get_zx_type(node)
            if zx_type is None:
                continue
            
            # 位相を取得（メタデータまたはデフォルト）
            phase = node.metadata.get("phase", 0.0)
            if isinstance(phase, str):
                # "pi/4" などの文字列表現をパース
                phase = self._parse_phase(phase)
            
            # qubit インデックスを取得
            qubit_indices = node.metadata.get("qubit_indices", [])
            if not qubit_indices:
                # ポートから推測
                qubit_indices = self._infer_qubit_indices(node)
            
            # レイヤー位置（水平位置）を取得
            layer = node.metadata.get("layer", int(node.position.x / 100))
            qubit_pos = node.metadata.get("qubit", 0)
            
            spiders.append(ZXSpider(
                node_id=node.instance_id,
                spider_type=zx_type,
                phase=phase,
                qubit_indices=qubit_indices,
                position=(layer, qubit_pos)
            ))
        
        return spiders
    
    def _get_zx_type(self, node: Node) -> Optional[ZXNodeType]:
        """ノードからZXタイプを取得"""
        # メタデータで明示的に指定されている場合
        if "zx_type" in node.metadata:
            type_name = node.metadata["zx_type"]
            if isinstance(type_name, str):
                return ZXNodeType[type_name]
            return type_name
        
        # ロール名からマッピング
        role_name = node.role.name
        if role_name in self.ROLE_TO_ZX:
            return self.ROLE_TO_ZX[role_name]
        
        # ノード名から推測
        name_upper = node.name.upper()
        if "Z" in name_upper and "SPIDER" in name_upper:
            return ZXNodeType.Z_SPIDER
        elif "X" in name_upper and "SPIDER" in name_upper:
            return ZXNodeType.X_SPIDER
        elif "HADAMARD" in name_upper or name_upper == "H":
            return ZXNodeType.HADAMARD
        
        return None
    
    def _parse_phase(self, phase_str: str) -> float:
        """位相文字列をラジアンに変換"""
        phase_str = phase_str.strip().lower()
        
        # "pi" を含む場合
        if "pi" in phase_str:
            phase_str = phase_str.replace("pi", "")
            
            if "/" in phase_str:
                parts = phase_str.split("/")
                numerator = parts[0].strip() or "1"
                denominator = parts[1].strip()
                
                # 符号と数値を処理
                if numerator == "-":
                    numerator = "-1"
                elif numerator == "":
                    numerator = "1"
                
                return float(numerator) * math.pi / float(denominator)
            elif phase_str.strip() in ["", "+"]:
                return math.pi
            elif phase_str.strip() == "-":
                return -math.pi
            else:
                return float(phase_str) * math.pi
        
        return float(phase_str)
    
    def _infer_qubit_indices(self, node: Node) -> List[int]:
        """ポートから量子ビットインデックスを推測"""
        # ポートのY座標からqubitインデックスを推測
        indices = []
        for port in node.ports:
            qubit_idx = int(port.position.y / 50)  # 50ピクセル間隔と仮定
            if qubit_idx not in indices:
                indices.append(qubit_idx)
        return sorted(indices)
    
    def _detect_qubit_count(self, spiders: List[ZXSpider]) -> int:
        """スパイダーから必要な量子ビット数を検出"""
        max_qubit = 0
        for spider in spiders:
            if spider.qubit_indices:
                max_qubit = max(max_qubit, max(spider.qubit_indices) + 1)
            else:
                max_qubit = max(max_qubit, spider.position[1] + 1)
        return max(1, max_qubit)
    
    def _organize_by_layers(self, spiders: List[ZXSpider]) -> List[List[ZXSpider]]:
        """スパイダーをレイヤーごとに整理"""
        if not spiders:
            return []
        
        layer_map: Dict[int, List[ZXSpider]] = {}
        for spider in spiders:
            layer = spider.position[0]
            if layer not in layer_map:
                layer_map[layer] = []
            layer_map[layer].append(spider)
        
        # レイヤー順にソート
        return [layer_map[k] for k in sorted(layer_map.keys())]
    
    def _apply_layer(
        self,
        qc: Any,
        spiders: List[ZXSpider],
        num_qubits: int
    ) -> None:
        """レイヤーのスパイダーをゲートとして適用 (qc: QuantumCircuit)"""
        for spider in spiders:
            qubit = spider.position[1] if spider.position[1] < num_qubits else 0
            
            if spider.spider_type == ZXNodeType.Z_SPIDER:
                self._apply_z_spider(qc, spider, qubit)
            elif spider.spider_type == ZXNodeType.X_SPIDER:
                self._apply_x_spider(qc, spider, qubit)
            elif spider.spider_type == ZXNodeType.HADAMARD:
                qc.h(qubit)
    
    def _apply_z_spider(
        self,
        qc: Any,
        spider: ZXSpider,
        qubit: int
    ) -> None:
        """Z-スパイダーをゲートとして適用 (qc: QuantumCircuit)"""
        if spider.phase == 0:
            # 位相0のZ-スパイダーは恒等
            pass
        elif abs(spider.phase - math.pi) < 1e-9:
            # π位相はZゲート
            qc.z(qubit)
        elif abs(spider.phase - math.pi / 2) < 1e-9:
            # π/2位相はSゲート
            qc.s(qubit)
        elif abs(spider.phase - math.pi / 4) < 1e-9:
            # π/4位相はTゲート
            qc.t(qubit)
        else:
            # 一般の位相回転
            qc.rz(spider.phase, qubit)
    
    def _apply_x_spider(
        self,
        qc: Any,
        spider: ZXSpider,
        qubit: int
    ) -> None:
        """X-スパイダーをゲートとして適用 (qc: QuantumCircuit)"""
        if spider.phase == 0:
            # 位相0のX-スパイダーは恒等
            pass
        elif abs(spider.phase - math.pi) < 1e-9:
            # π位相はXゲート
            qc.x(qubit)
        elif abs(spider.phase - math.pi / 2) < 1e-9:
            # π/2位相
            qc.rx(math.pi / 2, qubit)
        else:
            # 一般の位相回転
            qc.rx(spider.phase, qubit)
    
    def from_quantum_circuit(self, qc: Any) -> Graph:
        """
        QuantumCircuitからグラフを生成 (qc: qiskit.QuantumCircuit)
        
        注：この機能は完全な逆変換ではなく、
        基本的なゲートのみをサポートする。
        """
        from h_graph.core.domain.ids import Identity
        from h_graph.core.domain.models.graph import Graph
        from h_graph.core.domain.models.node import Node
        from h_graph.core.domain.models.port import Port
        from h_graph.core.domain.models.edge import Edge
        from h_graph.core.domain.values.types import NodeRole, PortDirection, PortType
        from h_graph.core.domain.values.geometry import Point, Size
        
        graph = Graph(name=qc.name or "Quantum Circuit")
        
        # 各量子ビットの境界ノードを作成
        input_nodes = []
        output_nodes = []
        
        for i in range(qc.num_qubits):
            # 入力境界
            input_node = Node(
                name=f"q{i}_in",
                role=NodeRole.INPUT,
                position=Point(0, i * 100),
                metadata={"qubit": i, "zx_type": "BOUNDARY"}
            )
            input_node.add_port(Port(
                name="out",
                direction=PortDirection.OUTPUT,
                port_type=PortType.QUBIT
            ))
            graph.add_node(input_node)
            input_nodes.append(input_node)
            
            # 出力境界
            output_node = Node(
                name=f"q{i}_out",
                role=NodeRole.OUTPUT,
                position=Point(1000, i * 100),
                metadata={"qubit": i, "zx_type": "BOUNDARY"}
            )
            output_node.add_port(Port(
                name="in",
                direction=PortDirection.INPUT,
                port_type=PortType.QUBIT
            ))
            graph.add_node(output_node)
            output_nodes.append(output_node)
        
        # ゲートをノードとして追加
        layer = 1
        prev_nodes = input_nodes.copy()
        
        for instruction in qc.data:
            gate = instruction.operation
            qubits = instruction.qubits
            
            qubit_indices = [qc.find_bit(q).index for q in qubits]
            
            # ゲートに対応するノードを作成
            node = self._create_gate_node(
                gate.name,
                getattr(gate, 'params', []),
                qubit_indices,
                layer
            )
            graph.add_node(node)
            
            # 接続（簡略化版）
            for idx in qubit_indices:
                if prev_nodes[idx]:
                    # 前のノードからの接続を作成
                    source_port = prev_nodes[idx].get_port("out")
                    target_port = node.get_port("in")
                    if source_port and target_port:
                        edge = Edge(source_port=source_port, target_port=target_port)
                        graph.add_edge(edge)
                
                prev_nodes[idx] = node
            
            layer += 1
        
        # 最終ノードと出力境界を接続
        for i, (prev, out) in enumerate(zip(prev_nodes, output_nodes)):
            if prev:
                source_port = prev.get_port("out")
                target_port = out.get_port("in")
                if source_port and target_port:
                    edge = Edge(source_port=source_port, target_port=target_port)
                    graph.add_edge(edge)
        
        return graph
    
    def _create_gate_node(
        self,
        gate_name: str,
        params: List[float],
        qubit_indices: List[int],
        layer: int
    ) -> "Node":
        """ゲートに対応するノードを作成"""
        from h_graph.core.domain.models.node import Node
        from h_graph.core.domain.models.port import Port
        from h_graph.core.domain.values.types import NodeRole, PortDirection, PortType
        from h_graph.core.domain.values.geometry import Point, Size
        
        # ゲート種別からZXタイプを判定
        zx_type = "IDENTITY"
        phase = 0.0
        
        gate_upper = gate_name.upper()
        if gate_upper == "Z":
            zx_type = "Z_SPIDER"
            phase = math.pi
        elif gate_upper == "S":
            zx_type = "Z_SPIDER"
            phase = math.pi / 2
        elif gate_upper == "T":
            zx_type = "Z_SPIDER"
            phase = math.pi / 4
        elif gate_upper == "RZ" and params:
            zx_type = "Z_SPIDER"
            phase = float(params[0])
        elif gate_upper == "X":
            zx_type = "X_SPIDER"
            phase = math.pi
        elif gate_upper == "RX" and params:
            zx_type = "X_SPIDER"
            phase = float(params[0])
        elif gate_upper == "H":
            zx_type = "HADAMARD"
        
        node = Node(
            name=gate_name,
            role=NodeRole.PRIMITIVE,
            position=Point(layer * 100, qubit_indices[0] * 100 if qubit_indices else 0),
            metadata={
                "zx_type": zx_type,
                "phase": phase,
                "qubit_indices": qubit_indices,
                "layer": layer
            }
        )
        
        # 入力・出力ポートを追加
        node.add_port(Port(
            name="in",
            direction=PortDirection.INPUT,
            port_type=PortType.QUBIT
        ))
        node.add_port(Port(
            name="out",
            direction=PortDirection.OUTPUT,
            port_type=PortType.QUBIT
        ))
        
        return node
