from __future__ import annotations

import math
import time
from dataclasses import dataclass

from ortools.sat.python import cp_model
from pydantic import BaseModel

from paver_patterns.domain.modular_analysis import ModularProductAnalysis


@dataclass(frozen=True)
class Lattice:
    W: int  # repeat width in units
    H: int  # repeat height in units
    S: int  # horizontal shear offset (0 = rectangular torus)

    @property
    def area(self) -> int:
        return self.W * self.H


class ShearedPlacement(BaseModel):
    stone_key: str
    origin_x: int
    origin_y: int
    width_u: int
    height_u: int
    rotated: bool
    wraps_x: bool
    wraps_y: bool


class ShearedSolveResult(BaseModel):
    slug: str
    name: str
    module_mm: int
    lattice_W: int
    lattice_H: int
    lattice_S: int
    k: int
    counts: dict[str, int]
    placements: list[ShearedPlacement]
    notes: list[str] = []


def _canonical_xy(x: int, y: int, lat: Lattice) -> tuple[int, int]:
    k = math.floor(y / lat.H)
    y0 = y - k * lat.H
    x0 = x - k * lat.S
    return (x0 % lat.W, y0)


def _cell_index(x: int, y: int, lat: Lattice) -> int:
    xx, yy = _canonical_xy(x, y, lat)
    return yy * lat.W + xx


def _rect_cells(ox: int, oy: int, w: int, h: int, lat: Lattice) -> tuple[int, ...] | None:
    seen: set[int] = set()
    cells: list[int] = []
    for dy in range(h):
        for dx in range(w):
            ci = _cell_index(ox + dx, oy + dy, lat)
            if ci in seen:
                return None
            seen.add(ci)
            cells.append(ci)
    cells.sort()
    return tuple(cells)


def _all_placements(
    lat: Lattice,
    analysis: ModularProductAnalysis,
) -> tuple[list[tuple[str, int, int, int, int, bool, bool, bool, tuple[int, ...]]], dict[int, list[int]]]:
    # Returns (placements_list, by_cell)
    # placement tuple: (stone_key, ox, oy, w, h, rotated, wraps_x, wraps_y, cells)
    placements: list[tuple[str, int, int, int, int, bool, bool, bool, tuple[int, ...]]] = []
    by_cell: dict[int, list[int]] = {i: [] for i in range(lat.area)}

    for stone in analysis.stones:
        for variant in stone.variants:
            for oy in range(lat.H):
                for ox in range(lat.W):
                    cells = _rect_cells(ox, oy, variant.width_u, variant.height_u, lat)
                    if cells is None:
                        continue
                    wraps_x = (ox + variant.width_u) > lat.W
                    wraps_y = (oy + variant.height_u) > lat.H
                    idx = len(placements)
                    placements.append((
                        stone.key, ox, oy,
                        variant.width_u, variant.height_u,
                        variant.rotated, wraps_x, wraps_y,
                        cells,
                    ))
                    for c in cells:
                        by_cell[c].append(idx)

    return placements, by_cell


def _has_full_seam_v1(owner: list[int | None], lat: Lattice) -> bool:
    """True if there's a full seam between x=W-1 and x=0 for every row."""
    W, H = lat.W, lat.H
    for y in range(H):
        L = owner[y * W + (W - 1)]
        R = owner[y * W + 0]
        if L is None or R is None or L == R:
            return False
    return True


def _has_full_seam_v2(owner: list[int | None], lat: Lattice) -> bool:
    """True if there's a full seam along the v2 boundary (sheared bottom-top)."""
    W, H, S = lat.W, lat.H, lat.S
    for x in range(W):
        T = owner[(H - 1) * W + x]
        B = owner[0 * W + ((x + S) % W)]
        if T is None or B is None or T == B:
            return False
    return True


