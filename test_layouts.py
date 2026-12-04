import unittest

import cv2
from fastapi.testclient import TestClient

from examples.generate_demo_image import generate_image
from main import app
import sudoku_core as core


def solution(n, h, w):
    return [[(r * w + r // h + c) % n + 1 for c in range(n)] for r in range(n)]


class LayoutTests(unittest.TestCase):
    def test_layouts(self):
        api = TestClient(app)
        for n, h, w in ((4, 2, 2), (6, 2, 3), (6, 3, 2), (9, 3, 3)):
            spec = dict(size=n, box_rows=h, box_cols=w)
            answer = solution(n, h, w)
            grid = [row[:] for row in answer]
            grid[0][0] = 0
            opts = dict(grid=grid, spec=spec)
            with self.subTest(spec=spec):
                self.assertTrue(core.validate_grid(**opts)["is_unique"])
                self.assertEqual(core.solve_grid(**opts)["solution"], answer)
                self.assertEqual(
                    core.get_candidates(**opts, row=0, col=0)["candidates"], [1]
                )
                self.assertEqual(core.get_next_step(**opts)["updated_grid"], answer)
                self.assertEqual(
                    api.post("/solve", json=opts).json()["solution"], answer
                )
                self.assertEqual(
                    api.post("/next-step", json=opts).json()["updated_grid"], answer
                )
                self.assertEqual(
                    api.post("/hint-cell", json=dict(opts, row=0, col=0)).json()[
                        "candidates"
                    ],
                    [1],
                )
                image = cv2.imencode(".png", generate_image(grid, h, w))[1].tobytes()
                result = api.post(
                    f"/upload?size={n}",
                    files={"file": ("layout.png", image, "image/png")},
                )
                self.assertEqual(result.json()["grid"], grid)
                wrong = dict(
                    version=1, spec=dict(size=6, box_rows=w, box_cols=h), excluded=[]
                )
                self.assertEqual(
                    core.get_candidates(**opts, candidate_state=wrong)["status"],
                    "invalid_state",
                )


if __name__ == "__main__":
    unittest.main()
