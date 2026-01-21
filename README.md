# H-Graph: 階層型グラフ編集エンジン

構成管理と数学的追跡可能性を両立したグラフ編集フレームワーク。

## 概要

H-Graphは、階層的なグラフ構造を編集・管理するためのPythonライブラリです。以下の特徴を持ちます：

- **3層ID体系**: インスタンスID、ソースID、セマンティックハッシュによる完全な追跡可能性
- **Merkleツリー**: 変更の効率的な検出と伝播
- **Command Pattern**: 完全なUndo/Redoサポート
- **階層構造**: ノードのグループ化/展開による複雑な構造の管理
- **外部連携**: NetworkX、Qiskitへの変換アダプタ

## インストール

```bash
# 基本インストール
pip install h-graph

# NetworkXサポート付き
pip install h-graph[networkx]

# Qiskitサポート付き
pip install h-graph[qiskit]

# GUIサポート付き（PySide6）
pip install h-graph[gui]

# 全機能
pip install h-graph[all]
```

## 基本的な使い方

### グラフの作成

```python
from h_graph import Graph, Node, Port, Edge
from h_graph import PortDirection, PortType, NodeRole

# グラフを作成
graph = Graph(name="MyGraph")

# ノードを作成
node1 = Node(name="Source", role=NodeRole.PRIMITIVE)
node1.add_port(Port(name="out", direction=PortDirection.OUTPUT))

node2 = Node(name="Target", role=NodeRole.PRIMITIVE)
node2.add_port(Port(name="in", direction=PortDirection.INPUT))

# グラフに追加
graph.add_node(node1)
graph.add_node(node2)

# エッジで接続
edge = Edge(
    source_port=node1.get_port("out"),
    target_port=node2.get_port("in")
)
graph.add_edge(edge)
```

### Undo/Redo

```python
from h_graph import UndoStack, AddNodeCommand

stack = UndoStack()

# コマンドを実行
cmd = AddNodeCommand(graph, Node(name="NewNode"))
stack.execute(cmd)

# 元に戻す
stack.undo()

# やり直す
stack.redo()
```

### JSON保存/読み込み

```python
from h_graph import JsonSerializer

serializer = JsonSerializer()

# 保存
serializer.save(graph, "my_graph.json")

# 読み込み
loaded_graph = serializer.load("my_graph.json")
```

### NetworkX連携

```python
from h_graph import NetworkXAdapter

adapter = NetworkXAdapter()

# DiGraphに変換
nx_graph = adapter.to_digraph(graph)

# 最短経路計算
path = adapter.shortest_path(graph, node1, node2)

# 中心性計算
centrality = adapter.degree_centrality(graph)
```

### 同型判定

```python
from h_graph import IsomorphismService

service = IsomorphismService()

# 高速比較（ハッシュベース）
if graph1.semantic_hash == graph2.semantic_hash:
    print("構造的に同一")

# 詳細比較
result = service.compare(graph1, graph2)
print(f"同型: {result.is_isomorphic}")
```

## アーキテクチャ

```
h_graph/
├── core/               # コアドメイン層
│   ├── domain/         # ドメインモデル
│   │   ├── ids.py      # ID体系
│   │   ├── models/     # エンティティ（Graph, Node, Edge, Port）
│   │   └── values/     # 値オブジェクト（Point, Size, Rect, Enums）
│   ├── services/       # ドメインサービス
│   │   ├── merkle.py   # Merkleハッシュ計算
│   │   ├── validation.py # 検証サービス
│   │   └── isomorphism.py # 同型判定
│   └── events/         # イベント・オブザーバ
│       └── signals.py
├── application/        # アプリケーション層
│   ├── commands/       # コマンドパターン
│   ├── history.py      # Undo/Redo履歴
│   └── registry.py     # テンプレート管理
└── infrastructure/     # インフラ層
    ├── persistence/    # 永続化（JSON）
    ├── adapters/       # 外部連携（NetworkX, Qiskit）
    └── diffing/        # 構造差分検出
```

## ライセンス

MIT License
