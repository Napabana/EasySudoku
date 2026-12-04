"""Bounded candidate implication searches. Literals are (row, column, digit)."""

from collections import defaultdict, deque
from itertools import combinations
import os
import time


class SearchLimit(Exception):
    pass


def bound(check):
    depth = max(3, min(30, int(os.getenv("SUDOKU_CHAIN_DEPTH", "9"))))
    remaining = int(os.getenv("SUDOKU_CHAIN_NODES", "30000"))
    end = time.monotonic() + float(os.getenv("SUDOKU_CHAIN_MS", "800")) / 1000

    def tick():
        nonlocal remaining
        check()
        remaining -= 1
        if remaining < 0 or time.monotonic() > end:
            raise SearchLimit()

    return depth, tick


def graph(board, marks):
    strong = defaultdict(dict)
    weak = defaultdict(dict)

    def connect(nodes, source):
        for a, b in combinations(nodes, 2):
            weak[a][b] = weak[b][a] = source
            if len(nodes) == 2:
                strong[a][b] = strong[b][a] = source

    for p, ds in marks.items():
        connect([(*p, d) for d in sorted(ds)], dict(cell=list(p)))
    for kind, units in board.units.items():
        for i, unit in enumerate(units):
            for d in sorted(board.digits):
                connect(
                    [(*p, d) for p in unit if d in marks.get(p, ())],
                    dict(unit_type=kind, unit_index=i),
                )
    return strong, weak


def link(a, b, kind, source):
    return dict(start=list(a), end=list(b), kind=kind, source=source)


def advanced(rule, board, marks, check):
    depth, tick = bound(check)
    if rule in ("y_wing", "xy_chain"):
        for p, ds in marks.items():
            if len(ds) != 2:
                continue
            for z in sorted(ds):
                other = next(iter(ds - {z}))
                queue = deque([([p], other, [])])
                while queue:
                    path, d, links = queue.popleft()
                    tick()
                    for q in sorted(board.peers[path[-1]]):
                        pair = marks.get(q, ())
                        if q in path or len(pair) != 2 or d not in pair:
                            continue
                        nxt = next(iter(pair - {d}))
                        new = path + [q]
                        edges = links + [
                            dict(start=list(path[-1]), end=list(q), shared=d)
                        ]
                        if (
                            nxt == z
                            and len(new) >= 3
                            and (len(new) == 3 if rule == "y_wing" else len(new) >= 4)
                        ):
                            targets = board.peers[p] & board.peers[q] - set(new)
                            changes = [
                                (v, z) for v in sorted(targets) if z in marks.get(v, ())
                            ]
                            if changes:
                                yield (
                                    "eliminate",
                                    changes,
                                    dict(
                                        cells=list(map(list, new)),
                                        pairs=[sorted(marks[v]) for v in new],
                                        links=edges,
                                        digits=[z],
                                    ),
                                )
                        if nxt != z and len(new) < (3 if rule == "y_wing" else depth):
                            queue.append((new, nxt, edges))
        return
    strong, weak = graph(board, marks)
    if rule == "simple_coloring":
        visited = set()
        for start in sorted(strong):
            if start in visited:
                continue
            d = start[2]
            color = {start: 0}
            edges = []
            queue = deque([start])
            while queue:
                a = queue.popleft()
                tick()
                for b, source in strong[a].items():
                    if b[2] != d or b in color:
                        continue
                    color[b] = 1 - color[a]
                    queue.append(b)
                    edges.append(link(a, b, "strong", source))
            visited.update(color)
            if len(color) < 3:
                continue
            groups = [sorted(x for x in color if color[x] == t) for t in (0, 1)]
            evidence = dict(
                colors=[[list(x) for x in group] for group in groups],
                links=edges,
                digits=[d],
            )
            for group in groups:
                conflict = next(
                    ((a, b) for a, b in combinations(group, 2) if b in weak[a]), None
                )
                if conflict:
                    yield (
                        "eliminate",
                        [(x[:2], d) for x in group],
                        dict(evidence, conflict=list(map(list, conflict))),
                    )
            for p in marks:
                v = (*p, d)
                if (
                    d in marks[p]
                    and v not in color
                    and all(any(x in weak[v] for x in group) for group in groups)
                ):
                    yield "eliminate", [(p, d)], dict(evidence, trap=list(v))
        return
    # From false use a strong edge; from true use a weak edge. Each path
    # carries the premise and every implication needed to replay its proof.
    for start in sorted(strong):
        for premise in (False, True):
            queue = deque([(start, premise, [], {start})])
            reached = {(start, premise)}
            while queue:
                a, truth, edges, path = queue.popleft()
                tick()
                if len(edges) >= depth:
                    continue
                neighbours = weak[a] if truth else strong[a]
                for b, source in neighbours.items():
                    new = edges + [link(a, b, "weak" if truth else "strong", source)]
                    if premise and truth and b == start and len(new) >= 3:
                        yield (
                            "eliminate",
                            [(start[:2], start[2])],
                            dict(premise="true", links=new, contradiction=list(start)),
                        )
                    if b in path or (b, not truth) in reached:
                        continue
                    reached.add((b, not truth))
                    if not premise and not truth and b[2] == start[2] and len(new) >= 3:
                        common = board.peers[start[:2]] & board.peers[b[:2]]
                        changes = [
                            (p, b[2])
                            for p in sorted(common)
                            if b[2] in marks.get(p, ()) and (*p, b[2]) not in path
                        ]
                        if changes:
                            yield (
                                "eliminate",
                                changes,
                                dict(
                                    premise="false",
                                    links=new,
                                    endpoints=[list(start), list(b)],
                                ),
                            )
                    queue.append((b, not truth, new, path | {b}))


def replay_aic(board, marks, target, digit, evidence):
    """Validate each supplied inference, including its unit/cell justification."""
    if not isinstance(evidence, dict):
        return False
    edges = evidence.get("links")
    if not isinstance(edges, list) or not 3 <= len(edges) <= min(
        30, int(os.getenv("SUDOKU_CHAIN_DEPTH", "9"))
    ):
        return False
    premise = evidence.get("premise")
    if premise not in ("true", "false"):
        return False
    strong, weak = graph(board, marks)
    truth = premise == "true"
    path = []
    for i, edge in enumerate(edges):
        if not isinstance(edge, dict) or set(edge) != {
            "start",
            "end",
            "kind",
            "source",
        }:
            return False
        nodes = [edge[k] for k in ("start", "end")]
        if any(
            not isinstance(v, list) or len(v) != 3 or any(type(x) is not int for x in v)
            for v in nodes
        ):
            return False
        a, b = map(tuple, nodes)
        if i == 0:
            path.append(a)
        if a != path[-1] or edge["kind"] != ("weak" if truth else "strong"):
            return False
        neighbours = (weak if truth else strong)[a]
        if b not in neighbours or not same_source(neighbours[b], edge["source"]):
            return False
        if b in path and not (
            i == len(edges) - 1 and premise == "true" and b == path[0]
        ):
            return False
        path.append(b)
        truth = not truth
    start, end = path[0], path[-1]
    if premise == "true":
        return (
            set(evidence) == {"premise", "links", "contradiction"}
            and not truth
            and start == end == (*target, digit)
            and same_source(evidence["contradiction"], list(start))
        )
    return (
        set(evidence) == {"premise", "links", "endpoints"}
        and truth
        and start[2] == end[2] == digit
        and same_source(evidence["endpoints"], [list(start), list(end)])
        and target in board.peers[start[:2]] & board.peers[end[:2]]
        and (*target, digit) not in path
    )


def same_source(a, b):
    import json

    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
