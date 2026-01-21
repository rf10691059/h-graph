#!/usr/bin/env python3
"""h_graph パッケージの動作確認デモ"""

from h_graph import Graph, Node, Port, Edge
from h_graph import PortDirection, PortType, NodeRole, Point, Size

print("=== H-Graph 動作確認 ===\n")

# 1. グラフを作成
graph = Graph(name='TestGraph')
print(f"✓ グラフ作成: {graph.name}")

# 2. ノードを作成
node1 = Node(name='Source', role=NodeRole.PRIMITIVE, position=Point(0, 0))
node1.add_port(Port(name='out', direction=PortDirection.OUTPUT, port_type=PortType.GENERIC))

node2 = Node(name='Target', role=NodeRole.PRIMITIVE, position=Point(200, 0))
node2.add_port(Port(name='in', direction=PortDirection.INPUT, port_type=PortType.GENERIC))

graph.add_node(node1)
graph.add_node(node2)
print(f"✓ ノード追加: {len(graph.nodes)}個")

# 3. エッジで接続
edge = Edge(source_port=node1.get_port('out'), target_port=node2.get_port('in'))
graph.add_edge(edge)
print(f"✓ エッジ追加: {len(graph.edges)}本")

# 4. セマンティックハッシュ確認
print(f"✓ グラフハッシュ: {graph.semantic_hash[:16]}...")

# 5. JSON保存/読み込み
from h_graph import JsonSerializer
serializer = JsonSerializer()
json_str = serializer.serialize(graph)
print(f"✓ JSON出力: {len(json_str)}文字")

loaded = serializer.deserialize(json_str)
print(f"✓ JSON読込: {loaded.name}, ノード数={len(loaded.nodes)}")

# 6. NetworkX連携
from h_graph import NetworkXAdapter
adapter = NetworkXAdapter()
nx_g = adapter.to_digraph(graph)
print(f"✓ NetworkX変換: ノード={nx_g.number_of_nodes()}, エッジ={nx_g.number_of_edges()}")

# 7. Undo/Redo
from h_graph import UndoStack, AddNodeCommand
stack = UndoStack()
new_node = Node(name='NewNode', role=NodeRole.PRIMITIVE)
new_node.add_port(Port(name='p', direction=PortDirection.INPUT))
cmd = AddNodeCommand(graph, new_node)
stack.execute(cmd)
print(f"✓ コマンド実行後: ノード数={len(graph.nodes)}")
stack.undo()
print(f"✓ Undo後: ノード数={len(graph.nodes)}")
stack.redo()
print(f"✓ Redo後: ノード数={len(graph.nodes)}")

# 8. 構造差分
from h_graph import StructuralDiff
diff_service = StructuralDiff()

# グラフをコピーして変更
graph2 = serializer.deserialize(serializer.serialize(graph))
graph2.add_node(Node(name='Extra', role=NodeRole.PRIMITIVE))

result = diff_service.diff(graph, graph2)
print(f"✓ 差分検出: 変更あり={result.has_changes}, {result.summary}")

print("\n=== 全テスト成功 ===")
