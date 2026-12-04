"""Deterministic services shared by the Web and local MCP adapters."""
from z3 import Or, sat, unsat

from heuristic_engine import _box_cells, _compute_all_candidates, _get_candidates
from smt_engine import build_solver, get_cell_candidates, get_next_logical_step


UNITS = {
    "row": [[(i, j) for j in range(9)] for i in range(9)],
    "col": [[(i, j) for i in range(9)] for j in range(9)],
    "box": [_box_cells(n // 3, n % 3) for n in range(9)],
}


def _index(n):
    return type(n) is int and 0 <= n < 9


def _inspect(grid, *, count=False):
    report = dict(status="invalid_format", valid_format=False, has_conflicts=False,
                  conflicts=[], is_satisfiable=None, solution_count=None, is_unique=None)
    if not isinstance(grid, list) or len(grid) != 9 or any(
        not isinstance(row, list) or len(row) != 9 or
        any(type(v) is not int or not 0 <= v <= 9 for v in row) for row in grid
    ):
        return report, None, None, None
    report["valid_format"] = True
    for kind, units in UNITS.items():
        for index, cells in enumerate(units):
            seen = {}
            for r, c in cells:
                if grid[r][c]:
                    seen.setdefault(grid[r][c], []).append(dict(row=r, col=c))
            for digit, positions in seen.items():
                if len(positions) > 1:
                    report["conflicts"].append(dict(unit_type=kind, unit_index=index,
                                                    value=digit, cells=positions))
    if report["conflicts"]:
        report.update(status="conflict", has_conflicts=True, is_satisfiable=False,
                      solution_count=0, is_unique=False)
        return report, None, None, None
    solver, cells = build_solver(grid)
    result = solver.check()
    if result != sat:
        if result == unsat:
            report.update(status="unsatisfiable", is_satisfiable=False, solution_count=0, is_unique=False)
        else:
            report.update(status="solver_unknown")
        return report, None, None, None
    report.update(status="valid", is_satisfiable=True)
    solution = None
    if count:
        model = solver.model()
        solution = [[model.eval(cell).as_long() for cell in row] for row in cells]
        solver.add(Or([cell != value for row, values in zip(cells, solution)
                       for cell, value in zip(row, values)]))
        second = solver.check()
        if second == sat or second == unsat:
            report.update(is_unique=second == unsat, solution_count=1 if second == unsat else 2)
        else:
            report.update(status="solver_unknown")
    return report, solver, cells, solution


def validate_grid(grid):
    return _inspect(grid, count=True)[0]


def solve_grid(grid):
    report, _, _, solution = _inspect(grid, count=True)
    if report["status"] == "valid":
        report["status"] = "unique_solution" if report["is_unique"] else "multiple_solutions"
    return dict(report, solution=solution)


def get_candidates(grid, row=None, col=None):
    report, solver, cells, _ = _inspect(grid)
    if report["status"] != "valid":
        return report
    all_cells = row is None and col is None
    if all_cells:
        targets = _compute_all_candidates(grid)
    else:
        if not _index(row) or not _index(col):
            return dict(status="invalid_format")
        if grid[row][col]:
            return dict(status="filled_cell", row=row, col=col, value=grid[row][col])
        targets = {(row, col): _get_candidates(grid, row, col)}

    # Each model witnesses a digit at every target. Permuting digits absent
    # from all givens yields further models without changing the clues.
    witnesses = {p: set() for p in targets}
    missing = set(range(1, 10)) - {v for line in grid for v in line}
    while targets:
        model = solver.model()
        for (r, c), seen in witnesses.items():
            digit = model.eval(cells[r][c]).as_long()
            seen.update(missing if digit in missing else {digit})
        unseen = [cells[r][c] == digit for (r, c), local in targets.items()
                  for digit in local - witnesses[r, c]]
        if not unseen:
            break
        solver.add(Or(unseen))
        if solver.check() != sat:
            break
    hints = [get_cell_candidates(grid, r, c, witnessed=seen)
             for (r, c), seen in witnesses.items()]
    if all_cells:
        return dict(status="valid", cells=hints)
    return dict(status="valid", **hints[0])


def _rule_valid(grid, claim, r, c, digit):
    rule, action = claim["rule_type"], claim["action"]
    candidates = _get_candidates(grid, r, c)
    if rule == "naked_single":
        return action == "place" and candidates == {digit}
    if rule == "hidden_single":
        kind, index = claim.get("unit_type"), claim.get("unit_index")
        if not isinstance(kind, str) or kind not in UNITS or not _index(index):
            return False
        return action == "place" and [(i, j) for i, j in UNITS[kind][index]
                                       if digit in _get_candidates(grid, i, j)] == [(r, c)]
    if rule == "naked_pair":
        pair = claim.get("pair_cells")
        if action != "eliminate" or not isinstance(pair, list) or len(pair) != 2:
            return False
        if any(not isinstance(p, dict) or not _index(p.get("row")) or not _index(p.get("col")) for p in pair):
            return False
        a, b = [(p["row"], p["col"]) for p in pair]
        points = {a, b, (r, c)}
        if len(points) != 3 or not any(points.issubset(unit) for units in UNITS.values() for unit in units):
            return False
        digits = _get_candidates(grid, *a)
        return len(digits) == 2 and digit in digits and digits == _get_candidates(grid, *b)
    return None


def verify_deduction(grid, claim):
    report, solver, cells, _ = _inspect(grid)
    result = dict(status="rejected", verified=False, conclusion_valid=False, rule_valid=None,
                  verification_method="input_check", reason_code="invalid_claim",
                  message="Expected an empty cell, a local candidate, and a place or eliminate action.")
    if report["status"] != "valid":
        return dict(result, status=report["status"], reason_code=report["status"],
                    message="The original board could not be validated.")
    if not isinstance(claim, dict):
        return result
    r, c, digit = (claim.get(key) for key in ("row", "col", "value"))
    action = claim.get("action")
    if (not _index(r) or not _index(c) or type(digit) is not int or
        action not in ("place", "eliminate") or digit not in _get_candidates(grid, r, c)):
        return result
    solver.add(cells[r][c] != digit if action == "place" else cells[r][c] == digit)
    check = solver.check()
    conclusion = check == unsat
    rule = _rule_valid(grid, claim, r, c, digit) if "rule_type" in claim else None
    result.update(conclusion_valid=conclusion, rule_valid=rule, verification_method="z3_counterexample")
    if check not in (sat, unsat):
        return dict(result, status="solver_unknown", reason_code="solver_unknown", message="Solver returned unknown.")
    if "rule_type" in claim and rule is None:
        return dict(result, status="unsupported_rule", reason_code="unsupported_rule", message="Rule is unsupported.")
    if not conclusion:
        return dict(result, reason_code="counterexample", message="A solution contradicts the claim.")
    if rule is False:
        return dict(result, reason_code="invalid_evidence", message="The conclusion holds but the rule evidence fails.")
    return dict(result, status="verified", verified=True, reason_code="entailed", message="The deduction holds.")


def get_next_step(grid):
    report = _inspect(grid)[0]
    if report["status"] != "valid":
        return report
    step = get_next_logical_step(grid)
    if step is None:
        return dict(status="no_deduction_found")
    claim = dict(action="place", **{key: step[key] for key in ("row", "col", "value")})
    proof = verify_deduction(grid, claim)
    if not proof["verified"]:
        return dict(status="verification_failed", verification=proof)
    return dict(status="deduction_found", **step, verification=proof)
