"""Generate witnesses from current pencil marks, independent of the SMT model."""

from itertools import combinations
from chains import advanced


RULES = (
    "naked_single",
    "hidden_single",
    "naked_pair",
    "pointing",
    "claiming",
    "hidden_pair",
    "naked_triple",
    "x_wing",
    "y_wing",
    "swordfish",
    "simple_coloring",
    "xy_chain",
    "aic",
)


def cell(p):
    return dict(row=p[0], col=p[1])


def patterns(rule, board, marks, budget):
    if rule in ("y_wing", "simple_coloring", "xy_chain", "aic"):
        yield from advanced(rule, board, marks, budget)
        return
    if rule == "naked_single":
        for p, ds in marks.items():
            if len(ds) == 1:
                d = next(iter(ds))
                yield "place", [(p, d)], dict(cells=[cell(p)], digits=[d])
        return
    for kind, units in board.units.items():
        for index, unit in enumerate(units):
            budget()
            group = [p for p in unit if p in marks]
            evidence = dict(unit_type=kind, unit_index=index)
            if rule == "hidden_single":
                for d in sorted(board.digits):
                    positions = [p for p in group if d in marks[p]]
                    if len(positions) == 1:
                        yield (
                            "place",
                            [(positions[0], d)],
                            dict(
                                evidence, cells=list(map(cell, positions)), digits=[d]
                            ),
                        )
            if rule == "naked_pair":
                for pair in combinations((p for p in group if len(marks[p]) == 2), 2):
                    ds = marks[pair[0]]
                    if ds == marks[pair[1]]:
                        changes = [
                            (p, d)
                            for p in group
                            if p not in pair
                            for d in sorted(marks[p] & ds)
                        ]
                        if changes:
                            yield (
                                "eliminate",
                                changes,
                                dict(
                                    evidence,
                                    cells=list(map(cell, pair)),
                                    digits=sorted(ds),
                                ),
                            )

            if rule in ("pointing", "claiming") and (kind == "box") == (
                rule == "pointing"
            ):
                for d in sorted(board.digits):
                    ps = [p for p in group if d in marks[p]]
                    if len(ps) < 2:
                        continue
                    for dest in ("row", "col") if kind == "box" else ("box",):
                        for j, target in enumerate(board.units[dest]):
                            if set(ps) <= set(target):
                                changes = [
                                    (p, d)
                                    for p in target
                                    if p not in unit and d in marks.get(p, ())
                                ]
                                if changes:
                                    yield (
                                        "eliminate",
                                        changes,
                                        dict(
                                            evidence,
                                            cells=list(map(cell, ps)),
                                            digits=[d],
                                            cover_type=dest,
                                            cover_index=j,
                                        ),
                                    )
            if rule == "hidden_pair":
                support = {d: [p for p in group if d in marks[p]] for d in board.digits}
                for a, b in combinations(sorted(support), 2):
                    ps = support[a]
                    if len(ps) == 2 and ps == support[b]:
                        changes = [
                            (p, d) for p in ps for d in sorted(marks[p] - {a, b})
                        ]
                        if changes:
                            yield (
                                "eliminate",
                                changes,
                                dict(
                                    evidence, cells=list(map(cell, ps)), digits=[a, b]
                                ),
                            )
            if rule == "naked_triple":
                for ps in combinations(
                    (p for p in group if 2 <= len(marks[p]) <= 3), 3
                ):
                    ds = set.union(set(), *(marks[p] for p in ps))
                    if len(ds) == 3:
                        changes = [
                            (p, d)
                            for p in group
                            if p not in ps
                            for d in sorted(marks[p] & ds)
                        ]
                        if changes:
                            yield (
                                "eliminate",
                                changes,
                                dict(
                                    evidence,
                                    cells=list(map(cell, ps)),
                                    digits=sorted(ds),
                                ),
                            )
    if rule in ("x_wing", "swordfish"):
        width = 2 if rule == "x_wing" else 3
        for axis, kind in enumerate(("row", "col")):
            for d in sorted(board.digits):
                support = {
                    i: {p[1 - axis] for p in unit if d in marks.get(p, ())}
                    for i, unit in enumerate(board.units[kind])
                }
                for bases in combinations(
                    [i for i in support if 2 <= len(support[i]) <= width], width
                ):
                    covers = set.union(*(support[i] for i in bases))
                    if len(covers) != width:
                        continue
                    changes = [
                        (p, d)
                        for p in marks
                        if p[axis] not in bases
                        and p[1 - axis] in covers
                        and d in marks[p]
                    ]
                    if changes:
                        yield (
                            "eliminate",
                            changes,
                            dict(
                                base_type=kind,
                                bases=list(bases),
                                covers=sorted(covers),
                                digits=[d],
                            ),
                        )
