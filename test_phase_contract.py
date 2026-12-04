import json
import unittest
from unittest.mock import patch
from pathlib import Path

import sudoku_core as core


class TeachingContract(unittest.TestCase):
    def test_candidates_and_proof(self):
        grid = json.loads(Path("examples/demo_grid.json").read_text())
        self.assertEqual(core.get_candidates(grid, 0, 2)["candidates"], [1, 2, 4])
        self.assertEqual(
            core.get_candidates(grid, 0, 2, mode="global")["candidates"], [4]
        )
        all_global = core.get_candidates(grid, mode="global")
        self.assertEqual(all_global["cells"][0]["candidates"], [4])
        from smt_engine import get_cell_candidates

        self.assertEqual(
            get_cell_candidates(grid, 0, 2, witnessed=[1])["candidates"], [4]
        )
        step = core.get_next_step(grid)
        self.assertTrue(step["verification"]["rule_valid"])
        self.assertTrue(step["evidence"])
        self.assertNotIn("value", core.get_next_step(grid, hint=True))

    def test_unknown_and_revalidated_state(self):
        grid = json.loads(Path("examples/demo_grid.json").read_text())
        claim = dict(action="place", row=0, col=2, value=4)
        with patch.dict("os.environ", SUDOKU_TIMEOUT_MS="0"):
            result = core.verify_deduction(grid, claim)
            self.assertEqual(result["status"], "solver_unknown")
            self.assertIsNone(result["conclusion_valid"])
        state = dict(
            version=1,
            spec=dict(size=9, box_rows=3, box_cols=3),
            excluded=[dict(row=0, col=2, value=1)],
        )
        self.assertEqual(
            core.get_candidates(grid, 0, 2, candidate_state=state)["candidates"], [2, 4]
        )
        self.assertEqual(
            core.get_candidates([[0] * 9 for _ in grid], candidate_state=state)[
                "status"
            ],
            "invalid_state",
        )
        grid[0][2] = 4
        self.assertEqual(
            core.get_candidates(grid, candidate_state=state)["candidate_state"][
                "excluded"
            ],
            [],
        )

    def test_layout_extremes(self):
        for n, h, w in ((4, 2, 2), (6, 2, 3), (6, 3, 2), (9, 3, 3)):
            spec = dict(size=n, box_rows=h, box_cols=w)
            grid = [[0] * n for _ in range(n)]
            self.assertEqual(core.validate_grid(grid, spec=spec)["solution_count"], 2)
            grid[0] = list(range(n))
            grid[-1][-1] = n
            self.assertEqual(core.validate_grid(grid, spec=spec)["solution_count"], 2)
            grid[-1][-1] = 0
            grid[-1][0] = n
            self.assertEqual(
                core.validate_grid(grid, spec=spec)["status"], "unsatisfiable"
            )
            grid[0][0] = 1
            self.assertEqual(core.validate_grid(grid, spec=spec)["status"], "conflict")
            self.assertEqual(
                core.solve_grid(grid, spec=dict(size=n, box_rows=1, box_cols=n))[
                    "status"
                ],
                "invalid_format",
            )

    def test_hybrid_placement_adapter(self):
        rows = [
            "100007090",
            "030020008",
            "009600500",
            "005300900",
            "010080002",
            "600004000",
            "300000010",
            "040000007",
            "007000300",
        ]
        grid = [[int(d) for d in row] for row in rows]
        for _ in range(5):
            step = core.get_next_step(grid, mode="hybrid", placement_only=True)
            if step["rule_type"] == "smt_verification":
                self.assertEqual(step["verification"]["proof_scope"], "conclusion_only")
                self.assertIsNone(step["verification"]["rule_valid"])
                break
            grid = step["updated_grid"]
        else:
            self.fail("fixture did not exercise the verified fallback")


if __name__ == "__main__":
    unittest.main()
