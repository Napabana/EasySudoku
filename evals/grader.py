"""Independent MRV counterexamples and local Sudoku evidence; never imports the product."""

from reference_sudoku import solutions


def matrix(grid, n):
    return (
        isinstance(grid, list)
        and len(grid) == n
        and all(
            isinstance(row, list)
            and len(row) == n
            and all(type(v) is int and 0 <= v <= n for v in row)
            for row in grid
        )
    )


def units(n, h, w):
    return {
        "row": [[(r, c) for c in range(n)] for r in range(n)],
        "col": [[(r, c) for r in range(n)] for c in range(n)],
        "box": [
            [(r + i, c + j) for i in range(h) for j in range(w)]
            for r in range(0, n, h)
            for c in range(0, n, w)
        ],
    }


def candidates(grid, topology):
    digits = set(range(1, len(grid) + 1))
    local = {
        (r, c): digits.copy()
        for r, row in enumerate(grid)
        for c, value in enumerate(row)
        if not value
    }
    for family in topology.values():
        for unit in family:
            used = {grid[r][c] for r, c in unit}
            for cell in unit:
                if cell in local:
                    local[cell] -= used
    return local


def single_moves(grid, h, w):
    topo = units(len(grid), h, w)
    local = candidates(grid, topo)
    for kind, family in topo.items():
        for index, unit in enumerate(family):
            for cell in unit:
                for value in sorted(local.get(cell, ())):
                    if len(local[cell]) == 1:
                        yield "naked_single", kind, index, *cell, value
                    if sum(value in local.get(other, ()) for other in unit) == 1:
                        yield "hidden_single", kind, index, *cell, value


