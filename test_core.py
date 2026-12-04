import json
import unittest
from copy import deepcopy
from pathlib import Path

import sudoku_core as core


def fixture(name):
    return json.loads((Path(__file__).parent / "examples" / (name + "_grid.json")).read_text())


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.solution = fixture("expected")
        self.grid = fixture("demo")

    def claim(self, grid, action, r, c, value, **rule):
        return core.verify_deduction(grid, dict(action=action, row=r, col=c, value=value, **rule))

    def test_board_states(self):
        for value in (True, 1.0, "1", -1, 10):
            grid = deepcopy(self.grid)
            grid[0][0] = value
            self.assertEqual(core.validate_grid(grid)["status"], "invalid_format")
        self.assertEqual(core.get_candidates([[1]])["status"], "invalid_format")
        grid = deepcopy(self.grid)
        grid[0][2] = grid[0][0]
        report = core.validate_grid(grid)
        self.assertEqual(report["status"], "conflict")
        self.assertEqual({c["unit_type"] for c in report["conflicts"]}, {"row", "box"})
        self.assertEqual(core.get_candidates(grid)["status"], "conflict")
        grid[0][2] = 1
        self.assertEqual(core.solve_grid(grid)["status"], "unsatisfiable")
        self.assertFalse(self.claim(grid, "place", 0, 3, 6)["verified"])
        self.assertEqual(core.solve_grid(self.grid)["solution"], self.solution)
        self.assertTrue(core.validate_grid(self.grid)["is_unique"])

    def test_steps_and_candidates(self):
        grid = deepcopy(self.solution)
        grid[0][0] = 0
        self.assertEqual(core.get_candidates(grid)["cells"][0]["candidates"], [5])
        self.assertEqual(core.get_candidates(grid, 0, 1)["status"], "filled_cell")
        self.assertEqual(core.get_candidates(grid, 0)["status"], "invalid_format")
        self.assertTrue(core.get_next_step(grid)["verification"]["verified"])
        self.assertEqual(core.get_next_step(self.solution)["status"], "no_deduction_found")
        for rule in [dict(rule_type="naked_single"),
                     dict(rule_type="hidden_single", unit_type="col", unit_index=0)]:
            self.assertTrue(self.claim(grid, "place", 0, 0, 5, **rule)["verified"])
        for rule in [dict(rule_type="hidden_single", unit_type="row", unit_index=8),
                     dict(rule_type="naked_single")]:
            board, c, v = (grid, 0, 5) if rule["rule_type"] == "hidden_single" else (self.grid, 2, 4)
            proof = self.claim(board, "place", 0, c, v, **rule)
            self.assertTrue(proof["conclusion_valid"])
            self.assertFalse(proof["rule_valid"])
            self.assertFalse(proof["verified"])
        proof = self.claim(grid, "place", 0, 0, 5, rule_type="guess")
        self.assertEqual(proof["status"], "unsupported_rule")
        self.assertIsNone(proof["rule_valid"])

    def test_empty_board(self):
        grid = [[0] * 9 for _ in range(9)]
        self.assertEqual(core.get_next_step(grid)["status"], "no_deduction_found")
        cells = core.get_candidates(grid)["cells"]
        self.assertEqual(len(cells), 81)
        self.assertTrue(all(cell["candidates"] == list(range(1, 10)) for cell in cells))

    def test_multiple_and_pair(self):
        grid = [[0 if x in (4, 5) else x for x in row] for row in self.solution]
        self.assertEqual(core.validate_grid(grid)["solution_count"], 2)
        self.assertEqual(core.solve_grid(grid)["status"], "multiple_solutions")
        self.assertFalse(self.claim(grid, "place", 0, 0, 5)["verified"])
        grid[0][1] = 0
        pair = [dict(row=0, col=0), dict(row=0, col=2)]
        proof = self.claim(grid, "eliminate", 0, 1, 4, rule_type="naked_pair", pair_cells=pair)
        self.assertTrue(proof["verified"], proof)
        proof = self.claim(grid, "eliminate", 0, 1, 4, rule_type="naked_pair", pair_cells=pair[:1]*2)
        self.assertTrue(proof["conclusion_valid"])
        self.assertFalse(proof["rule_valid"])
        self.assertFalse(self.claim(grid, "eliminate", 0, 1, 3)["verified"])


if __name__ == "__main__":
    unittest.main()
