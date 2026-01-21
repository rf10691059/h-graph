"""
NetworkX Adapter: NetworkXグラフへの変換

モデルを nx.DiGraph 等に変換し、最短経路探索、中心性解析、
フロー計算などのアルゴリズムを適用可能にする。
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Dict, Any, List, Optional, Tuple, Union

if TYPE_CHECKING:
    import networkx as nx
    from h_graph.core.domain.models.graph import Graph
    from h_graph.core.domain.models.node import Node

# NetworkXがインストールされていない場合に備える
try:
    import networkx as nx  # type: ignore[no-redef]
    HAS_NETWORKX = True
except ImportError:
    HAS_NETWORKX = False
    nx = None  # type: ignore[assignment]


class NetworkXAdapter:
    """
    NetworkXアダプタ
    
    H-GraphモデルをNetworkXグラフに変換し、
    グラフアルゴリズムを適用可能にする。
    """
    
    def __init__(self):
        if not HAS_NETWORKX:
            raise ImportError(
                "NetworkXがインストールされていません。"
                "pip install networkx を実行してください。"
            )
    
    def to_digraph(self, graph: Graph, flatten: bool = False) -> Any:
        """
        H-GraphをNetworkX DiGraphに変換
        
        Args:
            graph: 変換するH-Graph
            flatten: 階層を展開するかどうか
        
        Returns:
            NetworkX DiGraph (nx.DiGraph)
        """
        G = nx.DiGraph()
        
        if flatten:
            self._add_nodes_flattened(G, graph)
        else:
            self._add_nodes(G, graph)
        
        self._add_edges(G, graph)
        
        return G
    
    def to_graph(self, graph: Graph, flatten: bool = False) -> Any:
        """
        H-GraphをNetworkX Graph（無向グラフ）に変換
        
        Args:
            graph: 変換するH-Graph
            flatten: 階層を展開するかどうか
        
        Returns:
            NetworkX Graph (nx.Graph)
        """
        G = nx.Graph()
        
        if flatten:
            self._add_nodes_flattened(G, graph)
        else:
            self._add_nodes(G, graph)
        
        self._add_edges(G, graph)
        
        return G
    
    def _add_nodes(self, G: Any, graph: Graph) -> None:
        """ノードを追加（G: nx.DiGraph | nx.Graph）"""
        for node in graph.nodes:
            G.add_node(
                node.instance_id,
                name=node.name,
                role=node.role.name,
                semantic_hash=node.semantic_hash,
                position=(node.position.x, node.position.y),
                size=(node.size.width, node.size.height),
                is_composite=node.is_composite,
                metadata=dict(node.metadata)
            )
    
    def _add_nodes_flattened(self, G: Any, graph: Graph) -> None:
        """階層を展開してノードを追加（G: nx.DiGraph | nx.Graph）"""
        def add_recursive(g: Graph, prefix: str = "") -> None:
            for node in g.nodes:
                node_id = f"{prefix}{node.instance_id}" if prefix else node.instance_id
                
                G.add_node(
                    node_id,
                    name=node.name,
                    role=node.role.name,
                    semantic_hash=node.semantic_hash,
                    position=(node.position.x, node.position.y),
                    size=(node.size.width, node.size.height),
                    is_composite=node.is_composite,
                    metadata=dict(node.metadata)
                )
                
                # 内部グラフがある場合は再帰的に追加
                if node.inner_graph is not None:
                    add_recursive(node.inner_graph, f"{node_id}/")
        
        add_recursive(graph)
    
    def _add_edges(self, G: Any, graph: Graph) -> None:
        """エッジを追加（G: nx.DiGraph | nx.Graph）"""
        for edge in graph.edges:
            source_owner = edge.source_port.owner
            target_owner = edge.target_port.owner
            
            if source_owner and target_owner:
                G.add_edge(
                    source_owner.instance_id,
                    target_owner.instance_id,
                    edge_id=edge.instance_id,
                    source_port=edge.source_port.name,
                    target_port=edge.target_port.name,
                    edge_type=edge.edge_type.name,
                    weight=edge.weight,
                    delay=edge.delay,
                    phase=edge.phase,
                    clock_domain=edge.clock_domain
                )
    
    # ==================== 解析機能 ====================
    
    def shortest_path(
        self,
        graph: Graph,
        source_node: Node,
        target_node: Node
    ) -> Optional[List[str]]:
        """
        最短経路を計算
        
        Args:
            graph: 対象グラフ
            source_node: 始点ノード
            target_node: 終点ノード
        
        Returns:
            経路上のノードIDリスト（到達不可の場合はNone）
        """
        G = self.to_digraph(graph)
        
        try:
            path = nx.shortest_path(
                G,
                source=source_node.instance_id,
                target=target_node.instance_id
            )
            return path
        except nx.NetworkXNoPath:
            return None
    
    def all_paths(
        self,
        graph: Graph,
        source_node: Node,
        target_node: Node
    ) -> List[List[str]]:
        """
        全経路を取得
        
        Args:
            graph: 対象グラフ
            source_node: 始点ノード
            target_node: 終点ノード
        
        Returns:
            経路のリスト
        """
        G = self.to_digraph(graph)
        
        try:
            paths = list(nx.all_simple_paths(
                G,
                source=source_node.instance_id,
                target=target_node.instance_id
            ))
            return paths
        except nx.NetworkXError:
            return []
    
    def degree_centrality(self, graph: Graph) -> Dict[str, float]:
        """
        次数中心性を計算
        
        Args:
            graph: 対象グラフ
        
        Returns:
            ノードID -> 中心性スコアの辞書
        """
        G = self.to_digraph(graph)
        return nx.degree_centrality(G)
    
    def betweenness_centrality(self, graph: Graph) -> Dict[str, float]:
        """
        媒介中心性を計算
        
        Args:
            graph: 対象グラフ
        
        Returns:
            ノードID -> 中心性スコアの辞書
        """
        G = self.to_digraph(graph)
        return nx.betweenness_centrality(G)
    
    def pagerank(self, graph: Graph, alpha: float = 0.85) -> Dict[str, float]:
        """
        PageRankを計算
        
        Args:
            graph: 対象グラフ
            alpha: 減衰係数
        
        Returns:
            ノードID -> PageRankスコアの辞書
        """
        G = self.to_digraph(graph)
        return nx.pagerank(G, alpha=alpha)
    
    def is_dag(self, graph: Graph) -> bool:
        """
        DAG（有向非巡回グラフ）かどうかをチェック
        
        Args:
            graph: 対象グラフ
        
        Returns:
            DAGならTrue
        """
        G = self.to_digraph(graph)
        return nx.is_directed_acyclic_graph(G)
    
    def topological_sort(self, graph: Graph) -> Optional[List[str]]:
        """
        トポロジカルソート
        
        Args:
            graph: 対象グラフ
        
        Returns:
            ソートされたノードIDリスト（DAGでない場合はNone）
        """
        G = self.to_digraph(graph)
        
        try:
            return list(nx.topological_sort(G))
        except nx.NetworkXUnfeasible:
            return None
    
    def strongly_connected_components(self, graph: Graph) -> List[set]:
        """
        強連結成分を取得
        
        Args:
            graph: 対象グラフ
        
        Returns:
            強連結成分のリスト
        """
        G = self.to_digraph(graph)
        return list(nx.strongly_connected_components(G))
    
    def weakly_connected_components(self, graph: Graph) -> List[set]:
        """
        弱連結成分を取得
        
        Args:
            graph: 対象グラフ
        
        Returns:
            弱連結成分のリスト
        """
        G = self.to_digraph(graph)
        return list(nx.weakly_connected_components(G))
    
    def ancestors(self, graph: Graph, node: Node) -> set:
        """
        祖先ノードを取得
        
        Args:
            graph: 対象グラフ
            node: 対象ノード
        
        Returns:
            祖先ノードIDの集合
        """
        G = self.to_digraph(graph)
        return nx.ancestors(G, node.instance_id)
    
    def descendants(self, graph: Graph, node: Node) -> set:
        """
        子孫ノードを取得
        
        Args:
            graph: 対象グラフ
            node: 対象ノード
        
        Returns:
            子孫ノードIDの集合
        """
        G = self.to_digraph(graph)
        return nx.descendants(G, node.instance_id)
    
    def critical_path(self, graph: Graph) -> Tuple[List[str], float]:
        """
        クリティカルパスを計算（DAGのみ）
        
        エッジのweight属性を遅延として使用
        
        Args:
            graph: 対象グラフ
        
        Returns:
            (クリティカルパス上のノードID, 総遅延)
        """
        G = self.to_digraph(graph)
        
        if not nx.is_directed_acyclic_graph(G):
            return ([], 0.0)
        
        # 最長パスを計算
        longest = nx.dag_longest_path(G, weight='delay')
        length = nx.dag_longest_path_length(G, weight='delay')
        
        return (longest, length)
