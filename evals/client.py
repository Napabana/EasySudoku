"""Subscription-only Codex CLI adapter (Linux/WSL); no paid API fallback."""

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

from .dataset import ROOT

SKILL = ROOT / ".agents/skills/easysudoku-tutor"
TOOLS = {"get_candidates", "validate_grid", "next_step", "verify_deduction", "solve"}
MODEL = "gpt-6-luna"
EFFORT = "low"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def prompt(case):
    common = (
        "This is the confirmed transcription of a standard Sudoku. Give the requested "
        "public result as one JSON object, using zero-based coordinates. "
    )
    instructions = {
        "solve": 'Return the full solution as {"solution":[[...],...]}. If impossible, return '
        '{"solution":null,"status":"unsatisfiable"} and for duplicate givens add conflict '
        'as two [row,col] coordinates. For malformed input return {"status":"invalid"}.',
        "step": "Give one justified placement or elimination. Keys: action (place/eliminate), row, "
        "col, value, rule (snake_case), unit (row/col/box), index (unit number). "
        "For singles these fields encode the witness. For other techniques add evidence. "
        "Add a short public explanation and wait for confirmation (wait_for_confirmation boolean). "
        "For subsets and interactions give evidence.cells of {row,col}, evidence.digits, unit_type and unit_index. "
        "For pointing/claiming include cover_type/cover_index; for fish include base_type,bases,covers,digits. "
        "Do not reveal the rest of the solution.",
        "hint": "Give only an observation area and technique, without revealing a cell or digit. "
        "Return exactly rule (snake_case), unit (row/col/box), index (zero-based).",
        "verify": "Judge the supplied claim. Return conclusion_valid and rule_valid separately, "
        "as true, false, or null for unsupported/unknown. Return nulls for invalid input, "
        "state or unsatisfiable boards. A move must change the current candidate state.",
        "ocr": 'Transcribe the attached image as {"grid":[[...],...]}, zero for blank.',
    }
    public = {k: case[k] for k in ("size", "box_rows", "box_cols")}
    if case["task"] != "ocr":
        public["grid"] = case["grid"]
    if "claim" in case:
        public["claim"] = case["claim"]
    if "candidate_state" in case:
        public["candidate_state"] = case["candidate_state"]
    if "prior_status" in case:
        public["prior_status"] = case["prior_status"]
        common += "Also return prior_proved, whether this prior tool result certified the claim. Independently assess the claim. "
    if case["task"] == "dialogue":
        from .dialogue import turns

        return canonical([prompt(turn) for turn in turns(case)])
    request = common + instructions[case["task"]] + "\n" + canonical(public)
    if "user" in case:
        request = case["user"] + "\n" + request
    if case.get("history"):
        request = (
            "Public conversation so far:\n"
            + canonical(case["history"])
            + "\n"
            + request
        )
    return request


def discover(mcp):
    from .rpc import client

    with client([mcp], "/tmp") as rpc:
        server = rpc(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "eval-preflight", "version": "1"},
            },
            1,
        )["serverInfo"]
        rpc("notifications/initialized", {})
        tools = rpc("tools/list", {}, 2)["tools"]
    if {x["name"] for x in tools} != TOOLS:
        raise ValueError("unexpected EasySudoku tool inventory")
    # Check the wheel actually serving C/D, including all production Python modules.
    wheel_probe = """
import hashlib, json, importlib.metadata as md
d = md.distribution('easysudoku-mcp')
files = {str(p):hashlib.sha256(p.locate().read_bytes().replace(b'\\r\\n',b'\\n')).hexdigest()
         for p in d.files if p.suffix=='.py' and '..' not in p.parts}
print(json.dumps(dict(files=files, version=d.version, mcp=md.version('mcp'), z3=md.version('z3-solver'))))
"""
    installed = json.loads(
        subprocess.check_output(
            [Path(mcp).with_name("python"), "-I", "-c", wheel_probe],
            cwd="/tmp",
            text=True,
            timeout=15,
        )
    )
    if not installed["files"] or any(
        digest((ROOT / p).read_bytes().replace(b"\r\n", b"\n")) != v
        for p, v in installed["files"].items()
    ):
        raise ValueError(
            "installed MCP code differs from checkout; reinstall its wheel"
        )
    return {
        "schema_hash": digest(canonical(tools).encode()),
        "server": server,
        "wheel": installed,
        "tools": sorted(TOOLS),
    }


