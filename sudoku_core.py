"""Stateless Sudoku teaching services. Coordinates are zero-based on the wire."""

import json
import os
import time
from functools import wraps

from z3 import Or, sat, unsat

from board import build_solver, parse_spec
from chains import SearchLimit, replay_aic
from logic import RULES, cell, patterns


class BoardError(Exception):
    def __init__(self, status, **details):
        self.report = dict(status=status, **details)


def service(fn):
    @wraps(fn)
    def run(grid, *args, spec=None, candidate_state=None, **kwargs):
        try:
            board = Position(grid, spec, candidate_state)
            return dict(fn(board, *args, **kwargs), spec=board.spec.json())
        except SearchLimit:
            return dict(
                status="solver_unknown", **proof(False, None, None, "chain_budget")
            )
        except BoardError as exc:
            report = exc.report.copy()
            if fn.__name__ == "solve_grid":
                report["solution"] = None
            if fn.__name__ == "verify_deduction":
                report.update(proof(False, None, None, report["status"]))
            return report

    return run


def proof(ok, conclusion, rule, reason):
    scope = "none"
    if conclusion:
        scope = "conclusion_and_rule" if rule else "conclusion_only"
    return dict(
        verified=ok,
        conclusion_valid=conclusion,
        rule_valid=rule,
        proof_scope=scope,
        verification_method="z3_counterexample",
        reason_code=reason,
        message=reason.replace("_", " "),
    )


class Position:
    def __init__(self, grid, spec, state):
        self.end = (
            time.monotonic() + float(os.getenv("SUDOKU_TIMEOUT_MS", "10000")) / 1000
        )
        try:
            self.spec = parse_spec(len(grid) if isinstance(grid, list) else 0, spec)
        except ValueError:
            raise BoardError("invalid_format", valid_format=False)
        n = self.spec.size
        if any(
            not isinstance(row, list)
            or len(row) != n
            or any(type(d) is not int or not 0 <= d <= n for d in row)
            for row in grid
        ):
            raise BoardError("invalid_format", valid_format=False)
        self.grid = grid
        conflicts = []
        for kind, units in self.spec.units.items():
            for i, unit in enumerate(units):
                seen = {}
                for r, c in unit:
                    if grid[r][c]:
                        seen.setdefault(grid[r][c], []).append(cell((r, c)))
                conflicts.extend(
                    dict(unit_type=kind, unit_index=i, value=d, cells=ps)
                    for d, ps in seen.items()
                    if len(ps) > 1
                )
        invalid = dict(
            valid_format=True,
            has_conflicts=bool(conflicts),
            conflicts=conflicts,
            is_satisfiable=False,
            is_unique=False,
            solution_count=0,
            spec=self.spec.json(),
        )
        if conflicts:
            raise BoardError("conflict", **invalid)
        self.solver, self.vars = build_solver(grid, self.spec.json())
        if self.check() == unsat:
            raise BoardError("unsatisfiable", **invalid)
        self.model = self.solver.model()
        self.marks = self.spec.marks(grid)
        self.removed = set()
        if state is not None:
            if (
                not isinstance(state, dict)
                or type(state.get("version")) is not int
                or state["version"] != 1
                or not equal(state.get("spec"), self.spec.json())
                or not isinstance(state.get("excluded"), list)
                or len(state["excluded"]) > n**3
            ):
                raise BoardError("invalid_state")
            for item in state["excluded"]:
                p, d = self.target(item, "invalid_state")
                if d in self.marks.get(p, ()):
                    if not self.entailed("eliminate", p, d):
                        raise BoardError("invalid_state")
                    self.remove(p, d)

    def budget(self):
        ms = int((self.end - time.monotonic()) * 1000)
        if ms < 1:
            raise BoardError("solver_unknown", reason_code="timeout")
        return ms

    def check(self):
        self.solver.set(timeout=self.budget())
        result = self.solver.check()
        if result not in (sat, unsat):
            raise BoardError("solver_unknown", reason_code=self.solver.reason_unknown())
        return result

    def target(self, item, error="invalid_format"):
        if not isinstance(item, dict):
            raise BoardError(error)
        r, c, d = (item.get(k) for k in ("row", "col", "value"))
        if (
            any(type(x) is not int for x in (r, c, d))
            or (r, c) not in self.spec.peers
            or d not in self.spec.digits
        ):
            raise BoardError(error)
        return (r, c), d

    def possible(self, expr):
        self.solver.push()
        try:
            self.solver.add(expr)
            return self.check() == sat
        finally:
            self.solver.pop()

    def entailed(self, action, p, d):
        x = self.vars[p[0]][p[1]]
        return not self.possible(x != d if action == "place" else x == d)

    def remove(self, p, d):
        self.removed.add((p, d))
        self.marks[p] = self.marks[p] - {d}

    def state(self, grid):
        local = self.spec.marks(grid)
        return dict(
            version=1,
            spec=self.spec.json(),
            excluded=[
                dict(cell(p), value=d)
                for p, d in sorted(self.removed)
                if d in local.get(p, ())
            ],
        )

    def solutions(self):
        solution = [[self.model.eval(x).as_long() for x in row] for row in self.vars]
        multiple = self.possible(
            Or([self.vars[r][c] != solution[r][c] for r, c in self.marks])
        )
        return solution, multiple


