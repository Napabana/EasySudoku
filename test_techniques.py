import json
from copy import deepcopy
from pathlib import Path
import unittest

from reference_sudoku import solutions
import sudoku_core as core
from logic import RULES


class EvidenceTests(unittest.TestCase):
    def test_evidence(self):
        cases = json.loads(Path("examples/rule_cases.json").read_text())
        self.assertEqual(set(RULES), {x["claim"]["rule_type"] for x in cases})
        cases.extend(json.loads(Path("examples/layout_rule_cases.json").read_text()))
        for example in cases:
            grid, claim = example["grid"], example["claim"]
            spec = example.get("spec", dict(size=9, box_rows=3, box_cols=3))
            h, w = spec["box_rows"], spec["box_cols"]
            with self.subTest(rule=claim["rule_type"], spec=spec):
                self.assertTrue(solutions(grid, h, w, 1))
                r, c, d = claim["row"], claim["col"], claim["value"]
                result = core.verify_deduction(grid, claim, spec=spec)
                self.assertTrue(result["verified"], result)
                if claim["action"] == "place":
                    self.assertFalse(solutions(grid, h, w, 1, (r, c, d)))
                else:
                    alternate = deepcopy(grid)
                    alternate[r][c] = d
                    self.assertFalse(solutions(alternate, h, w, 1))
                e = claim["evidence"]
                damaged = deepcopy(e)
                if "links" in e:
                    damaged["links"][0]["end"] = damaged["links"][0]["start"]
                elif "bases" in e:
                    damaged["bases"][0] = damaged["bases"][1]
                else:
                    damaged["cells"] += [damaged["cells"][0]]
                wrong_endpoint = deepcopy(e)
                if "endpoints" in e:
                    wrong_endpoint["endpoints"][1] = e["endpoints"][0]
                elif "contradiction" in e:
                    wrong_endpoint["contradiction"] = [-1, -1, -1]
                elif "links" in e:
                    wrong_endpoint["links"] = list(reversed(e["links"]))
                else:
                    wrong_endpoint["digits"] = [False]
                for wrong in (damaged, wrong_endpoint):
                    bad = core.verify_deduction(
                        grid, dict(claim, evidence=wrong), spec=spec
                    )
                    self.assertTrue(bad["conclusion_valid"])
                    self.assertFalse(bad["rule_valid"])
                    self.assertFalse(bad["verified"])


if __name__ == "__main__":
    unittest.main()