def solve_sheared(
    lat: Lattice,
    counts: dict[str, int],
    analysis: ModularProductAnalysis,
    *,
    time_limit_sec: float = 2.0,
) -> ShearedSolveResult | None:
    """
    Find one valid tiling of `lat` using exactly `counts` stones.
    Returns None if infeasible or timed out.
    """
    placements, by_cell = _all_placements(lat, analysis)

    if not placements:
        return None

    placed_stone_keys = {p[0] for p in placements}
    if any(cnt > 0 and key not in placed_stone_keys for key, cnt in counts.items()):
        return None

    idx_by_stone: dict[str, list[int]] = {}
    for i, p in enumerate(placements):
        idx_by_stone.setdefault(p[0], []).append(i)

    seam_cuts: list[str] = []
    t0 = time.time()

    for _ in range(20):
        elapsed = time.time() - t0
        if elapsed >= time_limit_sec:
            return None

        model = cp_model.CpModel()
        x = [model.NewBoolVar(f"x_{i}") for i in range(len(placements))]  # type: ignore

        for c in range(lat.area):
            model.Add(sum(x[i] for i in by_cell[c]) == 1)  # type: ignore

        for stone_key, need in counts.items():
            idxs = idx_by_stone.get(stone_key, [])
            if need == 0:
                for i in idxs:
                    model.Add(x[i] == 0)  # type: ignore
            else:
                model.Add(sum(x[i] for i in idxs) == need)  # type: ignore

        # Require at least one y-wrapping placement (genuine interlocking)
        wrap_y_idxs = [i for i, p in enumerate(placements) if p[7]]
        if wrap_y_idxs:
            model.Add(sum(x[i] for i in wrap_y_idxs) >= 1)  # type: ignore

        for cut in seam_cuts:
            if cut == "v1":
                wrap_x_idxs = [i for i, p in enumerate(placements) if p[6]]
                if wrap_x_idxs:
                    model.Add(sum(x[i] for i in wrap_x_idxs) >= 1)  # type: ignore
            elif cut == "v2":
                if wrap_y_idxs:
                    model.Add(sum(x[i] for i in wrap_y_idxs) >= 1)  # type: ignore

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(0.1, time_limit_sec - elapsed)  # type: ignore
        solver.parameters.num_search_workers = 1  # type: ignore

        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):  # type: ignore
            return None

        chosen = [i for i in range(len(placements)) if solver.Value(x[i]) == 1]

        owner: list[int | None] = [None] * lat.area
        for pidx in chosen:
            for c in placements[pidx][8]:
                owner[c] = pidx

        if _has_full_seam_v1(owner, lat):
            seam_cuts.append("v1")
            continue
        if _has_full_seam_v2(owner, lat):
            seam_cuts.append("v2")
            continue

        result_placements = [
            ShearedPlacement(
                stone_key=placements[i][0],
                origin_x=placements[i][1],
                origin_y=placements[i][2],
                width_u=placements[i][3],
                height_u=placements[i][4],
                rotated=placements[i][5],
                wraps_x=placements[i][6],
                wraps_y=placements[i][7],
            )
            for i in chosen
        ]

        return ShearedSolveResult(
            slug=analysis.slug,
            name=analysis.name,
            module_mm=analysis.module_mm,
            lattice_W=lat.W,
            lattice_H=lat.H,
            lattice_S=lat.S,
            k=counts.get(next(iter(counts)), 0),
            counts=counts,
            placements=result_placements,
            notes=[f"solver: cpsat sheared ({lat.W}×{lat.H}, S={lat.S})"],
        )

    return None


def enumerate_lattices(
    area: int,
    *,
    max_W: int,
    max_H: int,
    max_shear: int | None = None,
    require_shear: bool = False,
) -> list[Lattice]:
    lattices: list[Lattice] = []
    for W in range(1, min(max_W, area) + 1):
        if area % W != 0:
            continue
        H = area // W
        if H > max_H:
            continue
        s_max = W - 1
        if max_shear is not None:
            s_max = min(s_max, max_shear)
        s_start = 1 if require_shear else 0
        for S in range(s_start, s_max + 1):
            lattices.append(Lattice(W, H, S))

    # compact first (small perimeter), then prefer shear > 0 within same perimeter
    lattices.sort(key=lambda lat: (lat.W + lat.H, 0 if lat.S > 0 else 1, lat.S))
    return lattices
