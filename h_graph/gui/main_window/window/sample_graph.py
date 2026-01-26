"""
サンプルグラフ作成
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from h_graph import (
    Graph, Node, Port, Edge,
    Point, NodeRole, PortDirection
)

if TYPE_CHECKING:
    from .main import MainWindow


def create_sample_graph(window: "MainWindow") -> None:
    """サンプルグラフを作成"""
    # 入力ノード
    input_node = Node(
        name="Input",
        role=NodeRole.PRIMITIVE,
        position=Point(100, 200)
    )
    input_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    # 処理ノード（複合ノード）
    process_node = Node(
        name="Processor",
        role=NodeRole.COMPOSITE,
        position=Point(350, 200)
    )
    process_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    process_node.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    # 内部グラフを構築
    inner_graph = Graph(name="Processor内部")
    inner_node1 = Node(name="Step1", role=NodeRole.PRIMITIVE, position=Point(100, 100))
    inner_node1.add_port(Port(name="in", direction=PortDirection.INPUT))
    inner_node1.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    inner_node2 = Node(name="Step2", role=NodeRole.PRIMITIVE, position=Point(300, 100))
    inner_node2.add_port(Port(name="in", direction=PortDirection.INPUT))
    inner_node2.add_port(Port(name="out", direction=PortDirection.OUTPUT))
    
    inner_graph.add_node(inner_node1)
    inner_graph.add_node(inner_node2)
    
    inner_edge = Edge(
        source_port=inner_node1.get_port("out"),
        target_port=inner_node2.get_port("in")
    )
    inner_graph.add_edge(inner_edge)
    process_node.inner_graph = inner_graph
    
    # 出力ノード
    output_node = Node(
        name="Output",
        role=NodeRole.PRIMITIVE,
        position=Point(600, 200)
    )
    output_node.add_port(Port(name="in", direction=PortDirection.INPUT))
    
    # シーンにノードを追加
    window._canvas.graph_scene.add_node(input_node)
    window._canvas.graph_scene.add_node(process_node)
    window._canvas.graph_scene.add_node(output_node)
    
    # エッジを追加
    edge1 = Edge(
        source_port=input_node.get_port("out"),
        target_port=process_node.get_port("in")
    )
    window._current_graph.add_edge(edge1)
    
    edge2 = Edge(
        source_port=process_node.get_port("out"),
        target_port=output_node.get_port("in")
    )
    window._current_graph.add_edge(edge2)
    
    # 表示を更新
    window._canvas.set_graph(window._current_graph)
    window._update_all()
    window._canvas.fit_in_view()
    
    # ログ出力
    window._log("サンプルグラフを作成しました")
    window._log("📦 Processorは複合ノード - ダブルクリックで内部へ移動")
    window._log("ノードを選択すると右側に3層ID体系が表示されます")
