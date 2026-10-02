"""
Anthony Labarre © 2026

Implementation of a graph as adjacency dictionaries of roaring bitmaps. The class features the bare
minimum for being compatible with the algorithms I need to run (mine or networkx's), so don't hope
for full compatibility yet.

"""
from typing import Iterable, Self

from pyroaring import BitMap


class HalfAdjacencyMatrix:
    """
    Implementation of an undirected, unweighted graph as an adjacency dictionary of roaring
    bitmaps.

    Nodes **must** be integers. Loops are supported, parallel edges are ignored.
    """

    def __init__(self, edge_data=None) -> None:
        """
        Initializes the relevant data structures.
        """
        self.num_edges = 0
        self.num_nodes = 0
        self._adj = dict()  # name chosen to be compatible with networkx
        self.nodes = self._adj  # for nx algorithms that need to access this field
        if edge_data is not None:
            self.add_edges_from(edge_data)

    # Node-related methods ------------------------------------------------------------------------
    def add_node(self, node: int):
        """
        Adds a node to the graph.

        :param node:
        :return:
        """
        if node not in self._adj:
            self.num_nodes += 1
            self._adj[node] = BitMap()

    def add_nodes_from(self, nbunch: Iterable[int]) -> None:
        """
        Adds all nodes from nbunch to the graph.

        :param nbunch:
        :return:
        """
        for node in nbunch:
            self.add_node(node)

    def degree(self):
        """
        Returns a pairing of all nodes to their degree.

        :return:
        """
        for node in self._adj:
            yield node, len(self._adj[node])

    def neighbors(self, v: int):
        """
        Returns the neighbors of vertex v.


        >>> G = HalfAdjacencyMatrix()
        >>> G.add_edges_from([(0, 1), (1, 2), (2, 3), (3, 4)])
        >>> sorted(G.neighbors(2))
        [1, 3]

        :param v:
        :return:
        """
        return self._adj[v]

#        for u in self._adj[v]:
#            yield u

    def non_neighbors(self, v: int):
        """
        Returns the non-neighbors of vertex v (except v itself).

        >>> G = HalfAdjacencyMatrix()
        >>> G.add_edges_from([(0, 1), (1, 2), (2, 3), (3, 4)])
        >>> sorted(G.non_neighbors(2))
        [0, 4]

        :param v:
        :return:
        """
        for x in BitMap(self._adj).difference(self._adj[v]).difference(BitMap([v])):
            yield x

    def number_of_nodes(self) -> int:
        """
        Returns the number of nodes in the graph.

        :return:
        """
        return self.num_nodes

    def __iter__(self):
        """
        Allows iterating over the graph's nodes (i.e.: "for node in graph")

        :return:
        """
        for node in self._adj:
            yield node

    def __getitem__(self, v: int):
        """
        Allows access to v's neighbors with brackets (i.e.: graph[v]).

        >>> G = HalfAdjacencyMatrix()
        >>> G.add_edges_from([[0,1], [1,2], [2,3], [3,0]])
        >>> G[0] == G[2]
        True
        >>> G[0] == G[3]
        False

        :param v:
        :return:
        """
        # note: I would yield elements, but some networkx algorithms test len(G[v]), so we need to
        # return something that can support len()
        return self._adj[v]

    def __len__(self):
        """
        Returns the number of nodes in the graph.

        :return:
        """
        return self.num_nodes

    # Edge-related methods ------------------------------------------------------------------------
    def add_edge(self, u: int, v: int) -> None:
        """
        Adds an edge between vertices u and v, adding missing nodes along the way. No error is
        raised if edge already exists.

        :param u:
        :param v:
        :return:
        """
        for node in (u, v):
            if node not in self._adj:
                self.add_nodes_from([node])

        if u not in self._adj[v]:
            self.num_edges += 1
            self._adj[u].add(v)
            self._adj[v].add(u)

    # TODO (minor) how to write Iterable[int, int]?
    def add_edges_from(self, ebunch: Iterable) -> None:
        """
        Adds a bunch of edges to the graph.

        :param ebunch:
        :return:
        """
        for u, v in ebunch:
            self.add_edge(u, v)

    def edges(self):
        """
        Generates all edges in the graph.

        >>> G = HalfAdjacencyMatrix()
        >>> G.add_edges_from([(0, 1), (1, 2), (2, 3), (3, 4)])
        >>> sorted(map(sorted, G.edges()))
        [['0', '1'], ['1', '2'], ['2', '3'], ['3', '4']]

        :return:
        """
        # each edge is stored twice, so be careful to yield them only once; we decide to only
        # return edges (u, v) with u < v
        # note : some nx algorithms use arbitrary_element and force me to return an edge set
        # instead of my initial intention below:
        '''
        for u in self._adj:
            for v in self._adj:
                if u < v:  # TODO what about loops? <= ? make sure that does not create issues
                    yield u, v
        '''
        return {(u, v) for u in self._adj for v in self._adj[u] if u < v}

    def has_edge(self, u: int, v: int) -> bool:
        """
        Returns True if the edge between u and v is in the graph.

        :param u:
        :param v:
        :return:
        """
        return v in self._adj and u in self._adj[v]

    def number_of_edges(self) -> int:
        """
        Returns the number of edges in the graph.

        :return:
        """
        return self.num_edges

    def number_of_selfloops(self) -> int:
        """
        Returns the number of edges of the form (u, u) in the graph.

        :return:
        """
        return sum(i in self._adj[i] for i in self._adj)

    # the following are needed by networkx.is_bipartite:
    @staticmethod
    def is_directed() -> bool:
        """
        Returns False since we don't allow directed graphs.

        :return:
        """
        return False

    def size(self) -> int:
        """
        Returns the number of edges in the graph.

        :return:
        """
        return self.number_of_edges()

    # Miscellaneous -------------------------------------------------------------------------------
    def subgraph(self, nbunch: Iterable[int]) -> Self:
        """
        Returns the subgraph induced by nbunch.

        :param nbunch:
        :return:
        """
        nodes = BitMap(nbunch)
        result = self.__class__()
        result.add_nodes_from(nodes)
        for u in nodes:
            neighbors_to_add = self.neighbors(u) & nodes#).difference(BitMap([u]))
            result.add_edges_from((u, v) for v in neighbors_to_add if u < v)

        return result

    @staticmethod
    def is_multigraph() -> bool:
        """

        :return:
        """
        return False


