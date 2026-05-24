#!/usr/bin/env python3
# pyright: reportAttributeAccessIssue=false
"""
pavetile_periodic_outline_v3.py

Solve a periodic tiling on a sheared lattice (parallelogram fundamental domain),
then render a plane patch SVG where the *repeating unit* is outlined everywhere.

You get:
  - JSON (stdout + optional --json-out)
  - SVG preview of N×M repeats with thick outlines around each repeat parallelogram
    (THIS is what repeats), not the SVG frame, not individual stones.

Lattice:
  v1=(W,0)
  v2=(S,H) with 0<=S<W

Wrap:
  (x,y) ~ (x + aW + bS, y + bH)

Stones:
  axis-aligned rectangles, optional 90° rotation

Hard constraints:
  - exact cover of the canonical W×H cells
  - exact counts
  - interlock: at least wrap_y_min placements wrap across y boundary
  - forbid full "frame seams" along v1 and v2 boundaries
"""

from __future__ import annotations
import argparse
import json
import math
import random
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


# ----------------------------
# Data
# ----------------------------

@dataclass(frozen=True)
class Stone:
    name: str
    w: int
    h: int

    @property
    def area(self) -> int:
        return self.w * self.h


@dataclass(frozen=True)
class Variant:
    name: str
    w: int
    h: int


@dataclass(frozen=True)
class Lattice:
    W: int
    H: int
    S: int

    @property
    def area(self) -> int:
        return self.W * self.H

    def to_json(self) -> Dict[str, Any]:
        return {"W": self.W, "H": self.H, "S": self.S, "v1": [self.W, 0], "v2": [self.S, self.H]}


@dataclass(frozen=True)
class Placement:
    stone: str
    origin_x: int
    origin_y: int
    w: int
    h: int
    cells: Tuple[int, ...]
    wraps_x: bool
    wraps_y: bool

    def to_json(self) -> Dict[str, Any]:
        return {
            "stone": self.stone,
            "origin": {"x": self.origin_x, "y": self.origin_y},
            "size": {"w": self.w, "h": self.h},
            "wraps": {"x": self.wraps_x, "y": self.wraps_y},
            "cells": list(self.cells),
        }


# ----------------------------
# Loaders
# ----------------------------

def scale_counts(ratios: Dict[str, int], k: int) -> Dict[str, int]:
    if k < 1:
        raise ValueError("k must be >= 1")
    return {name: v * k for name, v in ratios.items()}


def compute_total_area(stones: List[Stone], counts: Dict[str, int]) -> int:
    stone_map = {s.name: s for s in stones}
    total = 0
    for name, cnt in counts.items():
        if cnt > 0:
            if name not in stone_map:
                raise ValueError(f"Unknown stone in ratios: {name}")
            total += stone_map[name].area * cnt
    return total


def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_stones(path: str) -> List[Stone]:
    data = load_json(path)
    if not isinstance(data, list):
        raise ValueError("stones.json must be a list of {name,w,h}")
    out: List[Stone] = []
    for i, r in enumerate(data):
        if not isinstance(r, dict):
            raise ValueError(f"stones.json[{i}] must be an object")
        name = r.get("name") or r.get("stone") or r.get("id")
        w = r.get("w") or r.get("width")
        h = r.get("h") or r.get("height")
        if not isinstance(name, str) or not isinstance(w, int) or not isinstance(h, int):
            raise ValueError(
                f"stones.json[{i}] must have name (str), w/h (int)")
        if w <= 0 or h <= 0:
            raise ValueError(f"stones.json[{i}] w/h must be > 0")
        out.append(Stone(name=name, w=w, h=h))
    return out


def load_counts(path: str) -> Dict[str, int]:
    data = load_json(path)
    if isinstance(data, dict):
        out: Dict[str, int] = {}
        for k, v in data.items():
            if not isinstance(k, str) or not isinstance(v, int) or v < 0:
                raise ValueError(
                    "ratios.json dict must be {stoneName: nonnegativeInt}")
            out[k] = v
        return out

    if isinstance(data, list):
        out: Dict[str, int] = {}
        for i, r in enumerate(data):
            if not isinstance(r, dict):
                raise ValueError(f"ratios.json[{i}] must be an object")
            name = r.get("stone") or r.get("name") or r.get("id")
            cnt = r.get("count")
            if not isinstance(name, str) or not isinstance(cnt, int) or cnt < 0:
                raise ValueError(
                    f"ratios.json[{i}] must have stone/name and nonnegative count")
            out[name] = cnt
        return out

    raise ValueError("ratios.json must be a dict or a list of {stone,count}")


# ----------------------------
# Wrap math
# ----------------------------

def canonical_xy(x: int, y: int, lat: Lattice) -> Tuple[int, int]:
    # reduce by vertical wraps: subtract k*v2
    k = math.floor(y / lat.H)
    y0 = y - k * lat.H
    x0 = x - k * lat.S
    return (x0 % lat.W, y0)


def cell_index(x: int, y: int, lat: Lattice) -> int:
    xx, yy = canonical_xy(x, y, lat)
    return yy * lat.W + xx


