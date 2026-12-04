"""Deterministic release corpus, generated here from standard Latin completions (MIT)."""

import json
import random
import statistics
import time
from collections import Counter
from pathlib import Path

from reference_sudoku import solutions
import sudoku_core as core


def corpus(n, h, w, count):
    rng = random.Random(2806 + n + h)
    for index in range(count):
        digits = list(range(1, n + 1))
        rng.shuffle(digits)
        grid = [[digits[(r * w + r // h + c) % n] for c in range(n)] for r in range(n)]
        order = list(range(n * n))
        rng.shuffle(order)
        for pos in order[: int(n * n * (0.35, 0.55, 0.88)[index % 3])]:
            r, c = divmod(pos, n)
            value = grid[r][c]
            grid[r][c] = 0
            if len(solutions(grid, h, w)) != 1:
                grid[r][c] = value
        yield grid


def run():
    report = []
    for n, h, w, count in ((4, 2, 2, 10), (6, 2, 3, 10), (6, 3, 2, 10), (9, 3, 3, 30)):
        spec = dict(size=n, box_rows=h, box_cols=w)
        puzzles = list(corpus(n, h, w, count))
        assert len({str(g) for g in puzzles}) == count
        for mode in ("logic_only", "hybrid"):
            times = []
            counts = Counter()
            solved = 0
            budgets = Counter()
            for start in puzzles:
                (expected,) = solutions(start, h, w)
                assert core.solve_grid(start, spec=spec)["solution"] == expected
                state = None
                grid = start
                seen = set()
                t = time.perf_counter()
                while grid != expected:
                    snapshot = json.dumps([grid, state], sort_keys=True)
                    assert snapshot not in seen
                    seen.add(snapshot)
                    step = core.get_next_step(
                        grid, spec=spec, candidate_state=state, mode=mode
                    )
                    budgets.update(step.get("budget_exhausted", []))
                    if step["status"] == "no_deduction_found":
                        break
                    assert step["status"] == "deduction_found", step
                    assert step["verification"]["verified"]
                    counts[step["rule_type"]] += 1
                    for move in step["placements"] + step["eliminations"]:
                        r, c, d = (move[k] for k in ("row", "col", "value"))
                        assert not grid[r][c] and (expected[r][c] == d) == (
                            step["action"] == "place"
                        )
                    new = step["updated_grid"]
                    assert all(
                        not d or new[r][c] == d
                        for r, row in enumerate(grid)
                        for c, d in enumerate(row)
                    )
                    grid, state = new, step["candidate_state"]
                solved += grid == expected
                times.append(time.perf_counter() - t)
            assert mode != "hybrid" or solved == count
            item = dict(
                spec=spec,
                mode=mode,
                count=count,
                solved=solved,
                rules=counts,
                budget_exhausted=budgets,
                p50=round(statistics.median(times), 3),
                p95=round(sorted(times)[int(0.95 * count + 0.999) - 1], 3),
            )
            print(json.dumps(item), flush=True)
            report.append(item)
    return report


if __name__ == "__main__":
    run()
