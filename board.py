"""Immutable standard Sudoku topology and Z3 encoding."""

from dataclasses import asdict, dataclass
from functools import cached_property, lru_cache
from types import MappingProxyType

from z3 import And, Bool, Distinct, Int, Solver, SolverFor


@dataclass(frozen=True)
class BoardSpec:
    size: int
    box_rows: int
    box_cols: int

    def json(self):
        return asdict(self)

    @cached_property
    def digits(self):
        return frozenset(range(1, self.size + 1))

    @cached_property
    def units(self):
        n = range(self.size)
        rows = tuple(tuple((r, c) for c in n) for r in n)
        cols = tuple(zip(*rows))
        boxes = tuple(
            tuple((r, c) for row in rows for r, c in row if self.box(r, c) == i)
            for i in n
        )
        return MappingProxyType(dict(row=rows, col=cols, box=boxes))

    def box(self, r, c):
        return r // self.box_rows * (self.size // self.box_cols) + c // self.box_cols

    @cached_property
    def peers(self):
        return MappingProxyType(
            {
                (r, c): frozenset(
                    self.units["row"][r]
                    + self.units["col"][c]
                    + self.units["box"][self.box(r, c)]
                )
                - {(r, c)}
                for row in self.units["row"]
                for r, c in row
            }
        )

    def marks(self, grid):
        return {
            p: self.digits - {grid[i][j] for i, j in peers}
            for p, peers in self.peers.items()
            if not grid[p[0]][p[1]]
        }


@lru_cache(maxsize=4)
def layout(size, h, w):
    if (size, h, w) not in ((4, 2, 2), (6, 2, 3), (6, 3, 2), (9, 3, 3)):
        raise ValueError("unsupported layout")
    return BoardSpec(size, h, w)


def parse_spec(size, spec=None):
    if type(size) is not int or size not in (4, 6, 9):
        raise ValueError("unsupported size")
    if spec is None:
        spec = {}
    if (
        not isinstance(spec, dict)
        or spec.keys() - {"size", "box_rows", "box_cols"}
        or any(type(x) is not int for x in spec.values())
    ):
        raise ValueError("invalid spec")
    if spec.get("size", size) != size or ("box_rows" in spec) != ("box_cols" in spec):
        raise ValueError("spec mismatch")
    return layout(
        size,
        spec.get("box_rows", 3 if size == 9 else 2),
        spec.get("box_cols", 2 if size == 4 else 3),
    )


def build_solver(grid, spec=None, tracked=False):
    board = parse_spec(len(grid), spec)
    cells = [[Int(f"V_{r}_{c}") for c in range(board.size)] for r in range(board.size)]
    solver = Solver() if tracked else SolverFor("QF_FD")

    def add(expr, label):
        if tracked:
            solver.assert_and_track(expr, Bool(label))
        else:
            solver.add(expr)

    for r, c in board.peers:
        x = cells[r][c]
        add(And(x >= 1, x <= board.size), f"DOMAIN_{r}_{c}")
        if grid[r][c]:
            add(x == grid[r][c], f"GIVEN_R{r}_C{c}_V{grid[r][c]}")
    for kind, units in board.units.items():
        for index, unit in enumerate(units):
            add(
                Distinct([cells[r][c] for r, c in unit]), f"RULE_{kind.upper()}_{index}"
            )
    return solver, cells