# ----------------------------
# Placement enumeration
# ----------------------------


def rect_cells(ox: int, oy: int, w: int, h: int, lat: Lattice) -> Optional[Tuple[int, ...]]:
    seen: Set[int] = set()
    cells: List[int] = []
    for dy in range(h):
        for dx in range(w):
            ci = cell_index(ox + dx, oy + dy, lat)
            if ci in seen:
                return None
            seen.add(ci)
            cells.append(ci)
    cells.sort()
    return tuple(cells)


def build_variants(stones: List[Stone], allow_rotate: bool) -> Dict[str, List[Variant]]:
    out: Dict[str, List[Variant]] = {}
    for s in stones:
        vs = [Variant(s.name, s.w, s.h)]
        if allow_rotate and s.w != s.h:
            vs.append(Variant(s.name, s.h, s.w))
        # dedupe same dims
        uniq: List[Variant] = []
        seen = set()
        for v in vs:
            key = (v.w, v.h)
            if key in seen:
                continue
            seen.add(key)
            uniq.append(v)
        out[s.name] = uniq
    return out


def all_placements_for_lattice(lat: Lattice, variants_by_name: Dict[str, List[Variant]]) -> Tuple[List[Placement], Dict[int, List[int]]]:
    placements: List[Placement] = []
    by_cell: Dict[int, List[int]] = {i: [] for i in range(lat.area)}

    for name, vars_ in variants_by_name.items():
        for v in vars_:
            for oy in range(lat.H):
                for ox in range(lat.W):
                    cells = rect_cells(ox, oy, v.w, v.h, lat)
                    if cells is None:
                        continue
                    wraps_x = (ox + v.w) > lat.W
                    wraps_y = (oy + v.h) > lat.H
                    p = Placement(name, ox, oy, v.w, v.h,
                                  cells, wraps_x, wraps_y)
                    idx = len(placements)
                    placements.append(p)
                    for c in cells:
                        by_cell[c].append(idx)

    return placements, by_cell


# ----------------------------
# Lattice enumeration
# ----------------------------

def lattice_ok(W: int, H: int, S: int, *, min_w: int, min_h: int, max_aspect: Optional[float], require_shear: bool) -> bool:
    if W < min_w or H < min_h:
        return False
    if not (0 <= S < W):
        return False
    if require_shear and S == 0:
        return False
    if max_aspect is not None:
        ar = max(W / H, H / W)
        if ar > max_aspect:
            return False
    return True


def enumerate_lattices(area: int, *, max_w: int, max_h: int, max_shear: Optional[int],
                       min_w: int, min_h: int, max_aspect: Optional[float], require_shear: bool,
                       prefer_compact: bool) -> Iterable[Lattice]:
    rects: List[Tuple[int, int]] = []
    for W in range(1, min(max_w, area) + 1):
        if area % W != 0:
            continue
        H = area // W
        if 1 <= H <= max_h:
            rects.append((W, H))

    if prefer_compact:
        rects.sort(key=lambda wh: (wh[0] + wh[1], max(wh[0], wh[1])))

    for (W, H) in rects:
        s_limit = W - 1
        if max_shear is not None:
            s_limit = min(s_limit, max_shear)
        s_start = 1 if require_shear else 0
        for S in range(s_start, s_limit + 1):
            if lattice_ok(W, H, S, min_w=min_w, min_h=min_h, max_aspect=max_aspect, require_shear=require_shear):
                yield Lattice(W, H, S)


def lattice_rank(lat: Lattice) -> Tuple[int, int]:
    # smaller perimeter first, prefer nonzero shear
    perim = lat.W + lat.H
    shear_bias = 0 if lat.S != 0 else 10_000
    return (perim, shear_bias + abs(lat.S))


# ----------------------------
# Seam checks (reject "grid frame lines")
# ----------------------------

def has_full_vertical_cut_any(owner: List[Optional[int]], lat: Lattice) -> bool:
    # Any cut between columns x=cut-1 and x=cut that is a full seam for all y
    W, H = lat.W, lat.H
    for cut in range(1, W):
        lx = cut - 1
        rx = cut
        full = True
        for y in range(H):
            L = owner[y * W + lx]
            R = owner[y * W + rx]
            if L is None or R is None or L == R:
                full = False
                break
        if full:
            return True
    return False


def has_full_horizontal_cut_any(owner: List[Optional[int]], lat: Lattice) -> bool:
    # Any cut between rows y=cut-1 and y=cut that is a full seam for all x
    W, H = lat.W, lat.H
    for cut in range(1, H):
        ty = cut - 1
        by = cut
        full = True
        for x in range(W):
            T = owner[ty * W + x]
            B = owner[by * W + x]
            if T is None or B is None or T == B:
                full = False
                break
        if full:
            return True
    return False


def max_vertical_seam_run(owner: List[Optional[int]], lat: Lattice) -> int:
    W, H = lat.W, lat.H
    best = 0
    for cut in range(W):  # seam between x=cut-1 and x=cut
        lx = (cut - 1) % W
        rx = cut % W
        run = 0
        for y in range(H):
            L = owner[y * W + lx]
            R = owner[y * W + rx]
            seam = (L is not None and R is not None and L != R)
            run = run + 1 if seam else 0
            best = max(best, run)
    return best


