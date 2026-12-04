"""Compatibility adapters for the named 9x9 heuristic entry points."""

from sudoku_core import Position, step_result
from logic import patterns


def find_hidden_single(grid):
    board = Position(grid, None, None)
    for action, changes, evidence in patterns(
        "hidden_single", board.spec, board.marks, board.budget
    ):
        return step_result(board, "hidden_single", action, changes, evidence, False)
    return None


def find_naked_pair(grid):
    """Return the first verified pair elimination, including its explicit state."""
    board = Position(grid, None, None)
    for action, changes, evidence in patterns(
        "naked_pair", board.spec, board.marks, board.budget
    ):
        return step_result(board, "naked_pair", action, changes, evidence, False)
    return None
