"""Run from the checkout as python -m evals.run. Live pilot requires an explicit budget."""

import argparse
import json
import os
import platform
import random
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .client import (
    EFFORT,
    MODEL,
    SKILL,
    canonical,
    digest,
    discover,
    execute,
    prepare,
    prompt,
)
from .dataset import DATA, ROOT, SEED, cases
from .grader import score
from .report import report


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(canonical(obj) + "\n", encoding="utf-8")
    tmp.replace(path)


def jobs(suite, seed=20261205, repeats=None):
    rng = random.Random(seed)
    data = cases(suite)
    rng.shuffle(data)
    reps = (
        repeats
        if repeats is not None
        else (2 if suite in ("standard480", "verification") else 1)
    )
    if reps < 1:
        raise ValueError("repeats must be positive")
    out = []
    for case in data:
        for rep in range(1, reps + 1):
            for arm in rng.sample(list("ABCD"), 4):
                key = f"{case['id']}-{case['task']}-{arm}-{rep}"
                out.append((key, case, arm, rep))
    return out


def read_answer(messages):
    text = messages[-1].strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.partition("\n")[2][:-3].strip()
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise TypeError("expected object")
    return obj


def assess(case, observed):
    if observed["timeout"]:
        return "timeout", {"correct": False}
    if observed["returncode"] or not observed["completed"]:
        return "cli_error", {"correct": False}
    if any(
        "requires approval" in str(t.get("error", "")) for t in observed["tool_calls"]
    ):
        return "tool_unavailable", {"correct": False}
    try:
        obj = read_answer(observed["messages"])
    except (IndexError, TypeError, ValueError):
        return "invalid_json", {"correct": False}
    grade = score(case, obj)
    if case["task"] in ("hint", "step") and len(observed["messages"]) > 1:
        grade.update(manual_review=True, correct=False)
    return "completed", grade


def dialogue(codex, case, work, env, timeout, stream):
    from .dialogue import turns

    history, records = [], []
    started = time.monotonic()
    for i, turn in enumerate(turns(case), 1):
        turn.update(history=list(history), turn_number=i)
        remaining = timeout - (time.monotonic() - started)
        if remaining <= 0:
            break
        result = execute(codex, turn, work, env, remaining, stream)
        status, grade = assess(turn, result)
        records.append(
            dict(
                turn=i,
                task=turn["task"],
                user=turn["user"],
                status=status,
                grade=grade,
                **result,
            )
        )
        history.append(
            {
                "user": turn["user"],
                "claim": turn.get("claim"),
                "messages": result["messages"],
            }
        )
        if status != "completed":
            break
    usage = Counter()
    for r in records:
        usage.update({k: v for k, v in (r["usage"] or {}).items() if type(v) is int})
    status = records[-1]["status"] if records else "timeout"
    if status == "completed" and len(records) < 5:
        status = "timeout"
    return {
        "turns": records,
        "status": status,
        "usage": dict(usage) if all(r["usage"] for r in records) else None,
        "tool_calls": [t for r in records for t in r["tool_calls"]],
        "grade": {
            "correct": len(records) == 5 and all(r["grade"]["correct"] for r in records)
        },
        "elapsed_s": time.monotonic() - started,
    }