def max_horizontal_seam_run(owner: List[Optional[int]], lat: Lattice) -> int:
    W, H = lat.W, lat.H
    best = 0
    for cut in range(H):  # seam between y=cut-1 and y=cut
        ty = (cut - 1) % H
        by = cut % H
        run = 0
        for x in range(W):
            T = owner[ty * W + x]
            B = owner[by * W + x]
            seam = (T is not None and B is not None and T != B)
            run = run + 1 if seam else 0
            best = max(best, run)
    return best


def has_full_seam_v1(owner: List[Optional[int]], lat: Lattice) -> bool:
    # seam between x=W-1 and x=0
    W, H = lat.W, lat.H
    for y in range(H):
        L = owner[y * W + (W - 1)]
        R = owner[y * W + 0]
        if L is None or R is None or L == R:
            return False
    return True


def has_full_seam_v2(owner: List[Optional[int]], lat: Lattice) -> bool:
    # seam between y=H-1 and y=0 with shear: (x,H-1) touches (x+S,0)
    W, H, S = lat.W, lat.H, lat.S
    for x in range(W):
        T = owner[(H - 1) * W + x]
        B = owner[0 * W + ((x + S) % W)]
        if T is None or B is None or T == B:
            return False
    return True


# ----------------------------
# Solver
# ----------------------------

class DeadlineExceeded(Exception):
    pass


def solve_first(
    lat: Lattice,
    counts: Dict[str, int],
    placements: List[Placement],
    by_cell: Dict[int, List[int]],
    *,
    wrap_y_min: int,
    wrap_x_min: int,
    forbid_full_seams: bool,
    forbid_internal_seams: bool,
    max_vseam_run: Optional[int],
    max_hseam_run: Optional[int],
    deadline: float,
    seed: int,
) -> Optional[Tuple[List[Placement], Dict[str, Any]]]:
    rng = random.Random(seed)
    total = lat.area
    owner: List[Optional[int]] = [None] * total
    remaining = dict(counts)
    chosen: List[int] = []
    wrap_y_used = 0
    wrap_x_used = 0
    nodes = 0
    areas = [p.w * p.h for p in placements]

    def next_unfilled() -> Optional[int]:
        for i in range(total):
            if owner[i] is None:
                return i
        return None

    def can_place(pidx: int) -> bool:
        p = placements[pidx]
        if remaining.get(p.stone, 0) <= 0:
            return False
        for c in p.cells:
            if owner[c] is not None:
                return False
        return True

    def place(pidx: int) -> None:
        nonlocal wrap_y_used, wrap_x_used
        p = placements[pidx]
        for c in p.cells:
            # owner[c] = p.stone
            owner[c] = pidx
        remaining[p.stone] -= 1
        if p.wraps_x:
            wrap_x_used += 1
        if p.wraps_y:
            wrap_y_used += 1
        chosen.append(pidx)

    def unplace(pidx: int) -> None:
        nonlocal wrap_y_used, wrap_x_used
        p = placements[pidx]
        for c in p.cells:
            owner[c] = None
        remaining[p.stone] += 1
        if p.wraps_x:
            wrap_x_used -= 1
        if p.wraps_y:
            wrap_y_used -= 1
        chosen.pop()

    def rec() -> bool:
        nonlocal nodes
        if time.time() > deadline:
            raise DeadlineExceeded()

        nodes += 1
        c0 = next_unfilled()
        if c0 is None:
            if any(v != 0 for v in remaining.values()):
                return False
            if wrap_x_used < wrap_x_min:
                return False
            if wrap_y_used < wrap_y_min:
                return False
            if max_vseam_run is not None:
                if max_vertical_seam_run(owner, lat) > max_vseam_run:
                    return False
            if max_hseam_run is not None:
                if max_horizontal_seam_run(owner, lat) > max_hseam_run:
                    return False
            if forbid_full_seams:
                if has_full_seam_v1(owner, lat):
                    return False
                if has_full_seam_v2(owner, lat):
                    return False
            if forbid_internal_seams:
                if has_full_vertical_cut_any(owner, lat):
                    return False
                if has_full_horizontal_cut_any(owner, lat):
                    return False
            return True

        cand = list(by_cell[c0])
        rng.shuffle(cand)
        cand.sort(key=lambda i: -areas[i])

        for pidx in cand:
            if not can_place(pidx):
                continue
            place(pidx)
            if rec():
                return True
            unplace(pidx)
        return False

    try:
        ok = rec()
    except DeadlineExceeded:
        return None

    if not ok:
        return None

    sol = [placements[i] for i in chosen]
    meta = {"nodes": nodes, "wrap_y_used": wrap_y_used,
            "wrap_x_used": wrap_x_used}
    return sol, meta


