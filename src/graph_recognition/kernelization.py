# TODO it seems that what I'm trying to do in this file so far is already covered in networkx by
#   the core submodule
"""
Anthony Labarre © 2026

Implementation of some reduction rules for kernelization. The goal is to reduce the size of a graph
without changing the core properties to be checked in the hope that it will reduce the running time
of the recognizers we want to run on them. For instance, vertices of degree 0 or 1 have no
influence on the bipartiteness, planarity, or chordality of a graph, so before we run the
corresponding recognizers, we can delete them.

Use these rules with caution nonetheless: our recognizers are decorated with lru_cache and do not
expect the graph to change. These rules are best applied on copies, or on temporary graphs that we
are forced to build anyway (example: is_wing_triangulated). Use the kernelize function if you don't
mind modifying your graph, or the kernel function if you want to obtain a modified copy.

"""
# Imports -----------------------------------------------------------------------------------------
# ----- Standard imports --------------------------------------------------------------------------
from typing import Iterable, Callable

# ----- Third-party imports -----------------------------------------------------------------------
from networkx import Graph


# Functions ---------------------------------------------------------------------------------------
def kernelize(graph: Graph, reduction_rules: Iterable[Callable]) -> None:
    """
    Applies all reduction rules to the graph until it is no longer possible.

    :param graph:
    :param reduction_rules:
    :return:
    """
    while True:
        changed = False
        for rule in reduction_rules:
            changed = changed or rule(graph)
        if not changed:
            return


def kernel(graph: Graph, reduction_rules: Iterable[Callable]) -> Graph:
    """
    Same as kernelize, but returns a modified copy of the graph instead of modifying the graph.

    :param graph:
    :param reduction_rules:
    :return:
    """
    graph_copy = graph.copy()
    kernelize(graph_copy, reduction_rules)
    return graph_copy


# Reduction rules ---------------------------------------------------------------------------------
def remove_vertices_of_degree_k(graph: Graph, k: int) -> bool:
    """
    Removes all vertices of degree k from graph. Returns True if a change occurred,
    False otherwise.

    :param graph:
    :param k:
    :return:
    """
    # note: do NOT use misc_algo.number_of_nodes here: we want to force the recomputation
    old_size = graph.number_of_nodes()
    graph.remove_nodes_from({v for v, d in graph.degree if d == k})
    return graph.number_of_nodes() != old_size


def remove_vertices_of_degree_1(graph: Graph, repeat=False) -> bool:
    """
    Removes all vertices of degree 1 from graph. If repeat is True, repeats the operation until no
    vertex of degree 1 remains in the graph (which is not guaranteed otherwise, since removing a
    leaf with a neighbor of degree 2 doesn't change the number of leaves).

    >>> import networkx; G = networkx.path_graph(10); sorted(map(sorted, G.edges()))
    [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 8], [8, 9]]
    >>> _ = remove_vertices_of_degree_1(G); sorted(map(sorted, G.edges()))
    [[1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 8]]
    >>> _ = remove_vertices_of_degree_1(G, repeat=True); sorted(map(sorted, G.edges()))
    []

    :param repeat:
    :param graph:
    :return:
    """
    if not repeat:
        return remove_vertices_of_degree_k(graph, 1)

    # note: do NOT use misc_algo.number_of_nodes here: we want to force the recomputation
    old_size = graph.number_of_nodes()
    stack = [v for v, d in graph.degree if d == 1]
    while stack:
        # retrieve next leaf and its neighbor
        leaf = stack.pop()
        if leaf in graph:  # may be False because of previous removals
            neighbor = set(graph.neighbors(leaf)).pop()

            # neighbor is also a leaf: delete it now
            if graph.degree(neighbor) == 1:
                graph.remove_node(neighbor)

            # neighbor will be a leaf after removing the current one: push it onto the stack
            elif graph.degree(neighbor) == 2:
                stack.append(neighbor)

            graph.remove_node(leaf)

    # note: do NOT use misc_algo.number_of_nodes here: we want to force the recomputation
    return graph.number_of_nodes() != old_size
