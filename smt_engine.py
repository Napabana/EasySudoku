"""Compatibility entry points for the shared board and teaching services."""

from board import build_solver


def _parse_core_labels(core) -> list[str]:
    """
    Parse unsat_core() labels into human-readable strings.
    Prioritize GIVEN labels (most informative) and summarize RULE labels.
    Limits output to avoid overwhelming the user with indirect conflicts.
    """
    given_reasons = []
    rule_types = {"row": 0, "col": 0, "box": 0}

    for atom in core:
        label = str(atom)
        if label.startswith("GIVEN_R"):
            parts = label.replace("GIVEN_", "").split("_")
            r, c, v = int(parts[0][1:]), int(parts[1][1:]), parts[2][1:]
            given_reasons.append(f"第 {r + 1} 行第 {c + 1} 列已有 {v}")
        elif label.startswith("RULE_ROW_"):
            rule_types["row"] += 1
        elif label.startswith("RULE_COL_"):
            rule_types["col"] += 1
        elif label.startswith("RULE_BOX_"):
            rule_types["box"] += 1

    # If we have specific given-cell reasons, show top ones + summary
    if given_reasons:
        if len(given_reasons) <= 4:
            return given_reasons
        # Show first 3 + summary count
        shown = given_reasons[:3]
        shown.append(f"等共 {len(given_reasons)} 个已知数字产生组合冲突")
        return shown

    # Otherwise show rule-level summary
    parts = []
    if rule_types["row"]:
        parts.append(f"{rule_types['row']} 行")
    if rule_types["col"]:
        parts.append(f"{rule_types['col']} 列")
    if rule_types["box"]:
        parts.append(f"{rule_types['box']} 个宫格")
    if parts:
        return [f"涉及 " + "、".join(parts) + "的唯一性约束组合冲突"]
    return []


def _build_tracked_solver(grid, spec=None):
    return build_solver(grid, spec, tracked=True)


def solve_full(grid, spec=None):
    from sudoku_core import solve_grid

    return solve_grid(grid, spec=spec)["solution"]


def get_next_logical_step(grid, spec=None):
    from sudoku_core import get_next_step

    result = get_next_step(grid, spec=spec, mode="hybrid", placement_only=True)
    return result if result["status"] == "deduction_found" else None


def get_cell_candidates(grid, row, col, spec=None, *, witnessed=()):
    # Preserve the old optimization argument. Recheck hints on this grid.
    from sudoku_core import get_candidates

    return get_candidates(grid, row, col, spec=spec, mode="global", explain=True)