def solve_cpsat(
    lat: Lattice,
    counts: Dict[str, int],
    placements: List[Placement],
    by_cell: Dict[int, List[int]],
    *,
    wrap_y_min: int,
    wrap_x_min: int,
    forbid_full_seams: bool,
    forbid_internal_seams: bool,
    max_vseam_run: Optional[int],
    max_hseam_run: Optional[int],
    time_limit_sec: float,
    per_lattice_sec: Optional[float] = None,
    seed: int,
) -> Optional[Tuple[List[Placement], Dict[str, Any]]]:
    """
    CP-SAT exact cover model:
      - one boolean var per placement
      - each cell covered exactly once
      - exact counts by stone
      - wrap constraints (>= mins)

    Seam constraints:
      - hard to encode efficiently -> do as iterative "solve + cut" loop:
        If seam violation detected, add a cut forbidding that exact seam pattern and re-solve.
        This keeps model simple and robust.
    """
    from ortools.sat.python import cp_model

    t_start = time.time()
    # Time-slice: cap this lattice solve to per_lattice_sec if provided
    hard_cap = max(0.001, float(time_limit_sec))
    if per_lattice_sec is not None:
        hard_cap = min(hard_cap, max(0.001, float(per_lattice_sec)))

    # Precompute indices by stone
    idx_by_stone: Dict[str, List[int]] = {}
    for i, p in enumerate(placements):
        idx_by_stone.setdefault(p.stone, []).append(i)

    # Helper: build + solve once (supports incremental seam cuts)
    def build_model(seam_cuts: List[Tuple[str, int]]) -> Tuple[Any, List[Any]]:
        model = cp_model.CpModel()
        x: List[Any] = [model.NewBoolVar(f"x_{i}")
                        for i in range(len(placements))]

        # Exact cover: each cell covered exactly once
        for c in range(lat.area):
            model.Add(sum(x[i] for i in by_cell[c]) == 1)

        # Exact counts
        for stone, need in counts.items():
            if need <= 0:
                # forbid any placements of this stone
                for i in idx_by_stone.get(stone, []):
                    model.Add(x[i] == 0)
            else:
                model.Add(sum(x[i]
                          for i in idx_by_stone.get(stone, [])) == need)

        # Wrap mins
        if wrap_x_min > 0:
            model.Add(
                sum(x[i] for i, p in enumerate(placements)
                    if p.wraps_x) >= wrap_x_min
            )
        if wrap_y_min > 0:
            model.Add(
                sum(x[i] for i, p in enumerate(placements)
                    if p.wraps_y) >= wrap_y_min
            )

        # Seam cuts: ("v1", _) or ("v2", _)
        # We represent a forbidden seam by requiring at least one boundary-adjacent pair be same placement.
        # For v1: for all y, owner[y,W-1] != owner[y,0] is forbidden; so we cut by forcing EXISTS y such that owner equal.
        # For v2: for all x, owner[H-1,x] != owner[0,(x+S)%W] is forbidden; cut similarly.
        # Encoding "exists equal owner" is tricky with placement vars; we encode a weaker but effective cut:
        # require at least one placement that covers both boundary-adjacent cells (a "bridging" placement) to be selected.
        # For rectangles, bridging across those boundaries is exactly "wraps_x" or "wraps_y" in the right direction.
        for kind, _ in seam_cuts:
            if kind == "v1":
                # to avoid full seam along v1 boundary, force at least one wraps_x placement
                model.Add(sum(x[i] for i, p in enumerate(
                    placements) if p.wraps_x) >= 1)
            elif kind == "v2":
                # to avoid full seam along v2 boundary, force at least one wraps_y placement
                model.Add(sum(x[i] for i, p in enumerate(
                    placements) if p.wraps_y) >= 1)

        return model, x

    seam_cuts: List[Tuple[str, int]] = []
    best_meta: Dict[str, Any] = {}

    # Iterate: solve -> check seams -> if violated, add cut and retry (until time runs out)
    for it in range(20):  # hard cap to avoid infinite loops
        elapsed = time.time() - t_start
        remaining = hard_cap - elapsed
        if remaining <= 0:
            return None

        model, x = build_model(seam_cuts)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = remaining
        solver.parameters.random_seed = seed
        solver.parameters.num_search_workers = 8  # use CPUs
        # solver.parameters.log_search_progress = True  # optionally enable

        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None

        chosen = [i for i in range(len(placements)) if solver.Value(x[i]) == 1]

        # Build owner grid to reuse your seam checkers
        owner: List[Optional[int]] = [None] * lat.area
        for pidx in chosen:
            for c in placements[pidx].cells:
                owner[c] = pidx

        # Sanity: exact cover ensured, but keep safe
        if any(v is None for v in owner):
            return None

        # Optional seam-run limits
        if max_vseam_run is not None and max_vertical_seam_run(owner, lat) > max_vseam_run:
            # not supported as constraints yet -> treat as reject (could add smarter cuts later)
            seam_cuts.append(("v1", it))  # cheap nudge
            continue
        if max_hseam_run is not None and max_horizontal_seam_run(owner, lat) > max_hseam_run:
            seam_cuts.append(("v2", it))
            continue

        # Forbid full seams
        if forbid_full_seams:
            if has_full_seam_v1(owner, lat):
                seam_cuts.append(("v1", it))
                continue
            if has_full_seam_v2(owner, lat):
                seam_cuts.append(("v2", it))
                continue

        # Forbid internal full cuts
        if forbid_internal_seams:
            if has_full_vertical_cut_any(owner, lat):
                # no direct cut encoding -> nudge by requiring a wraps_x somewhere
                seam_cuts.append(("v1", it))
                continue
            if has_full_horizontal_cut_any(owner, lat):
                seam_cuts.append(("v2", it))
                continue

        # Success
        sol = [placements[i] for i in chosen]
        wrap_x_used = sum(1 for i in chosen if placements[i].wraps_x)
        wrap_y_used = sum(1 for i in chosen if placements[i].wraps_y)

        best_meta = {
            "nodes": int(solver.NumBranches()),
            "conflicts": int(solver.NumConflicts()),
            "wall_time": float(solver.WallTime()),
            "wrap_x_used": wrap_x_used,
            "wrap_y_used": wrap_y_used,
            "iterations": it + 1,
            "seam_cuts": seam_cuts,
        }
        return sol, best_meta

    return None

