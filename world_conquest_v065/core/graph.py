"""Pure graph helpers for the World Conquest province network."""


def build_adjacency(territory_names, connections):
    """Build symmetric neighbour lists, ignoring duplicate edges safely."""
    names = set(territory_names)
    result = {name: [] for name in names}
    seen = set()
    for a, b in connections:
        if a not in names or b not in names or a == b:
            continue
        edge = tuple(sorted((a, b)))
        if edge in seen:
            continue
        seen.add(edge)
        result[a].append(b)
        result[b].append(a)
    for values in result.values():
        values.sort()
    return result


def validate_graph(territory_names, connections):
    """Return graph integrity issues as strings (empty means valid)."""
    names = set(territory_names)
    issues = []
    seen = set()
    for a, b in connections:
        if a not in names or b not in names:
            issues.append(f"Unknown endpoint: {a} — {b}")
        elif a == b:
            issues.append(f"Self connection: {a}")
        edge = tuple(sorted((a, b)))
        if edge in seen:
            issues.append(f"Duplicate connection: {a} — {b}")
        seen.add(edge)
    return issues
