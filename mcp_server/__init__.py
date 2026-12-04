"""Local EasySudoku MCP server."""
from typing import Any, Literal, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, StrictInt

import sudoku_core as core


server = FastMCP("EasySudoku")
Grid = list[list[StrictInt]]


class Cell(BaseModel):
    model_config = ConfigDict(extra="forbid")
    row: StrictInt
    col: StrictInt


class Claim(Cell):
    action: Literal["place", "eliminate"]
    value: StrictInt
    rule_type: Optional[str] = None
    unit_type: Optional[Literal["row", "col", "box"]] = None
    unit_index: Optional[StrictInt] = None
    pair_cells: Optional[list[Cell]] = None


@server.tool()
async def validate_grid(grid: Grid) -> dict[str, Any]:
    """Validate a 9x9 board and count solutions up to two. Zero denotes an empty cell."""
    return core.validate_grid(grid)


@server.tool()
async def get_candidates(grid: Grid, row: Optional[StrictInt] = None, col: Optional[StrictInt] = None) -> dict[str, Any]:
    """Return solution-compatible candidates. Supply both zero-based coordinates or neither."""
    return core.get_candidates(grid, row, col)


@server.tool()
async def verify_deduction(grid: Grid, claim: Claim) -> dict[str, Any]:
    """Prove a placement or elimination; verify any supplied single or pair evidence."""
    return core.verify_deduction(grid, claim.model_dump(exclude_none=True))


@server.tool()
async def next_step(grid: Grid) -> dict[str, Any]:
    """Return one independently verified teaching step, or an explicit status."""
    return core.get_next_step(grid)


@server.tool()
async def solve(grid: Grid) -> dict[str, Any]:
    """Return a complete solution with unique, multiple, conflict, or unsatisfiable status."""
    return core.solve_grid(grid)


def main():
    server.run(transport="stdio")
