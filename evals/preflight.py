"""Inventory the actual Codex client without sending any model prompts."""

import json
import subprocess
import tempfile
from pathlib import Path

from .client import TOOLS, canonical, discover, prepare


def client_inventory(codex, work, env, flags):
    cmd = [codex]
    if flags["mcp"]:
        # app-server in 0.159.2 rejects --profile. Inspect the effective profile
        # with the supported CLI command and pass its STDIO transport to discovery.
        inventory = json.loads(
            subprocess.check_output(
                [codex, "--profile", "easysudoku-mcp", "mcp", "list", "--json"],
                cwd=work,
                env=env,
                text=True,
            )
        )
        transport = inventory[0]["transport"]
        cmd.extend(
            [
                "-c",
                "mcp_servers.easysudoku.command=" + json.dumps(transport["command"]),
                "-c",
                "mcp_servers.easysudoku.args=" + json.dumps(transport.get("args", [])),
            ]
        )
    cmd.append("app-server")
    from .rpc import client

    with client(cmd, work, env) as rpc:
        rpc(
            "initialize",
            {
                "clientInfo": {"name": "evaluation", "version": "1"},
                "capabilities": {"experimentalApi": True},
            },
            1,
        )
        rpc("initialized", {})
        skills = rpc("skills/list", {"cwds": [str(work)], "forceReload": True}, 2)
        servers = rpc("mcpServerStatus/list", {}, 3)
    entries = skills["data"][0]
    if entries.get("errors"):
        raise RuntimeError("skill discovery errors: " + str(entries["errors"]))
    found = []
    for skill in entries["skills"]:
        if not skill.get("enabled", True):
            continue
        name = skill["name"]
        scope = skill.get("scope")
        if scope in ("system", "admin") and "sudoku" not in name.lower():
            found.append((scope, name))
        elif (
            flags["skill"]
            and name == "easysudoku-tutor"
            and str(work) in str(skill.get("path"))
        ):
            found.append(("repo", name))
        else:
            raise RuntimeError(f"unexpected active Skill {scope}/{name}")
    if (("repo", "easysudoku-tutor") in found) != flags["skill"]:
        raise RuntimeError("Tutor Skill discovery mismatch")
    names = {s["name"]: sorted(s["tools"]) for s in servers["data"]}
    expected = {"easysudoku": sorted(TOOLS)} if flags["mcp"] else {}
    if names != expected:
        raise RuntimeError("actual MCP inventory mismatch: " + str(names))
    return {"skills": [list(entry) for entry in sorted(found)], "mcp": names}


def check_all(base, codex, mcp, login=True):
    base.mkdir(exist_ok=True, parents=True, mode=0o700)
    result = {}
    background = None
    for arm in "ABCD":
        flags = {"skill": arm in "BD", "mcp": arm in "CD"}
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            work, env = prepare(
                Path(tmp),
                flags,
                base / "oauth/codex-home",
                mcp,
                codex,
                require_login=login,
            )
            summary = client_inventory(codex, work, env, flags)
            common = [e for e in summary["skills"] if e[0] != "repo"]
            if background is not None and common != background:
                raise RuntimeError("common Skills vary across conditions")
            background = common
            result[arm] = summary
    return result


if __name__ == "__main__":
    import argparse

    from .run import exclusive

    ap = argparse.ArgumentParser()
    ap.add_argument("--state", type=Path, default=Path("~/easysudoku-eval"))
    ap.add_argument(
        "--inventory-only",
        action="store_true",
        help="no login required; zero model calls",
    )
    args = ap.parse_args()
    base = args.state.expanduser().resolve()
    cli = str(base / "bin/package/vendor/x86_64-unknown-linux-musl/bin/codex")
    mcp = str(base / "mcp-env/bin/easysudoku-mcp")
    with exclusive(base):
        print(
            canonical(
                {
                    "installed": discover(mcp),
                    "conditions": check_all(base, cli, mcp, not args.inventory_only),
                }
            )
        )
