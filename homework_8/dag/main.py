def cycle_or_topological_sort(graph):
    visited = set()
    active = {}
    order = []

    for start in graph:
        if start in visited:
            continue

        visited.add(start)
        active[start] = 0
        stack = [(start, iter(graph[start]))]

        while stack:
            vertex, neighbors = stack[-1]

            for other in neighbors:
                if other in active:
                    cycle = [node for node, _ in stack[active[other]:]]
                    return "cycle", cycle + [other]

                if other not in visited:
                    visited.add(other)
                    active[other] = len(stack)
                    stack.append((other, iter(graph.get(other, []))))
                    break
            else:
                stack.pop()
                del active[vertex]
                order.append(vertex)

    order.reverse()
    return "order", order
