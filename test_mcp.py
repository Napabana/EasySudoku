"""Exercise the installed executable across a real newline-delimited STDIO connection."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = {"validate_grid", "get_candidates", "verify_deduction", "next_step", "solve"}


def run(command):
    grid = json.loads((ROOT / "examples/demo_grid.json").read_text())
    conflict = [row[:] for row in grid]
    conflict[0][2] = 5
    impossible = [row[:] for row in grid]
    impossible[0][2] = 1
    with tempfile.TemporaryDirectory() as cwd, subprocess.Popen(
        command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        text=True, encoding="utf-8"
    ) as process:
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
            request("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                       clientInfo=dict(name="acceptance", version="1")))
            request("notifications/initialized", {}, True)
            tools = request("tools/list", {})["tools"]
            assert {t["name"] for t in tools} == TOOLS
            assert all("grid" in t["inputSchema"]["required"] for t in tools)

            def call(name, args):
                return request("tools/call", dict(name=name, arguments=args))

            for name, args, status in [
                ("validate_grid", dict(grid=grid), "valid"),
                ("validate_grid", dict(grid=conflict), "conflict"),
                ("solve", dict(grid=impossible), "unsatisfiable"),
                ("get_candidates", dict(grid=grid, row=0, col=2), "valid"),
                ("next_step", dict(grid=grid), "deduction_found"),
                ("solve", dict(grid=grid), "unique_solution"),
                ("verify_deduction", dict(grid=grid, claim=dict(action="place", row=0,col=2,value=4)), "verified"),
                ("verify_deduction", dict(grid=grid, claim=dict(action="place", row=0,col=2,value=1)), "rejected"),
            ]:
                result = call(name, args)
                assert "structuredContent" in result, result
                assert result["structuredContent"]["status"] == status, result
            assert call("get_candidates", dict(grid=grid, row=True, col=2))["isError"]
        finally:
            process.stdin.close()
            process.wait(timeout=20)
        assert process.returncode == 0 and not process.stdout.read().strip()


if __name__ == "__main__":
    executable = sys.argv[1] if len(sys.argv) > 1 else shutil.which("easysudoku-mcp")
    assert executable, "Install the package and pass the CLI path."
    run([str(Path(executable).resolve()), *sys.argv[2:]])
    print("PASS: five installed tools, schemas, validation, protocol-only stdout")
