from __future__ import annotations

from pydantic import BaseModel, Field

from paver_patterns.domain.coursed_analysis import analyze_coursed_product
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.scoring.pallet_alignment import evaluate_pallet_alignment
from paver_patterns.domain.models import ProductSet
from paver_patterns.engines.coursed.solver import CoursedSupertileSolution
from paver_patterns.engines.modular.solver import ModularSolveResult


class PatternScore(BaseModel):
    kind: str
    composite_score: float
    size_score: float
    diversity_score: float
    seam_score: float
    pallet_score: float | None = None
    metrics: dict[str, int | float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 3)


def _weighted_composite(
    *,
    size_score: float,
    diversity_score: float,
    seam_score: float,
    pallet_score: float | None = None,
) -> float:
    if pallet_score is None:
        return _clamp_score(
            0.35 * size_score
            + 0.25 * diversity_score
            + 0.40 * seam_score
        )

    return _clamp_score(
        0.25 * size_score
        + 0.20 * diversity_score
        + 0.30 * seam_score
        + 0.25 * pallet_score
    )


def _size_score(actual_area_mm2: int, preferred_area_mm2: int) -> float:
    if preferred_area_mm2 <= 0:
        return 0.0
    ratio = actual_area_mm2 / preferred_area_mm2
    return _clamp_score(100.0 * max(0.0, 1.0 - ratio))


def _diversity_score(used_stone_count: int, total_stone_count: int) -> float:
    if total_stone_count <= 0:
        return 0.0
    return _clamp_score(100.0 * (used_stone_count / total_stone_count))


def _modular_owner_grid(solution: ModularSolveResult) -> list[list[int]]:
    grid = [[-1 for _ in range(solution.board_width_u)]
            for _ in range(solution.board_height_u)]

    for pidx, placement in enumerate(solution.placements):
        for y in range(placement.y_u, placement.y_u + placement.height_u):
            for x in range(placement.x_u, placement.x_u + placement.width_u):
                if grid[y][x] != -1:
                    raise ValueError(
                        "overlapping modular placement in solution")
                grid[y][x] = pidx

    return grid


def _max_run(flags: list[bool]) -> int:
    best = 0
    current = 0
    for flag in flags:
        if flag:
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best


def score_modular_solution(
    product: ProductSet,
    solution: ModularSolveResult,
) -> PatternScore:
    analysis = analyze_modular_product(product)
    preferred_area_mm2 = (
        analysis.preferred_repeat_max_width_u
        * analysis.preferred_repeat_max_height_u
        * (analysis.module_mm ** 2)
    )
    actual_area_mm2 = solution.board_width_mm * solution.board_height_mm

    size_score = _size_score(actual_area_mm2, preferred_area_mm2)
    diversity_score = _diversity_score(
        used_stone_count=len(solution.usage_counts),
        total_stone_count=len(analysis.stones),
    )

    grid = _modular_owner_grid(solution)
    width = solution.board_width_u
    height = solution.board_height_u

    vertical_full_cuts = 0
    horizontal_full_cuts = 0
    max_vertical_run = 0
    max_horizontal_run = 0

    for cut in range(1, width):
        flags = [grid[y][cut - 1] != grid[y][cut] for y in range(height)]
        if flags and all(flags):
            vertical_full_cuts += 1
        max_vertical_run = max(max_vertical_run, _max_run(flags))

    for cut in range(1, height):
        flags = [grid[cut - 1][x] != grid[cut][x] for x in range(width)]
        if flags and all(flags):
            horizontal_full_cuts += 1
        max_horizontal_run = max(max_horizontal_run, _max_run(flags))

    cut_count = max(1, (width - 1) + (height - 1))
    full_cut_ratio = (vertical_full_cuts + horizontal_full_cuts) / cut_count
    vertical_run_ratio = max_vertical_run / max(1, height)
    horizontal_run_ratio = max_horizontal_run / max(1, width)

    seam_score = _clamp_score(
        100.0
        * (
            1.0
            - 0.60 * full_cut_ratio
            - 0.20 * vertical_run_ratio
            - 0.20 * horizontal_run_ratio
        )
    )

    notes: list[str] = []
    if vertical_full_cuts or horizontal_full_cuts:
        notes.append("contains full internal seam cuts")
    if len(solution.usage_counts) == len(analysis.stones):
        notes.append("uses all available stone types")

    pallet_score, pallet_metrics, pallet_notes = evaluate_pallet_alignment(
        product,
        solution.usage_counts,
    )
    notes.extend(pallet_notes)

    return PatternScore(
        kind="modular",
        composite_score=_weighted_composite(
            size_score=size_score,
            diversity_score=diversity_score,
            seam_score=seam_score,
            pallet_score=pallet_score,
        ),
        size_score=size_score,
        diversity_score=diversity_score,
        seam_score=seam_score,
        pallet_score=pallet_score,
        metrics={
            "actual_area_mm2": actual_area_mm2,
            "preferred_area_mm2": preferred_area_mm2,
            "vertical_full_cuts": vertical_full_cuts,
            "horizontal_full_cuts": horizontal_full_cuts,
            "max_vertical_run": max_vertical_run,
            "max_horizontal_run": max_horizontal_run,
            **pallet_metrics,
        },
        notes=notes,
    )


def score_coursed_supertile(
    product: ProductSet,
    solution: CoursedSupertileSolution,
) -> PatternScore:
    analysis = analyze_coursed_product(product)

    preferred_area_mm2 = (
        analysis.preferred_repeat_max_width_mm
        * analysis.preferred_repeat_max_rows
        * analysis.course_height_mm
    )
    actual_area_mm2 = solution.row_length_mm * solution.total_height_mm

    size_score = _size_score(actual_area_mm2, preferred_area_mm2)
    diversity_score = _diversity_score(
        used_stone_count=len(solution.usage_counts),
        total_stone_count=len(analysis.stones),
    )

    total_possible_shared = sum(
        len(row.internal_joint_positions_mm)
        for row in solution.rows[1:]
    )
    if total_possible_shared <= 0:
        seam_score = 100.0
        shared_ratio = 0.0
    else:
        shared_ratio = solution.total_shared_adjacent_joints / total_possible_shared
        seam_score = _clamp_score(100.0 * (1.0 - shared_ratio))

    notes: list[str] = []
    if solution.total_shared_adjacent_joints == 0:
        notes.append("no shared adjacent row joints")
    if len(solution.usage_counts) == len(analysis.stones):
        notes.append("uses all available stone types")

    pallet_score, pallet_metrics, pallet_notes = evaluate_pallet_alignment(
        product,
        solution.usage_counts,
    )
    notes.extend(pallet_notes)

    return PatternScore(
        kind="coursed",
        composite_score=_weighted_composite(
            size_score=size_score,
            diversity_score=diversity_score,
            seam_score=seam_score,
            pallet_score=pallet_score,
        ),
        size_score=size_score,
        diversity_score=diversity_score,
        seam_score=seam_score,
        pallet_score=pallet_score,
        metrics={
            "actual_area_mm2": actual_area_mm2,
            "preferred_area_mm2": preferred_area_mm2,
            "total_shared_adjacent_joints": solution.total_shared_adjacent_joints,
            "total_possible_shared_joints": total_possible_shared,
            "shared_joint_ratio": round(shared_ratio, 6),
            **pallet_metrics,
        },
        notes=notes,
    )
