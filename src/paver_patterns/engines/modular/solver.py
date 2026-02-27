from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from pydantic import BaseModel, Field

from paver_patterns.domain.modular_analysis import (
    ModularProductAnalysis,
    ModularVariant,
    analyze_modular_product,
)
from paver_patterns.domain.models import ProductSet


@dataclass(frozen=True)
class _PlacementCandidate:
    stone_key: str
    x_u: int
    y_u: int
    width_u: int
    height_u: int
    rotated: bool
    cells: tuple[int, ...]

    @property
    def area(self) -> int:
        return self.width_u * self.height_u


class ModularPlacement(BaseModel):
    stone_key: str
    x_u: int
    y_u: int
    width_u: int
    height_u: int
    rotated: bool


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


def _cell_index(x_u: int, y_u: int, width_u: int) -> int:
    return y_u * width_u + x_u


def _rect_cells(
    x_u: int,
    y_u: int,
    width_u: int,
    height_u: int,
    board_width_u: int,
) -> tuple[int, ...]:
    cells: list[int] = []
    for dy in range(height_u):
        for dx in range(width_u):
            cells.append(_cell_index(x_u + dx, y_u + dy, board_width_u))
    return tuple(cells)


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
            max_x = board_width_u - variant.width_u
            max_y = board_height_u - variant.height_u
            if max_x < 0 or max_y < 0:
                continue

            for y_u in range(max_y + 1):
                for x_u in range(max_x + 1):
                    cells = _rect_cells(
                        x_u=x_u,
                        y_u=y_u,
                        width_u=variant.width_u,
                        height_u=variant.height_u,
                        board_width_u=board_width_u,
                    )
                    candidate = _PlacementCandidate(
                        stone_key=stone.key,
                        x_u=x_u,
                        y_u=y_u,
                        width_u=variant.width_u,
                        height_u=variant.height_u,
                        rotated=variant.rotated,
                        cells=cells,
                    )
                    idx = len(placements)
                    placements.append(candidate)
                    for cell in cells:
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
) -> ModularSolveResult:
    result_placements = [
        ModularPlacement(
            stone_key=placements[idx].stone_key,
            x_u=placements[idx].x_u,
            y_u=placements[idx].y_u,
            width_u=placements[idx].width_u,
            height_u=placements[idx].height_u,
            rotated=placements[idx].rotated,
        )
        for idx in chosen
    ]

    notes = list(analysis.notes)
    if require_all_stones:
        notes.append("all stones were required at least once")

    return ModularSolveResult(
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


def _solution_signature(solution: ModularSolveResult) -> tuple:
    return tuple(
        sorted(
            (
                placement.stone_key,
                placement.x_u,
                placement.y_u,
                placement.width_u,
                placement.height_u,
                placement.rotated,
            )
            for placement in solution.placements
        )
    )


def solve_modular_rectangles(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
    max_solutions: int = 8,
) -> ModularSolveBatch:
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

    solutions: list[ModularSolveResult] = []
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
            f"no modular solution found for {analysis.slug} on {width_u}x{height_u} units"
        )

    return ModularSolveBatch(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        board_width_u=width_u,
        board_height_u=height_u,
        board_width_mm=width_u * analysis.module_mm,
        board_height_mm=height_u * analysis.module_mm,
        solution_count=len(solutions),
        solutions=solutions,
        notes=list(analysis.notes),
    )


def solve_modular_rectangle(
    product: ProductSet,
    width_u: int,
    height_u: int,
    require_all_stones: bool = True,
) -> ModularSolveResult:
    batch = solve_modular_rectangles(
        product=product,
        width_u=width_u,
        height_u=height_u,
        require_all_stones=require_all_stones,
        max_solutions=1,
    )
    return batch.solutions[0]
