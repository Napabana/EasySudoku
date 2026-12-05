"""Failure-inclusive, paired reporting. Private transcripts stay in the state directory."""

import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def quantile(xs, q):
    return sorted(xs)[math.ceil(len(xs) * q) - 1] if xs else None


def summarize(rows):
    times = [r["elapsed_s"] for r in rows if r.get("elapsed_s") is not None]
    usage = [r["usage"] for r in rows if r.get("usage") is not None]
    tools = [t for r in rows for t in r["tool_calls"]]
    grades = [r["grade"] for r in rows]
    return {
        "n": len(rows),
        "correct": sum(g["correct"] for g in grades),
        "errors": dict(
            Counter(r["status"] for r in rows if r["status"] != "completed")
        ),
        "p50_s": statistics.median(times) if times else None,
        "p95_s": quantile(times, 0.95),
        "usage_observed": len(usage),
        "tokens": {
            k: sum(u[k] for u in usage if type(u.get(k)) is int)
            for k in sorted({k for u in usage for k in u if type(u[k]) is int})
        },
        "tools": dict(Counter(t["tool"] for t in tools)),
        "tool_errors": sum(t.get("failed", False) for t in tools),
        "episodes_using_mcp": sum(
            any(t.get("server") == "easysudoku" for t in r["tool_calls"]) for r in rows
        ),
        "skill_read_observed": sum(r.get("skill_read_observed") is True for r in rows),
        "skill_activation_unknown": sum(
            r.get("skill_read_observed") is None for r in rows
        ),
        "metrics": {
            k: {
                "positive": sum(g.get(k) is True for g in grades),
                "assessed": sum(type(g.get(k)) is bool for g in grades),
            }
            for k in (
                "exact_solution",
                "valid_solution",
                "conclusion_valid",
                "rule_valid",
                "hint_compliant",
            )
        },
        "cost": None,
        "cost_per_correct": None,
    }


def verification(items):
    table = {}
    for key in ("conclusion_valid", "rule_valid"):
        counts = Counter()
        for answer, expected in items:
            truth, guess = expected[key], answer.get(key)
            if truth is None:
                counts["truth_unknown"] += 1
            elif type(guess) is not bool:
                counts["abstain"] += 1
            else:
                counts[
                    {
                        (True, True): "tp",
                        (True, False): "fn",
                        (False, True): "fp",
                        (False, False): "tn",
                    }[truth, guess]
                ] += 1
        tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
        table[key] = dict(
            counts,
            precision=tp / (tp + fp) if tp + fp else None,
            recall=tp / (tp + fn) if tp + fn else None,
            false_positive_rate=fp / (fp + tn) if fp + tn else None,
            false_rejection_rate=fn / (tp + fn) if tp + fn else None,
        )
    return table


def charts(groups):
    from html import escape

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="350" viewBox="0 0 720 350">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="sans-serif" font-size="14" fill="#182133">',
    ]
    for col, (label, key) in enumerate(
        [("Accuracy (%)", "accuracy"), ("P50 (s)", "p50_s"), ("P95 (s)", "p95_s")]
    ):
        left = 15 + col * 235
        vals = {
            a: (v["correct"] * 100 / v["n"] if v["n"] else None)
            if key == "accuracy"
            else v[key]
            for a, v in groups.items()
        }
        top = (
            100
            if key == "accuracy"
            else max([1] + [v for v in vals.values() if v is not None])
        )
        parts.append(f'<text x="{left}" y="36">{escape(label)}</text>')
        for i, (arm, val) in enumerate(vals.items()):
            y = 85 + i * 60
            parts.append(f'<text x="{left}" y="{y}">{arm}</text>')
            if val is not None:
                width = 135 * val / top
                parts.append(
                    f'<rect x="{left + 20}" y="{y - 14}" width="{width:.1f}" height="15" fill="#3974a8"/>'
                )
                parts.append(
                    f'<text x="{left + 25 + width:.1f}" y="{y}">{val:.1f}</text>'
                )
    return "".join(parts) + "</g></svg>"