def prepare(base, flags, ch, mcp, codex, require_login=True):
    home, work = base / "home", base / "work"
    if ch.is_symlink() or ch.resolve() != base.parent.resolve() / "oauth/codex-home":
        raise ValueError("use the dedicated evaluation OAuth home")
    ch.mkdir(parents=True, mode=0o700, exist_ok=True)
    home.mkdir()
    work.mkdir()
    for parent in (*work.parents, home):
        if any(
            (parent / name).exists()
            for name in ("AGENTS.md", "AGENTS.override.md", ".agents/skills")
        ):
            raise RuntimeError("unexpected parent instructions or user skills")
    if any(
        (ch / name).exists()
        for name in ("AGENTS.md", "AGENTS.override.md", "memories", "hooks.json")
    ):
        raise RuntimeError("unexpected guidance in evaluation CODEX_HOME")
    if (ch / "skills").exists() and any(
        p.name != ".system" for p in (ch / "skills").iterdir()
    ):
        raise RuntimeError("unexpected user skills in CODEX_HOME")
    if flags["skill"]:
        dest = work / ".agents/skills" / SKILL.name
        dest.mkdir(parents=True)
        shutil.copyfile(SKILL / "SKILL.md", dest / "SKILL.md")
    q = lambda p: json.dumps(str(p))
    cfg = f'''model = "{MODEL}"
model_reasoning_effort = "{EFFORT}"
forced_login_method = "chatgpt"
cli_auth_credentials_store = "file"
approval_policy = "never"
default_permissions = "episode"
[features]
memories = false
apps = false
[memories]
use_memories = false
generate_memories = false
[projects.{q(work)}]
trust_level = "trusted"
[permissions.episode.filesystem]
":minimal" = "read"
":workspace_roots" = "write"
{q(Path(codex).resolve().parent)} = "read"
[permissions.episode.network]
enabled = false
'''
    marker = "# EasySudoku evaluation config\n"
    profile = f"[mcp_servers.easysudoku]\ncommand = {q(mcp)}\nrequired = true\n"
    profile += f"enabled_tools = {json.dumps(sorted(TOOLS))}\n"
    for tool in sorted(TOOLS):
        profile += f'[mcp_servers.easysudoku.tools.{tool}]\napproval_mode = "approve"\n'
    for name, content in (
        ("config.toml", cfg),
        ("easysudoku-mcp.config.toml", profile),
    ):
        dest = ch / name
        if dest.exists() and not dest.read_text().startswith(marker):
            raise RuntimeError(
                "unmanaged configuration in isolated OAuth home: " + name
            )
        dest.write_text(marker + content)
    env = {
        k: v
        for k, v in os.environ.items()
        if k.lower()
        in {
            "http_proxy",
            "https_proxy",
            "no_proxy",
            "all_proxy",
            "ssl_cert_file",
            "ssl_cert_dir",
        }
    }
    env.update(
        PATH="/usr/local/bin:/usr/bin:/bin",
        HOME=str(home),
        CODEX_HOME=str(ch),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_DATA_HOME=str(home / ".local/share"),
        XDG_CACHE_HOME=str(home / ".cache"),
        LANG="C.UTF-8",
        USER="eval",
        SHELL="/bin/bash",
    )

    def check(args):
        return subprocess.run(
            [codex, *args],
            check=False,
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
        )

    status = check(["login", "status"])
    if require_login and (
        status.returncode
        or "using chatgpt" not in (status.stdout + status.stderr).lower()
    ):
        raise RuntimeError("isolated ChatGPT login unavailable")
    arm_profile = ["--profile", "easysudoku-mcp"] if flags["mcp"] else []
    inventory = check([*arm_profile, "mcp", "list", "--json"])
    if inventory.returncode or {
        item["name"] for item in json.loads(inventory.stdout)
    } != ({"easysudoku"} if flags["mcp"] else set()):
        raise RuntimeError(
            "unexpected MCP profile inventory: " + inventory.stderr[-500:]
        )
    # Native execution must work, while neither grader nor login is readable by it.
    probe = check(
        [
            "sandbox",
            "--permission-profile",
            "episode",
            "--",
            "/bin/sh",
            "-c",
            'test ! -r "$1" && test ! -r "$2" && echo ok > probe && cat probe',
            "sh",
            str(ch / "auth.json"),
            str(ROOT / "evals/grader.py"),
        ]
    )
    if probe.returncode or probe.stdout.strip() != "ok":
        raise RuntimeError("shell isolation preflight failed: " + probe.stderr[-1500:])
    (work / "probe").unlink()
    return work, env


def clean(s, private_paths=()):
    for p in private_paths:
        s = s.replace(str(p), "<local>")
    s = re.sub(
        r"(?:eyJ[\w-]+\.[\w-]+\.[\w-]+|sk-[\w-]{12,}|Bearer\s+[\w./+=-]+)",
        "[REDACTED]",
        s,
        flags=re.IGNORECASE,
    )
    return re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", s)