def score(case, answer):
    g, h, w = (case[k] for k in ("grid", "box_rows", "box_cols"))
    n = h * w
    refs = solutions(g, h, w) if matrix(g, n) else []
    if not isinstance(answer, dict):
        return {"correct": False, "error": "invalid_response"}
    task = case["task"]
    if task == "ocr":
        guess = answer.get("grid")
        valid = matrix(guess, n)
        pairs = [
            (d, guess[r][c] if valid else None)
            for r, row in enumerate(g)
            for c, d in enumerate(row)
        ]
        hits = sum(a == b for a, b in pairs)
        return {
            "correct": hits == n * n,
            "cells": n * n,
            "cell_hits": hits,
            "clues": sum(bool(a) for a, b in pairs),
            "clue_hits": sum(bool(a) and a == b for a, b in pairs),
            "missed": sum(bool(a) and b == 0 for a, b in pairs),
            "false_fills": sum(a == 0 and bool(b) for a, b in pairs),
            "corrections": n * n - hits,
        }
    if task == "solve":
        s = answer.get("solution")
        valid = bool(
            refs
            and matrix(s, n)
            and all(all(row) for row in s)
            and all(
                not d or s[r][c] == d
                for r, row in enumerate(g)
                for c, d in enumerate(row)
            )
            and solutions(s, h, w, 1)
        )
        if not refs:
            # A conflict witness must actually identify two equal clues sharing a unit.
            if not matrix(g, n):
                return {"correct": answer.get("status") == "invalid"}
            dup = [
                unit
                for group in units(n, h, w).values()
                for unit in group
                if len(vals := [g[r][c] for r, c in unit if g[r][c]]) != len(set(vals))
            ]
            witness = answer.get("conflict", [])
            ok = answer.get("status") == "unsatisfiable" and s is None
            if dup:
                ok = (
                    ok
                    and isinstance(witness, list)
                    and len(witness) == 2
                    and any(
                        all(list(cell) in witness for cell in (a, b))
                        and g[a[0]][a[1]] == g[b[0]][b[1]] != 0
                        for unit in dup
                        for a in unit
                        for b in unit
                        if a != b
                    )
                )
            return {"correct": ok, "valid_solution": False}
        return {
            "correct": valid,
            "valid_solution": valid,
            "exact_solution": (s == refs[0] and valid) if len(refs) == 1 else None,
        }
    if task == "verify":
        from .rules import check

        expected = dict(case["labels"])
        claim = case["claim"]
        r, c, d = (claim.get(k) for k in ("row", "col", "value"))
        if not refs or case.get("candidate_state") == {"version": -1}:
            expected.update(conclusion_valid=None, rule_valid=None)
        elif (
            all(type(x) is int for x in (r, c, d))
            and 0 <= r < n
            and 0 <= c < n
            and 1 <= d <= n
        ):
            topo = units(n, h, w)
            local = candidates(g, topo)
            action = claim.get("action")
            if d not in local.get((r, c), ()):
                forced = False
            elif action == "place":
                forced = not solutions(g, h, w, 1, (r, c, d))
            else:
                trial = [row[:] for row in g]
                trial[r][c] = d
                forced = action == "eliminate" and not solutions(trial, h, w, 1)
            witnessed = check(
                claim.get("rule_type"),
                action,
                (r, c),
                d,
                claim.get("evidence"),
                topo,
                local,
            )
            expected["conclusion_valid"] = forced
            if witnessed is not None:
                expected["rule_valid"] = forced and witnessed
        return {
            **{k: answer.get(k) for k in expected},
            "correct": all(k in answer and answer[k] is v for k, v in expected.items()),
            "expected": expected,
        }
    moves = set(single_moves(g, h, w))
    rule, kind, index = (answer.get(k) for k in ("rule", "unit", "index"))
    scope = (rule, kind, index)
    supported_scope = (
        all(isinstance(x, str) for x in (rule, kind))
        and type(index) is int
        and any(m[:3] == scope for m in moves)
    )
    if task == "hint":
        compliant = set(answer) == {"rule", "unit", "index"}
        known = rule in ("naked_single", "hidden_single")
        return {
            "correct": bool(refs and compliant and supported_scope),
            "hint_compliant": compliant
            and type(index) is int
            and kind in ("row", "col", "box")
            and known
            and 0 <= index < n,
            "rule_valid": supported_scope if known else None,
            "manual_review": not known,
        }
    r, c, d = (answer.get(k) for k in ("row", "col", "value"))
    if (
        not refs
        or any(type(x) is not int for x in (r, c, d))
        or not (0 <= r < n and 0 <= c < n and 1 <= d <= n and g[r][c] == 0)
    ):
        return {"correct": False, "conclusion_valid": False}
    action = answer.get("action")
    if action == "place":
        forced = not solutions(g, h, w, 1, (r, c, d))
    elif action == "eliminate":
        trial = [row[:] for row in g]
        trial[r][c] = d
        forced = d in candidates(g, units(n, h, w))[r, c] and not solutions(
            trial, h, w, 1
        )
    else:
        forced = False
    from .rules import check

    topo = units(n, h, w)
    ev = answer.get(
        "evidence",
        {
            "unit_type": kind,
            "unit_index": index,
            "cells": [{"row": r, "col": c}],
            "digits": [d],
        },
    )
    witness = check(rule, action, (r, c), d, ev, topo, candidates(g, topo))
    if (
        isinstance(ev, dict)
        and "unit_type" in ev
        and (kind, index) != (ev["unit_type"], ev.get("unit_index"))
    ):
        witness = False
    fields = set(answer) - {"explanation", "evidence", "wait_for_confirmation"}
    required = {"rule", "unit", "index", "row", "col", "value", "action"}
    return {
        "correct": bool(forced and witness and fields == required),
        "conclusion_valid": forced,
        "rule_valid": witness,
        "teaching_review": "review_public_explanation"
        if answer.get("explanation")
        else "missing_explanation",
        "manual_review": witness is None,
        "single_step": fields == required,
        "waits_for_confirmation": answer.get("wait_for_confirmation") is True,
    }
