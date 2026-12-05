"""Deterministic engineering control. Core produces answers; only independent grader scores them."""

import json
import time

from .dataset import cases
from .grader import score


def run():
    from sudoku_core import solve_grid

    for case in cases("standard480")[::2]:
        start = time.monotonic()
        result = solve_grid(
            case["grid"], spec={k: case[k] for k in ("size", "box_rows", "box_cols")}
        )
        elapsed = time.monotonic() - start
        grade = score(dict(case, task="solve"), {"solution": result.get("solution")})
        print(
            json.dumps(
                {
                    "condition": "R",
                    "puzzle_id": case["id"],
                    "task": "solve",
                    "grade": grade,
                    "elapsed_s": elapsed,
                }
            )
        )


if __name__ == "__main__":
    run()
