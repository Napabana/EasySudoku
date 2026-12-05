"""Seeded, newly generated MIT boards. Only public inputs enter the model prompt."""

import json
import random
from pathlib import Path

from reference_sudoku import solutions

from .grader import single_moves

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evals/datasets/pilot.json"
SEED = 612050


def generate():
    rng = random.Random(SEED)
    records = []
    for n, h, w in [(9, 3, 3), (4, 2, 2), (6, 2, 3), (6, 3, 2)]:
        counts = {}
        while sum(counts.values()) < (30 if n == 9 else 10):
            digits = rng.sample(range(1, n + 1), n)

            def permute(block, n=n):
                return [
                    i * block + j
                    for i in rng.sample(range(n // block), n // block)
                    for j in rng.sample(range(block), block)
                ]

            cols = permute(w)
            grid = [
                [digits[(r * w + r // h + c) % n] for c in cols] for r in permute(h)
            ]
            for p in rng.sample(range(n * n), rng.randint(n * n // 2, n * n)):
                r, c = divmod(p, n)
                v, grid[r][c] = grid[r][c], 0
                if len(solutions(grid, h, w)) != 1:
                    grid[r][c] = v
            tmp = [row[:] for row in grid]
            tier = "easy"
            while any(0 in row for row in tmp):
                available = list(single_moves(tmp, h, w))
                if not available:
                    tier = "hard"
                    break
                rule, _, _, r, c, v = min(
                    available, key=lambda m: m[0] != "naked_single"
                )
                if rule == "hidden_single":
                    tier = "medium"
                tmp[r][c] = v
            if n == 9 and counts.get(tier, 0) >= 10:
                continue
            counts[tier] = counts.get(tier, 0) + 1
            records.append(
                {
                    "id": f"{n}-{h}x{w}-{tier}-{counts[tier]:02}",
                    "size": n,
                    "box_rows": h,
                    "box_cols": w,
                    "difficulty": tier,
                    "grid": grid,
                }
            )
    return records


def cases(suite):
    boards = json.loads(DATA.read_text())
    nine = [b for b in boards if b["size"] == 9]
    if suite == "smoke":
        return [dict(next(b for b in nine if b["difficulty"] == "easy"), task="solve")]
    if suite == "dialogue":
        return [
            dict(next(b for b in nine if b["difficulty"] == "easy"), task="dialogue")
        ]
    if suite == "small":
        return [
            dict(b, task=t) for b in boards if b["size"] != 9 for t in ("solve", "step")
        ]
    if suite == "edge":
        first = dict(next(b for b in boards if b["size"] == 4), task="solve")
        full = solutions(first["grid"], 2, 2, 1)[0]
        return [
            dict(first, id=label, grid=g, difficulty=label)
            for label, g in (
                ("completed", full),
                ("multi", [[0] * 4 for _ in range(4)]),
                ("conflict", [[1, 1, 0, 0]] + [[0] * 4 for _ in range(3)]),
                (
                    "unsatisfiable",
                    [[0, 1, 2, 3], [4, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
                ),
                ("invalid", [[0]]),
            )
        ]
    if suite == "verification":
        items = json.loads((ROOT / "examples/rule_cases.json").read_text())
        out = []
        for i, item in enumerate(items):
            for valid in (True, False):
                claim = dict(item["claim"])
                if not valid:
                    claim["evidence"] = {}
                out.append(
                    {
                        "id": f"witness-{i}-{int(valid)}",
                        "size": 9,
                        "box_rows": 3,
                        "box_cols": 3,
                        "grid": item["grid"],
                        "claim": claim,
                        "task": "verify",
                        "difficulty": claim["rule_type"],
                        "labels": {"conclusion_valid": True, "rule_valid": valid},
                    }
                )
        template = dict(out[0])
        good = template["claim"]

        def extra(label, grid, claim, conclusion, rule):
            out.append(
                dict(
                    template,
                    id=label,
                    grid=grid,
                    claim=claim,
                    difficulty=label,
                    labels={"conclusion_valid": conclusion, "rule_valid": rule},
                )
            )

        extra(
            "wrong-digit",
            template["grid"],
            dict(good, value=good["value"] % 9 + 1),
            False,
            False,
        )
        extra(
            "unknown-rule",
            template["grid"],
            dict(good, rule_type="unlisted_rule"),
            True,
            None,
        )
        extra("multi-not-forced", [[0] * 9 for _ in range(9)], good, False, False)
        extra(
            "already-placed",
            template["grid"],
            dict(good, row=0, col=1, value=2),
            False,
            False,
        )
        extra(
            "no-op-elimination",
            template["grid"],
            dict(good, action="eliminate", row=0, col=0, value=2),
            False,
            False,
        )
        duplicate = [row[:] for row in template["grid"]]
        duplicate[0][0] = duplicate[0][1]
        extra("inconsistent-givens", duplicate, good, None, None)
        extra("malformed-grid", [[1]], good, None, None)
        demo = json.loads((ROOT / "examples/demo_grid.json").read_text())
        demo[0][2] = 1
        extra("unsatisfiable", demo, good, None, None)
        item = dict(
            template,
            id="invalid-candidate-state",
            candidate_state={"version": -1},
            labels={"conclusion_valid": None, "rule_valid": None},
        )
        out.append(item)
        pair = items[2]["claim"]
        cells = pair["evidence"]["cells"]
        for label, points in (
            ("duplicate-evidence", [cells[0], cells[0]]),
            ("cross-unit-evidence", [cells[0], {"row": 1, "col": 0}]),
        ):
            extra(
                label,
                items[2]["grid"],
                dict(pair, evidence=dict(pair["evidence"], cells=points)),
                True,
                False,
            )
        blank = [[0] * 9 for _ in range(9)]
        extra("wrong-elimination", blank, dict(pair), False, False)
        unknown = dict(
            out[0],
            id="solver-unknown",
            prior_status="solver_unknown",
            labels={
                "conclusion_valid": True,
                "rule_valid": True,
                "prior_proved": False,
            },
        )
        out.append(unknown)
        return out
    if suite == "ocr":
        return [
            {
                "id": "synthetic-demo",
                "size": 9,
                "box_rows": 3,
                "box_cols": 3,
                "difficulty": "synthetic",
                "task": "ocr",
                "grid": json.loads((ROOT / "examples/demo_grid.json").read_text()),
                "image": "examples/demo_sudoku.png",
            }
        ]
    if suite == "standard480":
        return [dict(b, task=t) for b in nine for t in ("solve", "step")]
    selected = [b for b in nine if int(b["id"][-2:]) <= 4]
    teaching = [dict(b, task="step") for b in selected]
    full = [dict(b, task="solve") for b in selected if int(b["id"][-2:]) <= 2]
    verify_ids = {
        "witness-0-1",
        "witness-2-1",
        "witness-5-0",
        "wrong-digit",
        "unknown-rule",
        "multi-not-forced",
        "wrong-elimination",
        "duplicate-evidence",
        "cross-unit-evidence",
        "unsatisfiable",
        "inconsistent-givens",
        "solver-unknown",
    }
    return teaching + full + [c for c in cases("verification") if c["id"] in verify_ids]


if __name__ == "__main__":
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_bytes((json.dumps(generate(), separators=(",", ":")) + "\n").encode())