def paired(rows):
    pairs = defaultdict(dict)
    clusters = {}
    for r in rows:
        key = (r["puzzle_id"], r["task"], r["replicate"])
        pairs[key][r["condition"]] = int(r["grade"]["correct"])
        clusters[key] = r.get("grid_hash", r["puzzle_id"])
    out = {}
    contrasts = {
        "B-A": {"B": 1, "A": -1},
        "C-A": {"C": 1, "A": -1},
        "D-A": {"D": 1, "A": -1},
        "D-B": {"D": 1, "B": -1},
        "D-C": {"D": 1, "C": -1},
        "D-B-C+A": {"D": 1, "B": -1, "C": -1, "A": 1},
    }
    for name, weights in contrasts.items():
        by_puzzle = defaultdict(list)
        for key, d in pairs.items():
            if weights.keys() <= d.keys():
                by_puzzle[clusters[key]].append(
                    sum(d[a] * w for a, w in weights.items())
                )
        diffs = [statistics.mean(v) for v in by_puzzle.values()]
        rng = random.Random(612050)
        boot = (
            [statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(1000)]
            if len(diffs) > 1
            else []
        )
        out[name] = {
            "puzzles": len(diffs),
            "delta": statistics.mean(diffs) if diffs else None,
            "ci95": [quantile(boot, 0.025), quantile(boot, 0.975)] if boot else None,
        }
    return out


def report(folder):
    latest = {}
    attempts = [
        json.loads(p.read_text(encoding="utf8"))
        for p in sorted(folder.glob("*.*.json"))
    ]
    for r in attempts:
        latest[r["key"]] = r
    rows = [r for r in attempts if r["attempt"] == 1]
    table = defaultdict(list)
    for r in rows:
        table[
            (
                r["condition"],
                r["size"],
                r["box_rows"],
                r["box_cols"],
                r["difficulty"],
                r["task"],
            )
        ].append(r)
    summary = {
        "groups": {
            a: summarize([r for r in rows if r["condition"] == a]) for a in "ABCD"
        },
        "attempts": summarize(attempts),
        "after_retries": summarize(list(latest.values())),
        "paired": paired(rows),
        "strata": [
            dict(
                zip(
                    ("condition", "size", "box_rows", "box_cols", "difficulty", "task"),
                    k,
                ),
                **summarize(v),
            )
            for k, v in sorted(table.items())
        ],
    }
    for arm, g in summary["groups"].items():
        members = [r for r in rows if r["condition"] == arm]
        g["model_verification"] = verification(
            [
                (r["grade"], r["grade"]["expected"])
                for r in members
                if "expected" in r["grade"]
            ]
        )
        g["mcp_verification"] = verification(
            [
                (t["verification"], t["expected"])
                for r in members
                for t in r["tool_calls"]
                if "verification" in t
            ]
        )
        g["manual_review"] = sum(bool(r["grade"].get("manual_review")) for r in members)
        g["ocr_totals"] = {
            k: sum(r["grade"].get(k, 0) for r in members)
            for k in (
                "cells",
                "cell_hits",
                "clues",
                "clue_hits",
                "missed",
                "false_fills",
                "corrections",
            )
        }
        g["rules"] = dict(
            Counter(r["rule"] for r in members if isinstance(r.get("rule"), str))
        )
        g["turns"] = summarize([t for r in members for t in r.get("turns", [])])
    (folder / "comparison.svg").write_text(charts(summary["groups"]))
    (folder / "summary.json").write_text(json.dumps(summary, indent=2))
    lines = [
        "# Evaluation " + folder.name,
        "",
        "| Group | Correct / episodes | P50 s | P95 s | MCP episodes | Tool errors |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm, g in summary["groups"].items():
        lines.append(
            f"| {arm} | {g['correct']}/{g['n']} | {g['p50_s']} | {g['p95_s']} | {g['episodes_using_mcp']} | {g['tool_errors']} |"
        )
    lines.extend(
        [
            "",
            "See summary.json for first attempts, retry outcomes, strata and paired contrasts.",
            "![Accuracy and latency](comparison.svg)",
        ]
    )
    (folder / "report.md").write_text("\n".join(lines) + "\n")
    with (folder / "summary.csv").open("w", newline="") as f:
        fields = [
            "condition",
            "size",
            "box_rows",
            "box_cols",
            "difficulty",
            "task",
            "n",
            "correct",
            "p50_s",
            "p95_s",
        ]
        wr = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(summary["strata"])
    return list(latest.values())


if __name__ == "__main__":
    import sys

    report(Path(sys.argv[1]))
