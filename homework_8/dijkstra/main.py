from heapq import heappop, heappush
from itertools import count


def dijkstra(graph, start):
    distances = {}
    for vertex, edges in graph.items():
        distances[vertex] = float("inf")
        for other, weight in edges:
            if weight < 0:
                raise ValueError("edge weights must be non-negative")
            distances[other] = float("inf")

    if start not in distances:
        raise ValueError("start vertex is not in the graph")

    distances[start] = 0
    order = count()
    queue = [(0, next(order), start)]

    while queue:
        distance, _, vertex = heappop(queue)
        if distance != distances[vertex]:
            continue

        for other, weight in graph.get(vertex, []):
            candidate = distance + weight
            if candidate < distances[other]:
                distances[other] = candidate
                heappush(queue, (candidate, next(order), other))

    return distances
