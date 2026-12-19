def connected_components(graph):
    neighbors = {}
    for vertex, adjacent in graph.items():
        neighbors.setdefault(vertex, [])
        for other in adjacent:
            neighbors[vertex].append(other)
            neighbors.setdefault(other, []).append(vertex)

    visited = set()
    components = []

    for start in neighbors:
        if start in visited:
            continue

        component = []
        stack = [start]
        visited.add(start)

        while stack:
            vertex = stack.pop()
            component.append(vertex)
            for other in neighbors[vertex]:
                if other not in visited:
                    visited.add(other)
                    stack.append(other)

        components.append(component)

    return components
