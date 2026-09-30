def shortest_prerequisite_path(edges: dict[int, list[int]], start: int, target: int) -> list[int]:
    """Unweighted BFS used when Neo4j is unavailable in a test."""
    queue, visited = [(start, [start])], {start}
    while queue:
        node, path = queue.pop(0)
        if node == target:
            return path
        for next_node in edges.get(node, []):
            if next_node not in visited:
                visited.add(next_node)
                queue.append((next_node, path + [next_node]))
    return []