# ----------------------------
# SVG: draw plane patch + outline the repeating unit (parallelogram) everywhere
# ----------------------------


def _parallelogram_points(lat: Lattice, off_x: int, off_y: int, scale: int) -> str:
    # corners in cell coords:
    # A=(0,0), B=(W,0), C=(W+S,H), D=(S,H)
    W, H, S = lat.W, lat.H, lat.S
    ax, ay = off_x * scale, off_y * scale
    bx, by = (off_x + W) * scale, off_y * scale
    cx, cy = (off_x + W + S) * scale, (off_y + H) * scale
    dx, dy = (off_x + S) * scale, (off_y + H) * scale
    return f"{ax},{ay} {bx},{by} {cx},{cy} {dx},{dy}"


def write_svg_pattern_outlined(
    path: str,
    lat: Lattice,
    placements: List[Placement],
    *,
    tiles_x: int,
    tiles_y: int,
    scale: int,
    stone_stroke: int,
    outline_stroke: int,
) -> None:
    # palette = ["#d1e8ff", "#d7f7d7", "#ffe5d1", "#f7d7f7",
    #            "#fff3b0", "#ccebd7", "#e2ddff", "#ffd1dc"]
    # names = sorted({p.stone for p in placements})
    # colors = {n: palette[i % len(palette)] for i, n in enumerate(names)}
    tile_palette = ["#d1e8ff", "#d7f7d7", "#ffe5d1", "#f7d7f7", "#fff3b0"]

    W, H, S = lat.W, lat.H, lat.S

    # Canvas bounds for the patch (axis-aligned bounding box in world coords)
    world_w = tiles_x * W + (tiles_y - 1) * S
    world_h = tiles_y * H
    cw, ch = world_w * scale, world_h * scale

    parts: List[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">')
    parts.append(
        f'<rect x="0" y="0" width="{cw}" height="{ch}" fill="white"/>')

    # --- Tint each supertile (parallelogram) lightly so repeats pop ---
    tile_fills = ["#ffffff", "#dcdcdc"]
    for j in range(tiles_y):
        for i in range(tiles_x):
            off_x = i * W + j * S
            off_y = j * H
            pts = _parallelogram_points(lat, off_x, off_y, scale)
            fill = tile_fills[(i + 2 * j) % len(tile_fills)]
            parts.append(
                f'<polygon points="{pts}" fill="{fill}" stroke="none" opacity="0.55"/>'
            )

    # Draw stones (as world rectangles for each copy).
    # NOTE: This intentionally shows the plane patch; edges of the PATCH can chop stones (normal).
    for j in range(tiles_y):
        for i in range(tiles_x):
            off_x = i * W + j * S
            off_y = j * H
            tile_fill = tile_palette[(i + 2 * j) % len(tile_palette)]
            for p in placements:
                x = (off_x + p.origin_x) * scale
                y = (off_y + p.origin_y) * scale
                w = p.w * scale
                h = p.h * scale
                parts.append(
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                    # f'fill="{color[p.stone]}" stroke="#222" stroke-width="{stone_stroke}"/>'
                    f'fill="{tile_fill}" fill-opacity="0.55" stroke="#222" stroke-width="{stone_stroke}"/>'
                )

    # NOW outline the repeating unit everywhere it appears:
    # each copy is the parallelogram spanned by v1 and v2 at that offset.
    if outline_stroke > 0:
        for j in range(tiles_y):
            for i in range(tiles_x):
                off_x = i * W + j * S
                off_y = j * H
                pts = _parallelogram_points(lat, off_x, off_y, scale)
                parts.append(
                    f'<polygon points="{pts}" fill="none" stroke="#000" stroke-width="{outline_stroke}"/>'
                )

    parts.append("</svg>")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


# ----------------------------
# Main
# ----------------------------

def main() -> None:
    ap = argparse.ArgumentParser()

    ap.add_argument("--stones", required=True)
    ap.add_argument("--ratios", required=True)

    # k handling
    ap.add_argument(
        "--k",
        type=int,
        default=None,
        help="Exact multiplier for ratios -> counts (overrides auto-k)",
    )
    ap.add_argument(
        "--k-min",
        type=int,
        default=1,
        help="Minimum k to try when using auto-k",
    )
    ap.add_argument(
        "--auto-k-max",
        type=int,
        default=1,
        help="Try k in [k-min..auto-k-max] until solvable",
    )

    ap.add_argument("--allow-rotate", action="store_true")
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--seed", type=int, default=12345)

    # lattice search controls
    ap.add_argument("--max-w", type=int, default=80)
    ap.add_argument("--max-h", type=int, default=80)
    ap.add_argument("--max-shear", type=int, default=None)

    ap.add_argument("--min-w", type=int, default=1)
    ap.add_argument("--min-h", type=int, default=1)
    ap.add_argument("--max-aspect", type=float, default=3.0)
    ap.add_argument("--require-shear", action="store_true", default=True)
    ap.add_argument("--prefer-compact", action="store_true", default=True)

    ap.add_argument("--wrap-y-min", type=int, default=1)
    ap.add_argument("--wrap-x-min", type=int, default=0)

    ap.add_argument(
        "--allow-full-seams",
        action="store_true",
        help="Disable seam rejection",
    )
    ap.add_argument(
        "--forbid-internal-seams",
        action="store_true",
        default=True,
        help="Reject any full-width/height seam inside the supertile",
    )
    ap.add_argument("--max-vseam-run", type=int, default=None)
    ap.add_argument("--max-hseam-run", type=int, default=None)

    # output
    ap.add_argument("--json-out", type=str, default=None)
    ap.add_argument("--svg-out", type=str, default="pattern.svg")

    ap.add_argument("--tiles-x", type=int, default=4)
    ap.add_argument("--tiles-y", type=int, default=4)
    ap.add_argument("--svg-scale", type=int, default=30)
    ap.add_argument("--stone-stroke", type=int, default=1)
    ap.add_argument("--outline-stroke", type=int, default=6)

    ap.add_argument("--engine", choices=["bt", "cpsat"], default="cpsat")
    ap.add_argument(
        "--per-lattice-sec",
        type=float,
        default=2.0,
        help="Time slice per lattice (CP-SAT budget cap).",
    )
    ap.add_argument("--per-k-sec", type=float, default=None,
                    help="Optional max seconds per k (defaults to remaining time)")

    args = ap.parse_args()

    t0 = time.time()
    deadline = t0 + max(0.001, args.time_limit)

    stones = load_stones(args.stones)
    ratios = load_counts(args.ratios)

    stone_map = {s.name: s for s in stones}
    for name in ratios.keys():
        if name not in stone_map:
            raise ValueError(f"ratios.json references unknown stone '{name}'")

    variants_by_name = build_variants(stones, allow_rotate=args.allow_rotate)

    # decide which k values to try
    if args.k is not None:
        if args.k < 1:
            raise ValueError("--k must be >= 1")
        k_values = [int(args.k)]
    else:
        kmin = max(1, int(args.k_min))
        kmax = max(kmin, int(args.auto_k_max))
        k_values = list(range(kmin, kmax + 1))

    solutions: List[Dict[str, Any]] = []
    lattices_tried = 0
    forbid_full_seams = (not args.allow_full_seams)

    total_area = 0
    solved = False

    for k in k_values:
        if time.time() > deadline:
            break

        if args.per_k_sec is not None:
            k_deadline = min(deadline, time.time() +
                             max(0.001, float(args.per_k_sec)))
        else:
            k_deadline = deadline
        k_deadline = min(deadline, time.time(
        ) + float(args.per_k_sec)) if args.per_k_sec else deadline

        counts = {name: v * k for name, v in ratios.items()}

        total_area = 0
        for name, cnt in counts.items():
            if cnt > 0:
                total_area += stone_map[name].area * cnt
        if total_area <= 0:
            continue

        lattices = list(
            enumerate_lattices(
                total_area,
                max_w=args.max_w,
                max_h=args.max_h,
                max_shear=args.max_shear,
                min_w=args.min_w,
                min_h=args.min_h,
                max_aspect=args.max_aspect,
                require_shear=args.require_shear,
                prefer_compact=args.prefer_compact,
            )
        )
        lattices.sort(key=lattice_rank)

        for lat in lattices:
            if time.time() > k_deadline:
                break

            lattices_tried += 1
            placements, by_cell = all_placements_for_lattice(
                lat, variants_by_name)

            possible = {p.stone for p in placements}
            if any(cnt > 0 and name not in possible for name, cnt in counts.items()):
                continue

            if args.engine == "bt":
                res = solve_first(
                    lat, counts, placements, by_cell,
                    wrap_y_min=max(0, args.wrap_y_min),
                    wrap_x_min=max(0, args.wrap_x_min),
                    forbid_full_seams=forbid_full_seams,
                    forbid_internal_seams=args.forbid_internal_seams,
                    max_vseam_run=args.max_vseam_run,
                    max_hseam_run=args.max_hseam_run,
                    deadline=k_deadline,
                    seed=args.seed ^ (k * 99991 + lat.W *
                                      1000003 + lat.H * 10007 + lat.S * 97),
                )
            else:
                res = solve_cpsat(
                    lat,
                    counts,
                    placements,
                    by_cell,
                    wrap_y_min=max(0, args.wrap_y_min),
                    wrap_x_min=max(0, args.wrap_x_min),
                    forbid_full_seams=forbid_full_seams,
                    forbid_internal_seams=args.forbid_internal_seams,
                    max_vseam_run=args.max_vseam_run,
                    max_hseam_run=args.max_hseam_run,
                    time_limit_sec=max(0.001, k_deadline - time.time()),
                    per_lattice_sec=args.per_lattice_sec,
                    seed=args.seed ^ (k * 99991 + lat.W *
                                      1000003 + lat.H * 10007 + lat.S * 97),
                )

            if res is None:
                continue

            sol, meta = res

            sol_json = {
                "k": k,
                "counts": counts,
                "lattice": lat.to_json(),
                "placements": [p.to_json() for p in sol],
                "stats": {
                    "cells": lat.area,
                    "placements": len(sol),
                    "wrap_y_used": meta["wrap_y_used"],
                    "wrap_x_used": meta["wrap_x_used"],
                    "nodes": meta["nodes"],
                    "elapsed_sec": round(time.time() - t0, 6),
                    "lattices_tried": lattices_tried,
                },
            }
            solutions.append(sol_json)

            # SVG: pattern patch + outline repeating unit (parallelogram) on every copy
            write_svg_pattern_outlined(
                args.svg_out,
                lat,
                sol,
                tiles_x=args.tiles_x,
                tiles_y=args.tiles_y,
                scale=args.svg_scale,
                stone_stroke=max(0, args.stone_stroke),
                outline_stroke=max(0, args.outline_stroke),
            )
            sol_json["svg_out"] = args.svg_out

            solved = True
            break

        if solved:
            break

    out = {
        "ok": True,
        "k_tried": k_values,
        "total_area": total_area,
        "elapsed_sec": round(time.time() - t0, 6),
        "lattices_tried": lattices_tried,
        "solutions": solutions,
        "note": "Tried k in order; SVG outlines the repeating unit (the parallelogram spanned by v1 and v2) on every copy in the plane patch.",
    }

    text = json.dumps(out, indent=2)
    print(text)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            f.write(text + "\n")


def run_from_web(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    payload contains:
      - stones_json (string)
      - ratios_json (string)
      - params (dict of args that mirror CLI flags)
    Returns the same JSON structure you print in main(), plus svg_path.
    """
    import tempfile
    import os

    params = payload["params"]
    stones_text = payload["stones_json"]
    ratios_text = payload["ratios_json"]

    with tempfile.TemporaryDirectory() as td:
        stones_path = os.path.join(td, "stones.json")
        ratios_path = os.path.join(td, "ratios.json")

        with open(stones_path, "w", encoding="utf-8") as f:
            f.write(stones_text)
        with open(ratios_path, "w", encoding="utf-8") as f:
            f.write(ratios_text)

        t0 = time.time()
        deadline = t0 + max(0.001, float(params.get("time_limit", 10.0)))

        stones = load_stones(stones_path)
        ratios = load_counts(ratios_path)

        # decide k values (same as CLI)
        k_param = params.get("k", None)
        if k_param not in (None, "", "null"):
            k = int(k_param)
            if k < 1:
                raise ValueError("k must be >= 1")
            k_values = [k]
        else:
            kmin = max(1, int(params.get("k_min", 1)))
            kmax = max(kmin, int(params.get("auto_k_max", 1)))
            k_values = list(range(kmin, kmax + 1))

        allow_rotate = bool(params.get("allow_rotate", False))
        seed = int(params.get("seed", 12345))

        # lattice controls
        max_w = int(params.get("max_w", 80))
        max_h = int(params.get("max_h", 80))
        max_shear = params.get("max_shear", None)
        max_shear = None if max_shear in (None, "", "null") else int(max_shear)

        min_w = int(params.get("min_w", 1))
        min_h = int(params.get("min_h", 1))
        max_aspect = float(params.get("max_aspect", 3.0))

        require_shear = bool(params.get("require_shear", True))
        prefer_compact = bool(params.get("prefer_compact", True))

        wrap_y_min = int(params.get("wrap_y_min", 1))
        wrap_x_min = int(params.get("wrap_x_min", 0))
        engine = str(params.get("engine", "bt"))

        allow_full_seams = bool(params.get("allow_full_seams", False))
        forbid_internal_seams = bool(params.get("forbid_internal_seams", True))

        max_vseam_run = params.get("max_vseam_run", None)
        max_vseam_run = None if max_vseam_run in (
            None, "", "null") else int(max_vseam_run)

        max_hseam_run = params.get("max_hseam_run", None)
        max_hseam_run = None if max_hseam_run in (
            None, "", "null") else int(max_hseam_run)

        tiles_x = int(params.get("tiles_x", 4))
        tiles_y = int(params.get("tiles_y", 4))
        svg_scale = int(params.get("svg_scale", 30))
        stone_stroke = int(params.get("stone_stroke", 1))
        outline_stroke = int(params.get("outline_stroke", 6))

        per_lattice_sec = params.get("per_lattice_sec", 2.0)
        per_lattice_sec = None if per_lattice_sec in (
            None, "", "null") else float(per_lattice_sec)

        per_k_sec = params.get("per_k_sec", None)
        per_k_sec = None if per_k_sec in (
            None, "", "null") else float(per_k_sec)

        svg_out = params.get("svg_out", "runs/pattern.svg")

        stone_map = {s.name: s for s in stones}
        for name in ratios.keys():
            if name not in stone_map:
                raise ValueError(
                    f"ratios.json references unknown stone '{name}'")

        variants_by_name = build_variants(stones, allow_rotate=allow_rotate)

        solutions: List[Dict[str, Any]] = []
        lattices_tried = 0
        forbid_full_seams = (not allow_full_seams)

        total_area = 0
        solved = False

        for k in k_values:
            if time.time() > deadline:
                break

            if per_k_sec is not None:
                k_deadline = min(deadline, time.time() +
                                 max(0.001, float(per_k_sec)))
            else:
                k_deadline = deadline
                counts = {name: v * k for name, v in ratios.items()}

            total_area = 0
            for name, cnt in counts.items():
                if cnt > 0:
                    total_area += stone_map[name].area * cnt
            if total_area <= 0:
                continue

            lattices = list(
                enumerate_lattices(
                    total_area,
                    max_w=max_w,
                    max_h=max_h,
                    max_shear=max_shear,
                    min_w=min_w,
                    min_h=min_h,
                    max_aspect=max_aspect,
                    require_shear=require_shear,
                    prefer_compact=prefer_compact,
                )
            )
            lattices.sort(key=lattice_rank)

            for lat in lattices:
                if time.time() > k_deadline:
                    break

                lattices_tried += 1
                placements, by_cell = all_placements_for_lattice(
                    lat, variants_by_name)

                possible = {p.stone for p in placements}
                if any(cnt > 0 and name not in possible for name, cnt in counts.items()):
                    continue

                if engine == "bt":
                    res = solve_first(
                        lat, counts, placements, by_cell,
                        wrap_y_min=max(0, wrap_y_min),
                        wrap_x_min=max(0, wrap_x_min),
                        forbid_full_seams=forbid_full_seams,
                        forbid_internal_seams=forbid_internal_seams,
                        max_vseam_run=max_vseam_run,
                        max_hseam_run=max_hseam_run,
                        deadline=deadline,
                        seed=seed ^ (k * 99991 + lat.W *
                                     1000003 + lat.H * 10007 + lat.S * 97),
                    )
                else:
                    res = solve_cpsat(
                        lat, counts, placements, by_cell,
                        wrap_y_min=max(0, wrap_y_min),
                        wrap_x_min=max(0, wrap_x_min),
                        forbid_full_seams=forbid_full_seams,
                        forbid_internal_seams=forbid_internal_seams,
                        max_vseam_run=max_vseam_run,
                        max_hseam_run=max_hseam_run,
                        time_limit_sec=max(0.001, k_deadline - time.time()),
                        per_lattice_sec=per_lattice_sec,
                        seed=seed ^ (k * 99991 + lat.W *
                                     1000003 + lat.H * 10007 + lat.S * 97),
                    )

                if res is None:
                    continue

                sol, meta = res
                sol_json = {
                    "k": k,
                    "counts": counts,
                    "lattice": lat.to_json(),
                    "placements": [p.to_json() for p in sol],
                    "stats": {
                        "cells": lat.area,
                        "placements": len(sol),
                        "wrap_y_used": meta["wrap_y_used"],
                        "wrap_x_used": meta["wrap_x_used"],
                        "nodes": meta["nodes"],
                        "elapsed_sec": round(time.time() - t0, 6),
                        "lattices_tried": lattices_tried,
                    },
                }
                solutions.append(sol_json)

                write_svg_pattern_outlined(
                    svg_out,
                    lat,
                    sol,
                    tiles_x=tiles_x,
                    tiles_y=tiles_y,
                    scale=svg_scale,
                    stone_stroke=max(0, stone_stroke),
                    outline_stroke=max(0, outline_stroke),
                )
                sol_json["svg_out"] = svg_out

                solved = True
                break  # break lattices loop

            if solved:
                break  # break k loop

        return {
            "ok": True,
            "k_tried": k_values,
            "total_area": total_area,
            "elapsed_sec": round(time.time() - t0, 6),
            "lattices_tried": lattices_tried,
            "solutions": solutions,
            "note": "Tried k in order; SVG outlines the repeating unit (parallelogram spanned by v1 and v2) on every copy.",
        }


if __name__ == "__main__":
    main()