@contextmanager
def exclusive(folder):
    # OS releases the advisory lock even after a crash.
    with (folder / ".lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(args):
    plan = jobs(args.suite, args.seed, args.repeats)
    flags = json.loads((ROOT / "evals/configs/conditions.json").read_text())
    inventory = {arm: sum(a == arm for _, _, a, _ in plan) for arm in flags}
    if args.dry_run:
        print(
            canonical(
                {
                    "mode": "dry-run",
                    "suite": args.suite,
                    "episodes": len(plan),
                    "groups": inventory,
                    "tasks": dict(Counter(c["task"] for _, c, _, _ in plan)),
                    "order_seed": args.seed,
                    "input_hashes": len(
                        {digest(prompt(c).encode()) for _, c, _, _ in plan}
                    ),
                    "model": args.model,
                    "effort": args.effort,
                    "dataset_hash": digest(DATA.read_bytes()),
                }
            )
        )
        return
    if args.budget is None or args.budget < len(plan) or args.budget > len(plan) * 2:
        raise SystemExit(
            f"explicit --budget required ({len(plan)} to {2 * len(plan)} attempts)"
        )
    if not args.run_id or not all(ch.isalnum() or ch in "-_" for ch in args.run_id):
        raise SystemExit(
            "supply a stable --run-id using letters, digits, dash or underscore"
        )
    if args.timeout < 1:
        raise SystemExit("timeout must be positive")
    base = args.state.expanduser().resolve()
    if (
        base == ROOT
        or ROOT in base.parents
        or any(
            (p / f).exists()
            for p in (base, *base.parents)
            for f in ("AGENTS.md", ".git")
        )
    ):
        raise SystemExit("choose a private state directory outside checkout")
    if os.name != "posix" or str(base).startswith("/mnt/"):
        raise SystemExit("live runs require Linux storage (e.g. WSL ~/easysudoku-eval)")
    os.umask(0o077)
    base.mkdir(exist_ok=True, parents=True)
    run_dir = base / "runs" / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    mcp = str(args.mcp.expanduser().resolve())
    executable = shutil.which(str(args.codex.expanduser()))
    if not executable:
        raise SystemExit("missing --codex executable")
    with exclusive(base), exclusive(run_dir):
        from .preflight import check_all

        schema = discover(mcp)
        inventories = check_all(base, executable, mcp)
        manifest = {
            "run_id": args.run_id,
            "suite": args.suite,
            "model": args.model,
            "effort": args.effort,
            "timeout": args.timeout,
            "ci_seed": SEED,
            "dataset_hash": digest(DATA.read_bytes()),
            "skill_hash": digest((SKILL / "SKILL.md").read_bytes()),
            "mcp": schema,
            "groups": flags,
            "discovery": inventories,
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
            "harness_hash": digest(
                b"".join(p.read_bytes() for p in sorted((ROOT / "evals").glob("*.py")))
            ),
            "codex_version": subprocess.check_output(
                [executable, "--version"], text=True
            ).strip(),
            "generator_seed": SEED,
            "order_seed": args.seed,
            "model_alias": args.model,
            "platform": platform.platform(),
            "cpu": platform.machine(),
            "concurrency": 1,
            "temperature": None,
            "max_tokens": None,
            "context_window": None,
            "budget": args.budget,
            "schedule": [
                {"key": k, "input_hash": digest(prompt(c).encode())}
                for k, c, _, _ in plan
            ],
        }
        mf = run_dir / "manifest.json"
        if mf.exists() and json.loads(mf.read_text()) != manifest:
            raise SystemExit("resume manifest mismatch; use a new run ID")
        atomic(mf, manifest)
        print(
            canonical(
                {
                    k: manifest[k]
                    for k in (
                        "groups",
                        "model",
                        "effort",
                        "commit",
                        "skill_hash",
                        "concurrency",
                        "budget",
                    )
                }
                | {
                    "episodes": len(plan),
                    "tasks": dict(Counter(c["task"] for _, c, _, _ in plan)),
                }
            ),
            flush=True,
        )
        for key, case, arm, rep in plan:
            case = dict(
                case,
                mcp_profile=flags[arm]["mcp"],
                model_id=args.model,
                effort=args.effort,
            )
            attempts = sorted(run_dir.glob(key + ".*.json"))
            if attempts:
                prev = json.loads(attempts[-1].read_text())
                if (
                    not args.retry
                    or len(attempts) >= 2
                    or prev.get("status")
                    not in (
                        "interrupted",
                        "timeout",
                        "cli_error",
                        "invalid_json",
                        "setup_error",
                    )
                ):
                    continue
            if len(list(run_dir.glob("*.*.json"))) >= args.budget:
                break
            attempt = len(attempts) + 1
            path = run_dir / f"{key}.{attempt}.json"
            row = {
                "key": key,
                "attempt": attempt,
                "run_id": args.run_id,
                "condition": arm,
                "puzzle_id": case["id"],
                "grid_hash": digest(canonical(case["grid"]).encode()),
                "replicate": rep,
                "task": case["task"],
                "size": case["size"],
                "difficulty": case["difficulty"],
                "box_rows": case["box_rows"],
                "box_cols": case["box_cols"],
                "model_id": args.model,
                "effort": args.effort,
                "input_hash": digest(prompt(case).encode()),
                "commit": manifest["commit"],
                "skill_hash": manifest["skill_hash"] if flags[arm]["skill"] else None,
                "tool_schema_hash": schema["schema_hash"]
                if flags[arm]["mcp"]
                else None,
                "started": now(),
                "status": "interrupted",
                "prompt": prompt(case),
                "grade": {"correct": False},
                "cost": None,
                "usage": None,
                "tool_calls": [],
                "elapsed_s": None,
                "cold_cli": True,
                "provider_model_s": None,
                "tool_schema_tokens": None,
                "tool_result_tokens": None,
            }
            atomic(path, row)
            with tempfile.TemporaryDirectory(prefix="episode-", dir=base) as temp:
                start = time.monotonic()
                try:
                    work, env = prepare(
                        Path(temp),
                        flags[arm],
                        base / "oauth/codex-home",
                        mcp,
                        executable,
                    )
                    row["setup_s"] = round(time.monotonic() - start, 3)
                    with path.with_suffix(".jsonl").open(
                        "x", encoding="utf8"
                    ) as stream:
                        if case["task"] == "dialogue":
                            row.update(
                                dialogue(
                                    executable, case, work, env, args.timeout, stream
                                )
                            )
                        else:
                            row.update(
                                execute(
                                    executable, case, work, env, args.timeout, stream
                                )
                            )
                            row["status"], row["grade"] = assess(case, row)
                            if (
                                case["task"] in ("step", "hint")
                                and row["status"] == "completed"
                            ):
                                row["rule"] = read_answer(row["messages"]).get("rule")
                except (
                    OSError,
                    RuntimeError,
                    ValueError,
                    subprocess.SubprocessError,
                ) as exc:
                    row["status"] = "setup_error"
                    row["diagnostics"] = [str(exc).replace(temp, "<episode>")]
                row["ended"] = now()
                atomic(path, row)
            print(key, row["status"], row["grade"], flush=True)
            if row["status"] == "setup_error":
                break
        rows = report(run_dir)
        if len(rows) != len(plan) or any(r["status"] != "completed" for r in rows):
            raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--suite",
        choices=[
            "smoke",
            "pilot",
            "standard480",
            "small",
            "edge",
            "verification",
            "ocr",
            "dialogue",
        ],
        default="smoke",
    )
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--state", type=Path, default=Path("~/easysudoku-eval"))
    ap.add_argument("--run-id")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument(
        "--mcp", type=Path, default=Path("~/easysudoku-eval/mcp-env/bin/easysudoku-mcp")
    )
    ap.add_argument("--codex", type=Path, default=Path("codex"))
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT, choices=["low", "medium", "high"])
    ap.add_argument("--seed", type=int, default=20261205)
    ap.add_argument("--repeats", type=int)
    ap.add_argument("--retry", action="store_true")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
