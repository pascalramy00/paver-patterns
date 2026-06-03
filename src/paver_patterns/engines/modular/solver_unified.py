"""
Unified modular solver supporting three modes:
- Rectangular: wrapping=False, shear=0
- Wrapped (torus): wrapping=True, shear=0
- Sheared (interlocking): wrapping=False, shear>0

All three modes use the same CP-SAT solver with different coordinate systems.
"""
from __future__ import annotations

import math
import time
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
    x: int,
    y: int,
    board_width_u: int,
    board_height_u: int,
    shear_offset: int,
    wrapping_enabled: bool,
) -> tuple[int, int]:
    """Get canonical (wrapped) coordinates for a position.

    When shear_offset > 0, applies sheared lattice with shear on X.
    When wrapping_enabled, applies toroidal wrapping (both axes).
    Without shear or wrapping, applies rectangular grid (no wrapping).
    """
    if shear_offset > 0:
        # Sheared lattice: apply shear offset based on Y position
        k = math.floor(y / board_height_u)
        y0 = y - k * board_height_u
        x0 = x - k * shear_offset
        x_wrapped = x0 % board_width_u
        y_wrapped = y0 if not wrapping_enabled else y % board_height_u
        return (x_wrapped, y_wrapped)
    else:
        # Regular grid: apply toroidal wrapping if enabled
        if wrapping_enabled:
            return (x % board_width_u, y % board_height_u)
        else:
            return (x, y)  # Rectangular: no wrapping, will be checked in _rect_cells


def _cell_index(
    x: int,
    y: int,
    board_width_u: int,
    board_height_u: int,
    shear_offset: int,
    wrapping_enabled: bool,
) -> int:
    xx, yy = _canonical_xy(x, y, board_width_u, board_height_u, shear_offset, wrapping_enabled)
    return yy * board_width_u + xx


def _rect_cells(
    ox: int,
    oy: int,
    w: int,
    h: int,
    board_width_u: int,
    board_height_u: int,
    shear_offset: int,
    wrapping_enabled: bool,
) -> tuple[int, ...] | None:
    """Get cell indices for a rectangle, handling wrapping and shear."""
    seen: set[int] = set()
    cells: list[int] = []

    for dy in range(h):
        for dx in range(w):
            ci = _cell_index(ox + dx, oy + dy, board_width_u, board_height_u, shear_offset, wrapping_enabled)

            # For non-wrapping mode, reject if placement goes out of bounds
            if not wrapping_enabled:
                if ox + dx >= board_width_u or oy + dy >= board_height_u:
                    return None

            if ci in seen:
                return None
            seen.add(ci)
            cells.append(ci)

    cells.sort()
    return tuple(cells)


def solve_modular_rectangle(
    product,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
    shear_offset: int = 0,
    wrapping_enabled: bool = False,
) -> ModularSolveResult:
    """Solve for a single modular rectangle with optional shear/wrapping."""
    batch = solve_modular_rectangles(
        product=product,
        width_u=width_u,
        height_u=height_u,
        require_all_stones=require_all_stones,
        max_solutions=1,
        shear_offset=shear_offset,
        wrapping_enabled=wrapping_enabled,
    )
    if not batch.solutions:
        raise ValueError("No solution found")
    return batch.solutions[0]


def solve_modular_rectangles(
    product,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
    max_solutions: int = 8,
    shear_offset: int = 0,
    wrapping_enabled: bool = False,
    time_limit_sec: float = 2.0,
) -> ModularSolveBatch:
    """Solve for modular rectangles with wrapping and/or shear."""
    from paver_patterns.domain.modular_analysis import analyze_modular_product

    analysis = analyze_modular_product(product)

    board_area = width_u * height_u
    placements: list[tuple[str, int, int, int, int, bool, tuple[int, ...]]] = []
    by_cell: dict[int, list[int]] = {i: [] for i in range(board_area)}

    # Generate all possible placements
    for stone in analysis.stones:
        for variant in stone.variants:
            for oy in range(height_u):
                for ox in range(width_u):
                    cells = _rect_cells(
                        ox, oy,
                        variant.width_u, variant.height_u,
                        width_u, height_u,
                        shear_offset,
                        wrapping_enabled,
                    )
                    if cells is None:
                        continue

                    wraps_x = (ox + variant.width_u) > width_u
                    wraps_y = (oy + variant.height_u) > height_u
                    idx = len(placements)
                    placements.append((
                        stone.key, ox, oy,
                        variant.width_u, variant.height_u,
                        variant.rotated,
                        cells,
                    ))
                    for c in cells:
                        by_cell[c].append(idx)

    if not placements:
        raise ValueError("No valid placements for this board size")

    # Solve with CP-SAT
    solutions: list[ModularSolveResult] = []
    t0 = time.time()

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x_{i}") for i in range(len(placements))]

    # Every cell must be covered exactly once
    for c in range(board_area):
        model.Add(sum(x[i] for i in by_cell[c]) == 1)

    # Stone count constraints
    if require_all_stones:
        idx_by_stone = {}
        for i, (stone_key, *_) in enumerate(placements):
            idx_by_stone.setdefault(stone_key, []).append(i)

        for stone in analysis.stones:
            if stone.key in idx_by_stone:
                model.Add(sum(x[i] for i in idx_by_stone[stone.key]) >= 1)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_search_workers = 1

    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError("No solution found")

    chosen = [i for i in range(len(placements)) if solver.Value(x[i]) == 1]

    usage_counts: dict[str, int] = {stone.key: 0 for stone in analysis.stones}
    placement_results: list[ModularPlacement] = []

    for pidx in chosen:
        stone_key, ox, oy, w, h, rotated, cells = placements[pidx]
        usage_counts[stone_key] += 1
        placement_results.append(
            ModularPlacement(
                stone_key=stone_key,
                x_u=ox,
                y_u=oy,
                width_u=w,
                height_u=h,
                rotated=rotated,
                wraps_x=(ox + w) > width_u,
                wraps_y=(oy + h) > height_u,
            )
        )

    mode_str = ""
    if wrapping_enabled and shear_offset > 0:
        mode_str = f"wrapped + sheared (S={shear_offset})"
    elif wrapping_enabled:
        mode_str = "wrapped/toroidal"
    elif shear_offset > 0:
        mode_str = f"sheared (S={shear_offset})"
    else:
        mode_str = "rectangular"

    result = ModularSolveResult(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        placements=placement_results,
        usage_counts={k: v for k, v in usage_counts.items() if v > 0},
        shear_offset=shear_offset,
        wrapping_enabled=wrapping_enabled,
        notes=[f"solver: cpsat unified modular ({mode_str})"],
    )

    return ModularSolveBatch(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        solution_count=1,
        solutions=[result],
        notes=[],
    )
