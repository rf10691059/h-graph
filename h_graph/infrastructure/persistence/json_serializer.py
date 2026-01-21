"""
JSON Serializer: グラフのシリアライズ/デシリアライズ

グラフ構造をJSON形式で保存・読み込みする。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Dict, Any, Optional, List
import json
from pathlib import Path

from h_graph.core.domain.ids import Identity, InstanceID, SourceID, SemanticHash
from h_graph.core.domain.models.graph import Graph
from h_graph.core.domain.models.node import Node
from h_graph.core.domain.models.edge import Edge
from h_graph.core.domain.models.port import Port
from h_graph.core.domain.values.types import PortDirection, PortType, NodeRole, EdgeType
from h_graph.core.domain.values.geometry import Point, Size

if TYPE_CHECKING:
    pass


class JsonSerializer:
    """
    JSONシリアライザ
    
    グラフ構造をJSON形式でシリアライズ/デシリアライズする。
    """
    
    VERSION = "1.0"
    
    def __init__(self, pretty: bool = True):
        """
        Args:
            pretty: 整形して出力するかどうか
        """
        self._pretty = pretty
    
    # ==================== シリアライズ ====================
    
    def serialize(self, graph: Graph) -> str:
        """
        グラフをJSON文字列にシリアライズ
        
        Args:
            graph: シリアライズするグラフ
        
        Returns:
            JSON文字列
        """
        data = self._graph_to_dict(graph)
        data["_version"] = self.VERSION
        
        if self._pretty:
            return json.dumps(data, indent=2, ensure_ascii=False)
        return json.dumps(data, ensure_ascii=False)
    
    def save(self, graph: Graph, path: str | Path) -> None:
        """
        グラフをファイルに保存
        
        Args:
            graph: 保存するグラフ
            path: ファイルパス
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        json_str = self.serialize(graph)
        path.write_text(json_str, encoding='utf-8')
    
    def _graph_to_dict(self, graph: Graph) -> Dict[str, Any]:
        """グラフを辞書に変換"""
        return {
            "type": "Graph",
            "identity": self._identity_to_dict(graph.identity),
            "name": graph.name,
            "metadata": graph.metadata,
            "nodes": [self._node_to_dict(n) for n in graph.nodes],
            "edges": [self._edge_to_dict(e) for e in graph.edges],
        }
    
    def _node_to_dict(self, node: Node) -> Dict[str, Any]:
        """ノードを辞書に変換"""
        data = {
            "type": "Node",
            "identity": self._identity_to_dict(node.identity),
            "name": node.name,
            "role": node.role.name,
            "position": {"x": node.position.x, "y": node.position.y},
            "size": {"width": node.size.width, "height": node.size.height},
            "metadata": node.metadata,
            "ports": [self._port_to_dict(p) for p in node.ports],
        }
        
        if node.inner_graph is not None:
            data["inner_graph"] = self._graph_to_dict(node.inner_graph)
        
        return data
    
    def _port_to_dict(self, port: Port) -> Dict[str, Any]:
        """ポートを辞書に変換"""
        return {
            "type": "Port",
            "identity": self._identity_to_dict(port.identity),
            "name": port.name,
            "port_type": port.port_type.name,
            "direction": port.direction.name,
            "multiplicity": port.multiplicity,
            "position": {"x": port.position.x, "y": port.position.y},
            "metadata": port.metadata,
        }
    
    def _edge_to_dict(self, edge: Edge) -> Dict[str, Any]:
        """エッジを辞書に変換"""
        return {
            "type": "Edge",
            "identity": self._identity_to_dict(edge.identity),
            "source_port_id": edge.source_port.instance_id,
            "target_port_id": edge.target_port.instance_id,
            "edge_type": edge.edge_type.name,
            "weight": edge.weight,
            "delay": edge.delay,
            "phase": edge.phase,
            "clock_domain": edge.clock_domain,
            "metadata": edge.metadata,
        }
    
    def _identity_to_dict(self, identity: Identity) -> Dict[str, str]:
        """Identityを辞書に変換"""
        return {
            "instance_id": identity.instance_id,
            "source_id": identity.source_id,
            "semantic_hash": identity.semantic_hash,
        }
    
    # ==================== デシリアライズ ====================
    
    def deserialize(self, json_str: str) -> Graph:
        """
        JSON文字列からグラフをデシリアライズ
        
        Args:
            json_str: JSON文字列
        
        Returns:
            デシリアライズされたグラフ
        """
        data = json.loads(json_str)
        return self._dict_to_graph(data)
    
    def load(self, path: str | Path) -> Graph:
        """
        ファイルからグラフを読み込み
        
        Args:
            path: ファイルパス
        
        Returns:
            読み込まれたグラフ
        """
        path = Path(path)
        json_str = path.read_text(encoding='utf-8')
        return self.deserialize(json_str)
    
    def _dict_to_graph(self, data: Dict[str, Any]) -> Graph:
        """辞書からグラフを生成"""
        # ポートIDマッピングを作成（エッジの復元用）
        port_map: Dict[str, Port] = {}
        
        graph = Graph(
            name=data.get("name", ""),
            identity=self._dict_to_identity(data.get("identity", {})),
            metadata=data.get("metadata", {})
        )
        
        # ノードを復元
        for node_data in data.get("nodes", []):
            node = self._dict_to_node(node_data, port_map)
            graph.add_node(node)
        
        # エッジを復元
        for edge_data in data.get("edges", []):
            edge = self._dict_to_edge(edge_data, port_map)
            if edge:
                graph.add_edge(edge)
        
        return graph
    
    def _dict_to_node(self, data: Dict[str, Any], port_map: Dict[str, Port]) -> Node:
        """辞書からノードを生成"""
        position = data.get("position", {})
        size = data.get("size", {})
        
        node = Node(
            name=data.get("name", ""),
            role=NodeRole[data.get("role", "PRIMITIVE")],
            position=Point(position.get("x", 0), position.get("y", 0)),
            size=Size(size.get("width", 100), size.get("height", 60)),
            identity=self._dict_to_identity(data.get("identity", {})),
            metadata=data.get("metadata", {})
        )
        
        # ポートを復元
        for port_data in data.get("ports", []):
            port = self._dict_to_port(port_data)
            node.add_port(port)
            port_map[port.instance_id] = port
        
        # 内部グラフを復元
        if "inner_graph" in data:
            inner_graph = self._dict_to_graph(data["inner_graph"])
            node.inner_graph = inner_graph
            # 内部グラフのポートもマッピングに追加
            for inner_node in inner_graph.nodes:
                for port in inner_node.ports:
                    port_map[port.instance_id] = port
        
        return node
    
    def _dict_to_port(self, data: Dict[str, Any]) -> Port:
        """辞書からポートを生成"""
        position = data.get("position", {})
        
        return Port(
            name=data.get("name", ""),
            port_type=PortType[data.get("port_type", "GENERIC")],
            direction=PortDirection[data.get("direction", "INPUT")],
            multiplicity=data.get("multiplicity", 1),
            position=Point(position.get("x", 0), position.get("y", 0)),
            identity=self._dict_to_identity(data.get("identity", {})),
            metadata=data.get("metadata", {})
        )
    
    def _dict_to_edge(self, data: Dict[str, Any], port_map: Dict[str, Port]) -> Optional[Edge]:
        """辞書からエッジを生成"""
        source_id = data.get("source_port_id")
        target_id = data.get("target_port_id")
        
        source_port = port_map.get(source_id)
        target_port = port_map.get(target_id)
        
        if source_port is None or target_port is None:
            return None
        
        return Edge(
            source_port=source_port,
            target_port=target_port,
            edge_type=EdgeType[data.get("edge_type", "DATA")],
            weight=data.get("weight", 1.0),
            delay=data.get("delay", 0.0),
            phase=data.get("phase", 0.0),
            clock_domain=data.get("clock_domain"),
            identity=self._dict_to_identity(data.get("identity", {})),
            metadata=data.get("metadata", {})
        )
    
    def _dict_to_identity(self, data: Dict[str, str]) -> Identity:
        """辞書からIdentityを生成"""
        if not data:
            return Identity.create_new()
        
        return Identity(
            instance_id=InstanceID(data.get("instance_id", "")),
            source_id=SourceID(data.get("source_id", "")),
            semantic_hash=SemanticHash(data.get("semantic_hash", ""))
        )