def equal(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


@service
def validate_grid(board):
    _, multiple = board.solutions()
    return dict(
        status="valid",
        valid_format=True,
        is_satisfiable=True,
        has_conflicts=False,
        conflicts=[],
        solution_count=2 if multiple else 1,
        is_unique=not multiple,
    )


@service
def solve_grid(board):
    solution, multiple = board.solutions()
    return dict(
        status="multiple_solutions" if multiple else "unique_solution",
        solution=solution,
        solution_count=2 if multiple else 1,
        is_unique=not multiple,
    )


@service
def get_candidates(board, row=None, col=None, mode="local", explain=False):
    if mode not in ("local", "global"):
        raise BoardError("invalid_format")
    single = (row, col) != (None, None)
    if single:
        p, _ = board.target(dict(row=row, col=col, value=1))
        if p not in board.marks:
            return dict(status="filled_cell", **cell(p), value=board.grid[row][col])
    result = []
    unique_solution = None
    blank = len(board.marks) == board.spec.size**2
    if mode == "global" and not single and not blank:
        solution, multiple = board.solutions()
        if not multiple:
            unique_solution = solution
    for p in [p] if single else board.marks:
        ds = sorted(board.marks[p])
        if unique_solution is not None:
            ds = [unique_solution[p[0]][p[1]]]
        elif mode == "global" and not blank:
            # On an empty standard board, digit permutations witness every mark.
            x = board.vars[p[0]][p[1]]
            ds = [
                d
                for d in ds
                if board.model.eval(x).as_long() == d or board.possible(x == d)
            ]
        entry = dict(cell(p), candidates=ds)
        if explain and mode == "global" and single:
            from smt_engine import _parse_core_labels
            from z3 import Bool, Implies

            solver, variables = build_solver(
                board.grid, board.spec.json(), tracked=True
            )
            reasons = []
            for digit in sorted(board.spec.digits - set(ds)):
                assumption = Bool(f"hint_{digit}")
                solver.add(Implies(assumption, variables[p[0]][p[1]] == digit))
                solver.set(timeout=board.budget())
                if solver.check([assumption]) != unsat:
                    raise BoardError("solver_unknown")
                reasons.append(
                    f"{digit}: " + ", ".join(_parse_core_labels(solver.unsat_core()))
                )
            entry.update(
                eliminations=reasons,
                explanation=f"R{p[0] + 1}C{p[1] + 1} 可行候选为 {ds}。"
                + " ".join(reasons),
            )
        result.append(entry)
    return dict(
        status="valid",
        candidate_scope="logical" if board.removed and mode == "local" else mode,
        candidate_state=board.state(board.grid),
        **(result[0] if single else dict(cells=result)),
    )


def matching(board, claim, p, d):
    rule = claim["rule_type"]
    if rule == "aic":
        return claim["action"] == "eliminate" and replay_aic(
            board.spec, board.marks, p, d, claim.get("evidence")
        )
    if rule not in RULES:
        return None
    for action, changes, evidence in patterns(
        rule, board.spec, board.marks, board.budget
    ):
        if action != claim["action"] or (p, d) not in changes:
            continue
        if "evidence" in claim:
            if equal(claim["evidence"], evidence):
                return True
        elif rule == "naked_single":
            return True
        elif (
            rule == "hidden_single"
            and equal(claim.get("unit_index"), evidence["unit_index"])
            and claim.get("unit_type") == evidence["unit_type"]
        ):
            return True
        elif rule == "naked_pair" and (
            equal(claim.get("pair_cells"), evidence["cells"])
            or equal(claim.get("pair_cells"), evidence["cells"][::-1])
        ):
            return True
    return False


def verify(board, claim):
    p, d = board.target(claim)
    action = claim.get("action")
    if action not in ("place", "eliminate") or p not in board.marks:
        raise BoardError("invalid_format")
    if action == "eliminate" and d not in board.marks[p]:
        return dict(
            status="no_progress", **proof(False, None, None, "already_excluded")
        )
    conclusion = board.entailed(action, p, d)
    named = "rule_type" in claim
    valid = matching(board, claim, p, d) if named else None
    if named and valid is None:
        return dict(
            status="unsupported_rule",
            **proof(False, conclusion, None, "unsupported_rule"),
        )
    ok = conclusion and valid is not False
    reason = (
        "entailed" if ok else "invalid_evidence" if conclusion else "counterexample"
    )
    return dict(
        status="verified" if ok else "rejected", **proof(ok, conclusion, valid, reason)
    )


@service
def verify_deduction(board, claim):
    return verify(board, claim)


@service
def get_next_step(board, mode="logic_only", hint=False, placement_only=False):
    if mode not in ("logic_only", "hybrid"):
        raise BoardError("invalid_format")
    if not board.marks:
        return dict(
            status="no_deduction_found", board_complete=True, budget_exhausted=[]
        )
    limited = []
    for rule in RULES:
        if placement_only and rule not in ("hidden_single", "naked_single"):
            continue
        try:
            for action, changes, evidence in patterns(
                rule, board.spec, board.marks, board.budget
            ):
                if placement_only and action == "eliminate":
                    continue
                return dict(
                    step_result(board, rule, action, changes, evidence, hint),
                    budget_exhausted=limited,
                )
        except SearchLimit:
            limited.append(rule)
    if mode == "hybrid":
        for p in board.marks:
            d = board.model.eval(board.vars[p[0]][p[1]]).as_long()
            if board.entailed("place", p, d):
                return dict(
                    step_result(board, "smt_verification", "place", [(p, d)], {}, hint),
                    budget_exhausted=limited,
                )
    return dict(
        status="no_deduction_found",
        board_complete=not board.marks,
        budget_exhausted=limited,
    )


def step_result(board, rule, action, changes, evidence, hint):
    grid = [row[:] for row in board.grid]
    named = rule != "smt_verification"
    actions = []
    for p, d in changes:
        claim = dict(action=action, **cell(p), value=d)
        if named:
            claim.update(rule_type=rule, evidence=evidence)
        check = verify(board, claim)
        if not check["verified"]:
            raise BoardError("verification_failed")
        actions.append(dict(cell(p), value=d))
    if hint:
        return dict(
            status="hint",
            rule_type=rule,
            unit_type=evidence.get("unit_type", "row"),
            unit_index=evidence.get("unit_index", p[0]),
        )
    placements = actions if action == "place" else []
    eliminations = actions if action == "eliminate" else []
    using_state = bool(board.removed)
    for p, d in changes:
        if action == "place":
            grid[p[0]][p[1]] = d
        else:
            board.remove(p, d)
    params = dict(
        row=p[0] + 1,
        column=p[1] + 1,
        value=d,
        region_type=evidence.get("unit_type", "cell"),
        region_index=evidence.get("unit_index", p[0]) + 1,
    )
    detail = dict(
        rule_type=rule,
        difficulty="basic"
        if rule.endswith("single")
        else "smt"
        if not named
        else "advanced"
        if rule in RULES[8:]
        else "intermediate",
        explanation_key="deduction." + rule,
        explanation_params=params,
        target_cell=cell(p) if placements else None,
        value=d if placements else None,
        candidate_changes=[
            dict(cell((x["row"], x["col"])), removed=[x["value"]]) for x in eliminations
        ],
        verification_type="human_rule" if named else "smt",
    )
    if rule == "naked_single":
        explanation = f"R{p[0] + 1}C{p[1] + 1} has only one remaining candidate, {d}."
    elif rule == "hidden_single":
        explanation = f"In {evidence['unit_type']} {evidence['unit_index'] + 1}, only R{p[0] + 1}C{p[1] + 1} can contain {d}."
    elif not named:
        explanation = f"Every solution has {d} at R{p[0] + 1}C{p[1] + 1}. Requiring a different value makes the constraints unsatisfiable."
    else:
        explanation = (
            f"{rule.replace('_', ' ').title()} removes {len(changes)} candidates."
        )
    return dict(
        status="deduction_found",
        schema_version=1,
        action=action,
        rule_type=rule,
        evidence=evidence,
        placements=placements,
        eliminations=eliminations,
        verification=check,
        updated_grid=grid,
        proof_basis="revalidated_exclusions" if using_state else "local",
        candidate_state=board.state(grid),
        difficulty=detail["difficulty"],
        step=detail,
        explanation=explanation,
        **(placements[0] if placements else {}),
    )
