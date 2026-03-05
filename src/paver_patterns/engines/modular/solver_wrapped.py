from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from pydantic import BaseModel, Field

from paver_patterns.domain.modular_analysis import (
    ModularProductAnalysis,
    analyze_modular_product,
)
from paver_patterns.domain.models import ProductSet


@dataclass(frozen=True)
class _WrappedCells:
    cells: tuple[int, ...]
    wraps_x: bool
    wraps_y: bool


@dataclass(frozen=True)
class _PlacementCandidate:
    stone_key: str
    x_u: int
    y_u: int
    width_u: int
    height_u: int
    rotated: bool
    wraps_x: bool
    wraps_y: bool
    cells: tuple[int, ...]

    @property
    def area(self) -> int:
        return self.width_u * self.height_u


class WrappedModularPlacement(BaseModel):
    stone_key: str
    x_u: int
    y_u: int
    width_u: int
    height_u: int
    rotated: bool
    wraps_x: bool
    wraps_y: bool


class WrappedModularSolveResult(BaseModel):
    slug: str
    name: str
    module_mm: int
    board_width_u: int
    board_height_u: int
    board_width_mm: int
    board_height_mm: int
    placements: list[WrappedModularPlacement]
    usage_counts: dict[str, int]
    notes: list[str] = Field(default_factory=list)


class WrappedModularSolveBatch(BaseModel):
    slug: str
    name: str
    module_mm: int
    board_width_u: int
    board_height_u: int
    board_width_mm: int
    board_height_mm: int
    solution_count: int
    solutions: list[WrappedModularSolveResult]
    notes: list[str] = Field(default_factory=list)


def _cell_index(x_u: int, y_u: int, width_u: int) -> int:
    return y_u * width_u + x_u


def _canonical_xy(
    x_u: int,
    y_u: int,
    board_width_u: int,
    board_height_u: int,
) -> tuple[int, int]:
    return (x_u % board_width_u, y_u % board_height_u)


def _wrapped_rect_cells(
    x_u: int,
    y_u: int,
    width_u: int,
    height_u: int,
    board_width_u: int,
    board_height_u: int,
) -> Optional[_WrappedCells]:
    seen: set[int] = set()
    cells: list[int] = []

    wraps_x = x_u + width_u > board_width_u
    wraps_y = y_u + height_u > board_height_u

    for dy in range(height_u):
        for dx in range(width_u):
            cx, cy = _canonical_xy(
                x_u + dx,
                y_u + dy,
                board_width_u,
                board_height_u,
            )
            cell = _cell_index(cx, cy, board_width_u)
            if cell in seen:
                return None
            seen.add(cell)
            cells.append(cell)

    return _WrappedCells(
        cells=tuple(sorted(cells)),
        wraps_x=wraps_x,
        wraps_y=wraps_y,
    )


def _enumerate_candidates(
    analysis: ModularProductAnalysis,
    board_width_u: int,
    board_height_u: int,
) -> tuple[list[_PlacementCandidate], dict[int, list[int]]]:
    placements: list[_PlacementCandidate] = []
    by_cell: dict[int, list[int]] = {
        i: [] for i in range(board_width_u * board_height_u)
    }

    for stone in analysis.stones:
        for variant in stone.variants:
            for y_u in range(board_height_u):
                for x_u in range(board_width_u):
                    wrapped = _wrapped_rect_cells(
                        x_u=x_u,
                        y_u=y_u,
                        width_u=variant.width_u,
                        height_u=variant.height_u,
                        board_width_u=board_width_u,
                        board_height_u=board_height_u,
                    )
                    if wrapped is None:
                        continue

                    candidate = _PlacementCandidate(
                        stone_key=stone.key,
                        x_u=x_u,
                        y_u=y_u,
                        width_u=variant.width_u,
                        height_u=variant.height_u,
                        rotated=variant.rotated,
                        wraps_x=wrapped.wraps_x,
                        wraps_y=wrapped.wraps_y,
                        cells=wrapped.cells,
                    )
                    idx = len(placements)
                    placements.append(candidate)
                    for cell in wrapped.cells:
                        by_cell[cell].append(idx)

    return placements, by_cell


def _min_area_by_stone(analysis: ModularProductAnalysis) -> dict[str, int]:
    out: dict[str, int] = {}
    for stone in analysis.stones:
        out[stone.key] = min(v.width_u * v.height_u for v in stone.variants)
    return out