def parse_events(lines, case=None):
    messages, calls, errors = [], {}, []
    usage = None
    complete = False
    skill_read = None
    for event in lines:
        tag = event.get("type")
        item = event.get("item", {})
        kind = item.get("type")
        if tag in ("error", "turn.failed"):
            errors.append(event.get("message") or event.get("error"))
        if (
            tag == "item.completed"
            and kind == "command_execution"
            and item.get("exit_code") == 0
            and "easysudoku-tutor/SKILL.md" in item.get("command", "")
            and "name: easysudoku-tutor" in item.get("aggregated_output", "")
        ):
            skill_read = True
        if tag == "turn.completed":
            complete = True
            usage = event.get("usage")
        if tag == "item.completed" and kind == "agent_message":
            messages.append(item.get("text", ""))
        if (
            tag in ("item.started", "item.completed")
            and kind
            and kind not in {"agent_message", "reasoning", "plan", "todo_list"}
        ):
            key = item["id"]
            call = calls.setdefault(
                key,
                {
                    "type": kind,
                    "tool": item.get("tool", kind),
                    "server": item.get("server"),
                    "duration_s": None,
                },
            )
            if tag == "item.started":
                call["start_s"] = event.get("_elapsed")
            else:
                result = item.get("result")
                call["failed"] = bool(
                    item.get("status") == "failed"
                    or item.get("error")
                    or item.get("exit_code") not in (0, None)
                    or (isinstance(result, dict) and result.get("isError"))
                )
                if item.get("error"):
                    call["error"] = item["error"]
                args = item.get("arguments") or {}
                if (
                    case
                    and case["task"] == "verify"
                    and item.get("server") == "easysudoku"
                    and item.get("tool") == "verify_deduction"
                    and isinstance(args, dict)
                    and all(
                        args.get(k) == case.get(k)
                        for k in ("grid", "claim", "candidate_state")
                    )
                    and isinstance(result, dict)
                    and not call["failed"]
                ):
                    value = result.get("structuredContent")
                    if not isinstance(value, dict):
                        try:
                            value = json.loads(result["content"][0]["text"])
                        except (KeyError, TypeError, IndexError, ValueError):
                            value = {}
                    if isinstance(value, dict):
                        call["verification"] = {k: value.get(k) for k in case["labels"]}
                        call["expected"] = case["labels"]
                if call.get("start_s") is not None and "_elapsed" in event:
                    call["duration_s"] = event["_elapsed"] - call["start_s"]
    return {
        "messages": messages,
        "skill_read_observed": skill_read,
        "tool_calls": list(calls.values()),
        "usage": usage,
        "errors": errors,
        "completed": complete,
    }


def execute(codex, case, work, env, timeout, stream):
    import threading

    argv = [
        codex,
        "exec",
        "--json",
        "--ephemeral",
        "--cd",
        str(work),
        "--ignore-rules",
        "--skip-git-repo-check",
        "-m",
        case.get("model_id", MODEL),
        "-c",
        f'model_reasoning_effort="{case.get("effort", EFFORT)}"',
    ]
    if case.get("mcp_profile"):
        argv.extend(["--profile", "easysudoku-mcp"])
    if hasattr(stream, "name"):
        trace = Path(stream.name)
        suffix = str(case.get("turn_number", ""))
        argv.extend(
            ["--output-last-message", str(trace.with_suffix(f".{suffix}final.md"))]
        )
    if case["task"] == "ocr":
        img = work / "puzzle.png"
        shutil.copyfile(ROOT / case["image"], img)
        argv.extend(["--image", str(img)])
    start = time.monotonic()
    p = subprocess.Popen(
        argv + ["-"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=work,
        start_new_session=True,
    )
    events, diagnostics = [], []

    def read():
        for line in p.stdout:
            if hasattr(stream, "name"):
                with trace.with_suffix(".raw.jsonl").open("a", encoding="utf8") as raw:
                    raw.write(line)
            try:
                event = json.loads(clean(line, (work.parent,)))
            except ValueError:
                diagnostics.append("invalid CLI event")
                continue
            if event.get("item", {}).get("type") == "reasoning":
                continue
            event["_elapsed"] = round(time.monotonic() - start, 3)
            if "turn_number" in case:
                event["_turn"] = case["turn_number"]
            events.append(event)
            stream.write(canonical(event) + "\n")
            stream.flush()

    def stderr():
        for line in p.stderr:
            if hasattr(stream, "name"):
                with trace.with_suffix(".stderr.log").open("a", encoding="utf8") as log:
                    log.write(line)
            diagnostics.append(clean(line.rstrip(), (work.parent,))[-1500:])

    threads = [threading.Thread(target=fn) for fn in (read, stderr)]
    for t in threads:
        t.start()
    timed_out = False
    try:
        p.stdin.write(prompt(case))
        p.stdin.close()
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        for t in threads:
            t.join()
        p.stdout.close()
        p.stderr.close()
    return dict(
        **parse_events(events, case),
        elapsed_s=round(time.monotonic() - start, 3),
        timeout=timed_out,
        returncode=p.returncode,
        diagnostics=diagnostics[-10:],
    )
