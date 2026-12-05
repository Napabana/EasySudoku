import io
import json
import tempfile
import unittest
from pathlib import Path

from evals.client import execute, parse_events, prompt
from evals.dataset import cases
from evals.grader import score, single_moves
from evals.report import paired
from evals.run import jobs, read_answer
from reference_sudoku import solutions


class Harness(unittest.TestCase):
    def setUp(self):
        self.case = cases("smoke")[0]
        self.solution = solutions(self.case["grid"], 3, 3, 1)[0]

    def test_schedule(self):
        for suite, count in (
            ("smoke", 4),
            ("pilot", 120),
            ("standard480", 480),
            ("small", 240),
            ("edge", 20),
            ("verification", 312),
            ("dialogue", 4),
        ):
            plan = jobs(suite)
            self.assertEqual(len({key for key, *_ in plan}), count)
            for _, case, _, _ in plan:
                self.assertNotIn("labels", prompt(case))
        self.assertNotIn('grid":', prompt(cases("ocr")[0]).split("\n")[-1])

    def test_grader(self):
        self.assertTrue(score(self.case, {"solution": self.solution})["correct"])
        self.assertFalse(score(self.case, {"solution": self.case["grid"]})["correct"])
        bad = [[True] * 9 for _ in range(9)]
        self.assertFalse(score(self.case, {"solution": bad})["correct"])
        multi = dict(
            self.case, size=4, box_rows=2, box_cols=2, grid=[[0] * 4 for _ in range(4)]
        )
        for s in solutions(multi["grid"], 2, 2):
            self.assertTrue(score(multi, {"solution": s})["correct"])
        self.assertFalse(
            score(
                dict(multi, task="step"),
                {"row": 0, "col": 0, "value": 1, "action": "place"},
            )["correct"]
        )
        multi["grid"][0][:2] = [1, 1]
        self.assertTrue(
            score(
                multi,
                {
                    "solution": None,
                    "status": "unsatisfiable",
                    "conflict": [[0, 0], [0, 1]],
                },
            )["correct"]
        )

    def test_teaching(self):
        rule, kind, idx, r, c, v = next(single_moves(self.case["grid"], 3, 3))
        hint = {"rule": rule, "unit": kind, "index": idx}
        step = dict(**hint, row=r, col=c, value=v, action="place")
        self.assertTrue(score(dict(self.case, task="hint"), hint)["correct"])
        self.assertFalse(score(dict(self.case, task="hint"), step)["correct"])
        self.assertTrue(score(dict(self.case, task="step"), step)["correct"])
        self.assertFalse(
            score(dict(self.case, task="step"), dict(step, rule="AIC"))["correct"]
        )
        claim = cases("verification")[1]
        self.assertFalse(
            score(claim, {"conclusion_valid": True, "rule_valid": True})["correct"]
        )

    def test_events(self):
        item = {
            "id": "t1",
            "type": "mcp_tool_call",
            "tool": "solve",
            "server": "easysudoku",
        }
        events = [
            {"type": "item.started", "item": item, "_elapsed": 1},
            {
                "type": "item.completed",
                "item": dict(item, result={"isError": True}),
                "_elapsed": 3,
            },
            {"type": "turn.completed", "usage": {"input_tokens": 10}},
        ]
        parsed = parse_events(events)
        self.assertTrue(parsed["tool_calls"][0]["failed"])
        self.assertEqual(parsed["tool_calls"][0]["duration_s"], 2)
        self.assertEqual(parsed["usage"], {"input_tokens": 10})
        self.assertTrue(parsed["completed"])
        self.assertIsNone(parse_events([])["usage"])

    def test_all_dataset_labels(self):
        boards = cases("standard480")[::2] + cases("small")[::2]
        self.assertEqual(len({json.dumps(c["grid"]) for c in boards}), 60)
        for case in boards:
            self.assertEqual(
                len(solutions(case["grid"], case["box_rows"], case["box_cols"])), 1
            )
        for case in cases("verification")[:26]:
            claim = case["claim"]
            r, c, d = (claim[k] for k in ("row", "col", "value"))
            g = [row[:] for row in case["grid"]]
            self.assertTrue(solutions(g, 3, 3, 1))
            if claim["action"] == "place":
                self.assertFalse(solutions(g, 3, 3, 1, (r, c, d)))
            else:
                g[r][c] = d
                self.assertFalse(solutions(g, 3, 3, 1))

    def test_eight_independent_rule_checkers(self):
        from evals.grader import candidates, units
        from evals.rules import BASIC, check

        tested = set()
        for case in cases("verification")[:26:2]:
            claim = case["claim"]
            kind = claim["rule_type"]
            if kind not in BASIC:
                continue
            topo = units(9, 3, 3)
            local = candidates(case["grid"], topo)
            target = (claim["row"], claim["col"])
            for ev, expected in (
                (claim["evidence"], True),
                ({}, False),
                (dict(claim["evidence"], digits=[]), False),
            ):
                with self.subTest(rule=kind, evidence=ev):
                    self.assertIs(
                        check(
                            kind,
                            claim["action"],
                            target,
                            claim["value"],
                            ev,
                            topo,
                            local,
                        ),
                        expected,
                    )
            tested.add(kind)
        self.assertEqual(tested, BASIC)

    def test_pilot_contract(self):
        from collections import Counter

        tasks = cases("pilot")
        self.assertEqual(
            Counter(c["task"] for c in tasks), {"step": 12, "solve": 6, "verify": 12}
        )
        for c in cases("verification"):
            with self.subTest(case=c["id"]):
                self.assertTrue(score(c, c["labels"])["correct"])
        for c in (v for v in tasks if v["task"] == "solve"):
            self.assertTrue(
                any(t["task"] == "step" and t["grid"] == c["grid"] for t in tasks)
            )

    def test_dialogue(self):
        from evals.dialogue import turns

        scripted = turns(self.case)
        self.assertEqual(scripted[0]["grid"], scripted[-1]["grid"])
        self.assertNotEqual(scripted[0]["grid"], scripted[-2]["grid"])
        self.assertEqual(
            [c["task"] for c in scripted], ["hint", "verify", "verify", "step", "hint"]
        )

    @unittest.skipUnless(__import__("os").name == "posix", "Linux CLI adapter")
    def test_timeout_process_group(self):
        import os

        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "slow"
            p.write_text("#!/bin/sh\nsleep 20\n")
            p.chmod(0o700)
            result = execute(
                str(p), self.case, Path(d), os.environ.copy(), 0.1, io.StringIO()
            )
            self.assertTrue(result["timeout"])
            self.assertLess(result["elapsed_s"], 5)

    def test_paired(self):
        rows = [
            {
                "puzzle_id": "p",
                "task": "solve",
                "replicate": i,
                "condition": a,
                "grade": {"correct": a == "B"},
            }
            for i in [1, 2]
            for a in "AB"
        ]
        self.assertEqual(paired(rows)["B-A"], {"puzzles": 1, "delta": 1, "ci95": None})

    @unittest.skipUnless(__import__("os").name == "posix", "WSL runner")
    def test_run_resume_and_retry_budget(self):
        import os
        from argparse import Namespace
        from unittest.mock import patch

        from evals.run import run

        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            cli = state / "mock-cli"
            cli.write_text("#!/bin/sh\necho mock\n")
            cli.chmod(0o700)
            args = Namespace(
                suite="smoke",
                seed=20261205,
                repeats=None,
                model="gpt-6-luna",
                effort="low",
                state=state,
                run_id="offline",
                timeout=8,
                budget=5,
                codex=cli,
                mcp=cli,
                auth=cli,
                retry=False,
                dry_run=False,
            )
            observed = {
                "messages": [json.dumps({"solution": self.solution})],
                "completed": True,
                "returncode": 0,
                "usage": {"input_tokens": 8},
                "elapsed_s": 1,
                "timeout": False,
                "tool_calls": [],
            }
            with (
                patch("evals.preflight.check_all", return_value={}),
                patch("evals.run.discover", return_value={"schema_hash": "mock"}),
                patch("evals.run.prepare", return_value=(state, os.environ.copy())),
                patch(
                    "evals.run.execute",
                    side_effect=[
                        dict(observed, messages=["broken"]),
                        observed,
                        observed,
                        observed,
                        observed,
                    ],
                ) as execute_mock,
            ):
                with self.assertRaises(SystemExit):
                    run(args)
                args.retry = True
                run(args)
                run(args)
                self.assertEqual(execute_mock.call_count, 5)
                summary = json.loads((state / "runs/offline/summary.json").read_text())
                self.assertEqual(summary["attempts"]["n"], 5)
                self.assertEqual(sum(v["n"] for v in summary["groups"].values()), 4)

    @unittest.skipUnless(__import__("os").name == "posix", "Linux CLI adapter")
    def test_real_pipe_mock_cli(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            cli = work / "fake-codex"
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "agent_message",
                        "text": json.dumps({"solution": self.solution}),
                    },
                },
                {"type": "turn.completed", "usage": {"output_tokens": 4}},
            ]
            cli.write_text(
                "#!/bin/sh\ncat >/dev/null\ncat <<'EVENTS'\n"
                + "\n".join(json.dumps(v) for v in events)
                + "\nEVENTS\n"
            )
            cli.chmod(0o700)
            stream = io.StringIO()
            result = execute(str(cli), self.case, work, os.environ.copy(), 5, stream)
            self.assertEqual(result["returncode"], 0)
            self.assertTrue(
                score(self.case, read_answer(result["messages"]))["correct"]
            )
            self.assertEqual(len(stream.getvalue().splitlines()), 2)
