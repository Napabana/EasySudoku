"""Local EasySudoku MCP server."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, Literal, Optional

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, StrictInt

import sudoku_core as core


server = FastMCP("EasySudoku")
worker = ThreadPoolExecutor(max_workers=1)


async def call(fn, *args, **kwargs):
    return await asyncio.get_running_loop().run_in_executor(
        worker, partial(fn, *args, **kwargs)
    )


Spec = Optional[dict[str, StrictInt]]
State = Optional[dict[str, Any]]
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
    evidence: Optional[dict[str, Any]] = None
    pair_cells: Optional[list[Cell]] = None


@server.tool()
async def validate_grid(grid: Grid, spec: Spec = None) -> dict[str, Any]:
    """Validate a standard board and count solutions up to two. Zero denotes an empty cell."""
    return await call(core.validate_grid, grid, spec=spec)


@server.tool()
async def get_candidates(
    grid: Grid,
    row: Optional[StrictInt] = None,
    col: Optional[StrictInt] = None,
    mode: Literal["local", "global"] = "local",
    candidate_state: State = None,
    spec: Spec = None,
) -> dict[str, Any]:
    """Return local pencil marks by default; global mode reports solution-compatible digits. Supply both zero-based coordinates or neither."""
    return await call(
        core.get_candidates,
        grid,
        row,
        col,
        mode=mode,
        candidate_state=candidate_state,
        spec=spec,
    )


@server.tool()
async def verify_deduction(
    grid: Grid, claim: Claim, candidate_state: State = None, spec: Spec = None
) -> dict[str, Any]:
    """Prove a placement or elimination; validate the named rule and its zero-based evidence against current pencil marks. Unnamed claims prove the conclusion only."""
    return await call(
        core.verify_deduction,
        grid,
        claim.model_dump(exclude_none=True),
        candidate_state=candidate_state,
        spec=spec,
    )


@server.tool()
async def next_step(
    grid: Grid,
    mode: Literal["logic_only", "hybrid"] = "logic_only",
    hint: bool = False,
    candidate_state: State = None,
    spec: Spec = None,
) -> dict[str, Any]:
    """Return one verified step; hint=true reveals only the technique and region. Pass candidate_state after acceptance."""
    return await call(
        core.get_next_step,
        grid,
        mode=mode,
        hint=hint,
        candidate_state=candidate_state,
        spec=spec,
    )


@server.tool()
async def solve(grid: Grid, spec: Spec = None) -> dict[str, Any]:
    """Return a complete solution with unique, multiple, conflict, or unsatisfiable status."""
    return await call(core.solve_grid, grid, spec=spec)


def main():
    server.run(transport="stdio")