def _build_result(
    analysis: ModularProductAnalysis,
    width_u: int,
    height_u: int,
    chosen: list[int],
    placements: list[_PlacementCandidate],
    usage_counts: dict[str, int],
    require_all_stones: bool,
) -> WrappedModularSolveResult:
    result_placements = [
        WrappedModularPlacement(
            stone_key=placements[idx].stone_key,
            x_u=placements[idx].x_u,
            y_u=placements[idx].y_u,
            width_u=placements[idx].width_u,
            height_u=placements[idx].height_u,
            rotated=placements[idx].rotated,
            wraps_x=placements[idx].wraps_x,
            wraps_y=placements[idx].wraps_y,
        )
        for idx in chosen
    ]

    notes = list(analysis.notes)
    notes.append(
        "periodic torus solve: placements may wrap across board edges")
    if require_all_stones:
        notes.append("all stones were required at least once")

    return WrappedModularSolveResult(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        placements=result_placements,
        usage_counts={k: v for k, v in usage_counts.items() if v > 0},
        notes=notes,
    )


def _solution_signature(solution: WrappedModularSolveResult) -> tuple:
    return tuple(
        sorted(
            (
                placement.stone_key,
                placement.x_u,
                placement.y_u,
                placement.width_u,
                placement.height_u,
                placement.rotated,
                placement.wraps_x,
                placement.wraps_y,
            )
            for placement in solution.placements
        )
    )


def solve_modular_tori(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
    max_solutions: int = 8,
) -> WrappedModularSolveBatch:
    if max_solutions < 1:
        raise ValueError("max_solutions must be >= 1")

    analysis = analyze_modular_product(product)

    if width_u > analysis.preferred_repeat_max_width_u:
        raise ValueError(
            f"width_u={width_u} exceeds preferred max {analysis.preferred_repeat_max_width_u}"
        )
    if height_u > analysis.preferred_repeat_max_height_u:
        raise ValueError(
            f"height_u={height_u} exceeds preferred max {analysis.preferred_repeat_max_height_u}"
        )

    placements, by_cell = _enumerate_candidates(
        analysis=analysis,
        board_width_u=width_u,
        board_height_u=height_u,
    )

    total_cells = width_u * height_u
    owner: list[Optional[int]] = [None] * total_cells
    chosen: list[int] = []
    usage_counts: dict[str, int] = {stone.key: 0 for stone in analysis.stones}
    min_area_by_stone = _min_area_by_stone(analysis)

    solutions: list[WrappedModularSolveResult] = []
    seen_signatures: set[tuple] = set()

    def next_unfilled() -> Optional[int]:
        for i, value in enumerate(owner):
            if value is None:
                return i
        return None

    def can_place(pidx: int) -> bool:
        for cell in placements[pidx].cells:
            if owner[cell] is not None:
                return False
        return True

    def place(pidx: int) -> None:
        candidate = placements[pidx]
        for cell in candidate.cells:
            owner[cell] = pidx
        usage_counts[candidate.stone_key] += 1
        chosen.append(pidx)

    def unplace(pidx: int) -> None:
        candidate = placements[pidx]
        for cell in candidate.cells:
            owner[cell] = None
        usage_counts[candidate.stone_key] -= 1
        chosen.pop()

    def remaining_empty_cells() -> int:
        return sum(1 for cell in owner if cell is None)

    def missing_required_area() -> int:
        if not require_all_stones:
            return 0
        total = 0
        for stone_key, count in usage_counts.items():
            if count == 0:
                total += min_area_by_stone[stone_key]
        return total

    def rec() -> bool:
        if remaining_empty_cells() < missing_required_area():
            return False

        cell = next_unfilled()
        if cell is None:
            if require_all_stones and any(count == 0 for count in usage_counts.values()):
                return False

            solution = _build_result(
                analysis=analysis,
                width_u=width_u,
                height_u=height_u,
                chosen=chosen,
                placements=placements,
                usage_counts=usage_counts,
                require_all_stones=require_all_stones,
            )
            signature = _solution_signature(solution)
            if signature not in seen_signatures:
                seen_signatures.add(signature)
                solutions.append(solution)

            return len(solutions) >= max_solutions

        candidates = [idx for idx in by_cell[cell] if can_place(idx)]
        candidates.sort(
            key=lambda idx: (
                -(placements[idx].area),
                not placements[idx].wraps_x,
                not placements[idx].wraps_y,
                placements[idx].y_u,
                placements[idx].x_u,
                placements[idx].stone_key,
                placements[idx].rotated,
            )
        )

        for pidx in candidates:
            place(pidx)
            should_stop = rec()
            unplace(pidx)

            if should_stop:
                return True

        return False

    rec()

    if not solutions:
        raise ValueError(
            f"no wrapped modular solution found for {analysis.slug} on {width_u}x{height_u} units"
        )

    notes = list(analysis.notes)
    notes.append(
        "periodic torus solve: placements may wrap across board edges")

    return WrappedModularSolveBatch(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        solution_count=len(solutions),
        solutions=solutions,
        notes=notes,
    )


def solve_modular_torus(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
) -> WrappedModularSolveResult:
    batch = solve_modular_tori(
        product=product,
        width_u=width_u,
        height_u=height_u,
        require_all_stones=require_all_stones,
        max_solutions=1,
    )
    return batch.solutions[0]
