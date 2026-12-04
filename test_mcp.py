"""Exercise the installed executable across a real newline-delimited STDIO connection."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = {"validate_grid", "get_candidates", "verify_deduction", "next_step", "solve"}


def run(command, timeout_check=False):
    grid = json.loads((ROOT / "examples/demo_grid.json").read_text())
    conflict = [row[:] for row in grid]
    conflict[0][2] = 5
    impossible = [row[:] for row in grid]
    impossible[0][2] = 1
    with (
        tempfile.TemporaryDirectory() as cwd,
        subprocess.Popen(
            command,
            cwd=cwd,
            env={**os.environ, **({"SUDOKU_TIMEOUT_MS": "0"} if timeout_check else {})},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        ) as process,
    ):
        seq = 0

        def request(method, params, notify=False):
            nonlocal seq
            seq += 1
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if not notify:
                msg["id"] = seq
            process.stdin.write(json.dumps(msg) + "\n")
            process.stdin.flush()
            if not notify:
                reply = json.loads(process.stdout.readline())
                assert reply["id"] == seq and "result" in reply, reply
                return reply["result"]

        try:
            request(
                "initialize",
                dict(
                    protocolVersion="2025-06-18",
                    capabilities={},
                    clientInfo=dict(name="acceptance", version="1"),
                ),
            )
            request("notifications/initialized", {}, True)
            tools = request("tools/list", {})["tools"]
            assert {t["name"] for t in tools} == TOOLS
            assert all("grid" in t["inputSchema"]["required"] for t in tools)

            def call(name, args):
                return request("tools/call", dict(name=name, arguments=args))

            if timeout_check:
                result = call(
                    "verify_deduction",
                    dict(grid=grid, claim=dict(action="place", row=0, col=2, value=4)),
                )["structuredContent"]
                assert (
                    result["status"] == "solver_unknown"
                    and result["conclusion_valid"] is None
                )
                return
            for name, args, status in [
                ("validate_grid", dict(grid=grid), "valid"),
                ("validate_grid", dict(grid=conflict), "conflict"),
                ("solve", dict(grid=impossible), "unsatisfiable"),
                ("get_candidates", dict(grid=grid, row=0, col=2), "valid"),
                ("next_step", dict(grid=grid), "deduction_found"),
                ("solve", dict(grid=grid), "unique_solution"),
                (
                    "verify_deduction",
                    dict(grid=grid, claim=dict(action="place", row=0, col=2, value=4)),
                    "verified",
                ),
                (
                    "verify_deduction",
                    dict(grid=grid, claim=dict(action="place", row=0, col=2, value=1)),
                    "rejected",
                ),
            ]:
                result = call(name, args)
                assert "structuredContent" in result, result
                assert result["structuredContent"]["status"] == status, result
            assert call("get_candidates", dict(grid=grid, row=True, col=2))["isError"]
            for n, h, w in ((4, 2, 2), (6, 2, 3), (6, 3, 2), (9, 3, 3)):
                spec = dict(size=n, box_rows=h, box_cols=w)
                puzzle = [
                    [(r * w + r // h + c) % n + 1 for c in range(n)] for r in range(n)
                ]
                puzzle[0][0] = 0
                opts = dict(grid=puzzle, spec=spec)
                for name, opts2, status in [
                    ("validate_grid", {}, "valid"),
                    ("get_candidates", dict(row=0, col=0), "valid"),
                    ("solve", {}, "unique_solution"),
                    ("next_step", {}, "deduction_found"),
                    (
                        "verify_deduction",
                        dict(
                            claim=dict(
                                row=0,
                                col=0,
                                value=1,
                                action="place",
                                rule_type="naked_single",
                            )
                        ),
                        "verified",
                    ),
                ]:
                    data = call(name, dict(opts, **opts2))["structuredContent"]
                    assert data["status"] == status and data["spec"] == spec, data
            for mode, expected in [("local", [1, 2, 4]), ("global", [4])]:
                data = call("get_candidates", dict(grid=grid, mode=mode, row=0, col=2))[
                    "structuredContent"
                ]
                assert data["candidates"] == expected
            puzzle = json.loads((ROOT / "examples/elimination_grid.json").read_text())
            first = call("next_step", dict(grid=puzzle))["structuredContent"]
            assert first["action"] == "eliminate" and first["updated_grid"] == puzzle
            state = first["candidate_state"]
            second = call("next_step", dict(grid=puzzle, candidate_state=state))[
                "structuredContent"
            ]
            assert second.get("eliminations") != first["eliminations"]
            state["excluded"] = [dict(row=0, col=2, value=4)]
            assert (
                call("next_step", dict(grid=grid, candidate_state=state))[
                    "structuredContent"
                ]["status"]
                == "invalid_state"
            )
            state["spec"] = dict(size=6, box_rows=3, box_cols=2)
            assert (
                call("next_step", dict(grid=grid, candidate_state=state))[
                    "structuredContent"
                ]["status"]
                == "invalid_state"
            )
            assert (
                call("validate_grid", dict(grid=[[0] * 5 for _ in range(5)]))[
                    "structuredContent"
                ]["status"]
                == "invalid_format"
            )
            hint = call("next_step", dict(grid=grid, hint=True))["structuredContent"]
            assert (
                hint["status"] == "hint"
                and not {"value", "updated_grid", "evidence", "placements"}
                & hint.keys()
            )
        finally:
            process.stdin.close()
            process.wait(timeout=20)
        assert process.returncode == 0 and not process.stdout.read().strip()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else shutil.which("easysudoku-mcp")
    assert executable, "Install the package and pass the CLI path."
    run([str(Path(executable).resolve()), *sys.argv[2:]])
    run([str(Path(executable).resolve()), *sys.argv[2:]], timeout_check=True)
    print("PASS: five installed tools, schemas, validation, protocol-only stdout")
