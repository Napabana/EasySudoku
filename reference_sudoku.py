"""Test-only independent MRV backtracking oracle; no production imports."""


def solutions(grid, h, w, limit=2, forbidden=None):
    n = len(grid)
    digits = set(range(1, n + 1))
    cells = [r[:] for r in grid]
    rows = [set() for _ in cells]
    cols = [set() for _ in cells]
    boxes = [set() for _ in cells]
    empty = []
    for r, row in enumerate(cells):
        for c, d in enumerate(row):
            box = (r // h) * (n // w) + c // w
            if not d:
                empty.append((r, c, box))
            elif d in rows[r] | cols[c] | boxes[box]:
                return []
            else:
                for unit in (rows[r], cols[c], boxes[box]):
                    unit.add(d)
    found = []

    def visit(todo):
        if not todo:
            found.append([row[:] for row in cells])
            return
        options = []
        for r, c, b in todo:
            ds = digits - rows[r] - cols[c] - boxes[b]
            if forbidden and (r, c) == forbidden[:2]:
                ds.discard(forbidden[2])
            options.append((len(ds), r, c, b, ds))
        _, r, c, b, ds = min(options)
        rest = [p for p in todo if p != (r, c, b)]
        for d in sorted(ds):
            cells[r][c] = d
            for unit in (rows[r], cols[c], boxes[b]):
                unit.add(d)
            visit(rest)
            for unit in (rows[r], cols[c], boxes[b]):
                unit.remove(d)
            cells[r][c] = 0
            if len(found) >= limit:
                break

    visit(empty)
    return found
