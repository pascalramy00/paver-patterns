"""
Unified modular solver supporting three modes:
- Rectangular: wrapping=False, shear=0
- Wrapped (torus): wrapping=True, shear=0
- Sheared (interlocking): wrapping=False, shear>0
- Sheared+Wrapped: wrapping=True, shear>0

All modes use the same CP-SAT solver with different coordinate systems.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ortools.sat.python import cp_model
from pydantic import BaseModel, Field

from paver_patterns.domain.modular_analysis import ModularProductAnalysis


@dataclass(frozen=True)
class ModularPlacement(BaseModel):
    stone_key: str
    x_u: int
    y_u: int
    width_u: int
    height_u: int
    rotated: bool
    wraps_x: bool = False
    wraps_y: bool = False


class ModularSolveResult(BaseModel):
    slug: str
    name: str
    module_mm: int
    board_width_u: int
    board_height_u: int
    board_width_mm: int
    board_height_mm: int
    placements: list[ModularPlacement]
    usage_counts: dict[str, int]
    shear_offset: int = 0
    wrapping_enabled: bool = False
    notes: list[str] = Field(default_factory=list)

    # Backward compatibility fields for sheared mode
    lattice_W: int | None = None
    lattice_H: int | None = None
    lattice_S: int | None = None
    k: int | None = None
    counts: dict[str, int] | None = None


WrappedModularSolveResult = ModularSolveResult  # Type alias for old wrapped solver
ShearedSolveResult = ModularSolveResult  # Type alias for old sheared solver


class ModularSolveBatch(BaseModel):
    slug: str
    name: str
    module_mm: int
    board_width_u: int
    board_height_u: int
    board_width_mm: int
    board_height_mm: int
    solution_count: int
    solutions: list[ModularSolveResult]
    notes: list[str] = Field(default_factory=list)


def _canonical_xy(
    x: int, y: int, board_width_u: int, board_height_u: int,
    shear_offset: int, wrapping_enabled: bool,
) -> tuple[int, int]:
    """Get canonical wrapped coordinates, handling shear and toroidal modes."""
    if shear_offset > 0:
        k = math.floor(y / board_height_u)
        y0 = y - k * board_height_u
        x0 = x - k * shear_offset
        x_wrapped = x0 % board_width_u
        y_wrapped = y0 if not wrapping_enabled else y % board_height_u
        return (x_wrapped, y_wrapped)
    elif wrapping_enabled:
        return (x % board_width_u, y % board_height_u)
    else:
        return (x, y)


def _cell_index(
    x: int, y: int, board_width_u: int, board_height_u: int,
    shear_offset: int, wrapping_enabled: bool,
) -> int:
    xx, yy = _canonical_xy(x, y, board_width_u, board_height_u, shear_offset, wrapping_enabled)
    return yy * board_width_u + xx


def _rect_cells(
    ox: int, oy: int, w: int, h: int,
    board_width_u: int, board_height_u: int,
    shear_offset: int, wrapping_enabled: bool,
) -> tuple[int, ...] | None:
    """Get cell indices for a rectangle."""
    seen: set[int] = set()
    cells: list[int] = []

    for dy in range(h):
        for dx in range(w):
            ci = _cell_index(ox + dx, oy + dy, board_width_u, board_height_u, shear_offset, wrapping_enabled)

            if not wrapping_enabled and (ox + dx >= board_width_u or oy + dy >= board_height_u):
                return None

            if ci in seen:
                return None
            seen.add(ci)
            cells.append(ci)

    return tuple(sorted(cells))


def _solve_with_analysis(
    width_u: int, height_u: int, analysis: ModularProductAnalysis,
    require_all_stones: bool = True,
    shear_offset: int = 0, wrapping_enabled: bool = False,
    time_limit_sec: float = 2.0,
) -> ModularSolveResult | None:
    """Core solver using CP-SAT."""
    board_area = width_u * height_u
    placements: list[tuple[str, int, int, int, int, bool, tuple[int, ...]]] = []
    by_cell: dict[int, list[int]] = {i: [] for i in range(board_area)}

    for stone in analysis.stones:
        for variant in stone.variants:
            for oy in range(height_u):
                for ox in range(width_u):
                    cells = _rect_cells(ox, oy, variant.width_u, variant.height_u,
                                       width_u, height_u, shear_offset, wrapping_enabled)
                    if cells is None:
                        continue

                    idx = len(placements)
                    placements.append((
                        stone.key, ox, oy, variant.width_u, variant.height_u,
                        variant.rotated, cells,
                    ))
                    for c in cells:
                        by_cell[c].append(idx)

    if not placements:
        return None

    model = cp_model.CpModel()  # type: ignore
    x = [model.NewBoolVar(f"x_{i}") for i in range(len(placements))]  # type: ignore

    for c in range(board_area):
        model.Add(sum(x[i] for i in by_cell[c]) == 1)  # type: ignore

    if require_all_stones:
        idx_by_stone = {}
        for i, (stone_key, *_) in enumerate(placements):
            idx_by_stone.setdefault(stone_key, []).append(i)
        for stone in analysis.stones:
            if stone.key in idx_by_stone:
                model.Add(sum(x[i] for i in idx_by_stone[stone.key]) >= 1)  # type: ignore

    solver = cp_model.CpSolver()  # type: ignore
    solver.parameters.max_time_in_seconds = time_limit_sec  # type: ignore
    solver.parameters.num_search_workers = 1  # type: ignore

    status = solver.Solve(model)  # type: ignore
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    chosen = [i for i in range(len(placements)) if solver.Value(x[i]) == 1]

    usage_counts = {stone.key: 0 for stone in analysis.stones}
    placement_results: list[ModularPlacement] = []

    for pidx in chosen:
        stone_key, ox, oy, w, h, rotated, cells = placements[pidx]
        usage_counts[stone_key] += 1
        placement_results.append(ModularPlacement(
            stone_key=stone_key, x_u=ox, y_u=oy, width_u=w, height_u=h,
            rotated=rotated, wraps_x=(ox + w) > width_u, wraps_y=(oy + h) > height_u,
        ))

    final_usage = {k: v for k, v in usage_counts.items() if v > 0}

    mode = ("wrapped+sheared" if wrapping_enabled and shear_offset else
            "wrapped" if wrapping_enabled else
            f"sheared(S={shear_offset})" if shear_offset else "rectangular")

    return ModularSolveResult(
        slug=analysis.slug, name=analysis.name, module_mm=analysis.module_mm,
        board_width_u=width_u, board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        placements=placement_results, usage_counts=final_usage,
        shear_offset=shear_offset, wrapping_enabled=wrapping_enabled,
        notes=[f"solver: cpsat unified modular ({mode})"],
        lattice_W=width_u if shear_offset > 0 else None,
        lattice_H=height_u if shear_offset > 0 else None,
        lattice_S=shear_offset if shear_offset > 0 else None,
        counts=final_usage if shear_offset > 0 else None,
    )


def solve_sheared(lattice, counts: dict[str, int], analysis: ModularProductAnalysis, *,
                  time_limit_sec: float = 2.0) -> ModularSolveResult | None:
    """Backward compatible wrapper for old solve_sheared."""
    result = _solve_with_analysis(lattice.W, lattice.H, analysis, True,
                                 lattice.S, False, time_limit_sec)
    if result:
        result.counts = counts
    return result


def solve_modular_tori(product, width_u: int, height_u: int,
                       require_all_stones: bool = True, max_solutions: int = 8,
                       time_limit_sec: float = 2.0) -> ModularSolveBatch:
    """Solve wrapped/toroidal modular rectangles."""
    return solve_modular_rectangles(product, width_u, height_u, require_all_stones,
                                   max_solutions, 0, True, time_limit_sec)


def solve_modular_rectangle(product, width_u: int, height_u: int,
                            require_all_stones: bool = True,
                            shear_offset: int = 0,
                            wrapping_enabled: bool = False) -> ModularSolveResult:
    """Solve for a single modular rectangle."""
    batch = solve_modular_rectangles(product, width_u, height_u, require_all_stones,
                                    1, shear_offset, wrapping_enabled)
    if not batch.solutions:
        raise ValueError("No solution found")
    return batch.solutions[0]


def solve_modular_rectangles(product, width_u: int, height_u: int,
                             require_all_stones: bool = True, max_solutions: int = 8,
                             shear_offset: int = 0, wrapping_enabled: bool = False,
                             time_limit_sec: float = 2.0) -> ModularSolveBatch:
    """Solve for modular rectangles with wrapping and/or shear."""
    from paver_patterns.domain.modular_analysis import analyze_modular_product

    analysis = analyze_modular_product(product)
    result = _solve_with_analysis(width_u, height_u, analysis, require_all_stones,
                                 shear_offset, wrapping_enabled, time_limit_sec)

    if not result:
        raise ValueError("No solution found")

    return ModularSolveBatch(
        slug=analysis.slug, name=analysis.name, module_mm=analysis.module_mm,
        board_width_u=width_u, board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        solution_count=1, solutions=[result], notes=[],
    )
