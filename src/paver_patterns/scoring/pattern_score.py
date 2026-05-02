from __future__ import annotations

import math

from pydantic import BaseModel, Field

from paver_patterns.domain.coursed_analysis import analyze_coursed_product
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.scoring.pallet_alignment import evaluate_pallet_alignment
from paver_patterns.domain.models import ProductSet
from paver_patterns.engines.coursed.solver import CoursedSupertileSolution
from paver_patterns.engines.modular.solver import ModularSolveResult
from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult


class PatternScore(BaseModel):
    kind: str
    composite_score: float
    size_score: float
    diversity_score: float
    seam_score: float
    balance_score: float | None = None
    structure_score: float | None = None
    pallet_score: float | None = None
    metrics: dict[str, int | float] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 3)


def _usage_balance_score(
    usage_counts: dict[str, int],
    total_stone_count: int,
) -> float:
    if total_stone_count <= 1:
        return 100.0

    total_used = sum(max(0, count) for count in usage_counts.values())
    if total_used <= 0:
        return 0.0

    entropy = 0.0
    for count in usage_counts.values():
        if count <= 0:
            continue
        p = count / total_used
        entropy -= p * math.log(p)

    max_entropy = math.log(total_stone_count)
    if max_entropy <= 0:
        return 100.0

    return _clamp_score(100.0 * (entropy / max_entropy))


def _signature_diversity_score(signatures: list[tuple]) -> float:
    if len(signatures) <= 1:
        return 100.0
    return _clamp_score(100.0 * (len(set(signatures)) / len(signatures)))


def _repeat_penalty_ratio(signatures: list[tuple]) -> float:
    if len(signatures) <= 1:
        return 0.0
    return (len(signatures) - len(set(signatures))) / len(signatures)


def _modular_structure_score(
    grid: list[list[int]],
    width: int,
    height: int,
) -> tuple[float, float, float]:
    if width <= 1:
        row_score = 100.0
    else:
        row_signatures = [
            tuple(grid[y][x] != grid[y][x + 1] for x in range(width - 1))
            for y in range(height)
        ]
        row_score = _signature_diversity_score(row_signatures)

    if height <= 1:
        column_score = 100.0
    else:
        column_signatures = [
            tuple(grid[y][x] != grid[y + 1][x] for y in range(height - 1))
            for x in range(width)
        ]
        column_score = _signature_diversity_score(column_signatures)

    structure_score = _clamp_score(0.5 * row_score + 0.5 * column_score)
    return structure_score, row_score, column_score


def _coursed_structure_score(
    solution: CoursedSupertileSolution,
) -> tuple[float, float, float]:
    row_signatures = [
        tuple((placement.stone_key, placement.length_mm)
              for placement in row.row.placements)
        for row in solution.rows
    ]
    joint_signatures = [
        tuple(row.internal_joint_positions_mm)
        for row in solution.rows
    ]

    row_score = _signature_diversity_score(row_signatures)
    joint_score = _signature_diversity_score(joint_signatures)
    structure_score = _clamp_score(0.55 * row_score + 0.45 * joint_score)

    return structure_score, row_score, joint_score


def _modular_composite_score(
    *,
    size_score: float,
    diversity_score: float,
    seam_score: float,
    balance_score: float,
    structure_score: float,
    pallet_score: float | None,
) -> float:
    if pallet_score is None:
        return _clamp_score(
            0.14 * size_score
            + 0.08 * diversity_score
            + 0.32 * seam_score
            + 0.18 * balance_score
            + 0.28 * structure_score
        )

    return _clamp_score(
        0.12 * size_score
        + 0.08 * diversity_score
        + 0.26 * seam_score
        + 0.14 * balance_score
        + 0.20 * structure_score
        + 0.20 * pallet_score
    )


def _coursed_composite_score(
    *,
    size_score: float,
    diversity_score: float,
    seam_score: float,
    balance_score: float,
    structure_score: float,
    pallet_score: float | None,
) -> float:
    if pallet_score is None:
        return _clamp_score(
            0.18 * size_score
            + 0.12 * diversity_score
            + 0.28 * seam_score
            + 0.16 * balance_score
            + 0.26 * structure_score
        )

    return _clamp_score(
        0.14 * size_score
        + 0.10 * diversity_score
        + 0.24 * seam_score
        + 0.14 * balance_score
        + 0.18 * structure_score
        + 0.20 * pallet_score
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


def _wrapped_modular_owner_grid(
    solution: WrappedModularSolveResult,
) -> list[list[int]]:
    grid = [[-1 for _ in range(solution.board_width_u)]
            for _ in range(solution.board_height_u)]

    for pidx, placement in enumerate(solution.placements):
        for dy in range(placement.height_u):
            for dx in range(placement.width_u):
                x = (placement.x_u + dx) % solution.board_width_u
                y = (placement.y_u + dy) % solution.board_height_u
                if grid[y][x] != -1:
                    raise ValueError(
                        "overlapping wrapped modular placement in solution")
                grid[y][x] = pidx

    return grid


def _wrapped_modular_seam_metrics(
    grid: list[list[int]],
    width: int,
    height: int,
) -> tuple[int, int, int, int]:
    vertical_full_cuts = 0
    horizontal_full_cuts = 0
    max_vertical_run = 0
    max_horizontal_run = 0

    for cut in range(width):
        flags = [grid[y][(cut - 1) % width] != grid[y][cut]
                 for y in range(height)]
        if flags and all(flags):
            vertical_full_cuts += 1
        max_vertical_run = max(max_vertical_run, _max_run(flags))

    for cut in range(height):
        flags = [grid[(cut - 1) % height][x] != grid[cut][x]
                 for x in range(width)]
        if flags and all(flags):
            horizontal_full_cuts += 1
        max_horizontal_run = max(max_horizontal_run, _max_run(flags))

    return (
        vertical_full_cuts,
        horizontal_full_cuts,
        max_vertical_run,
        max_horizontal_run,
    )


def _wrapped_modular_structure_score(
    grid: list[list[int]],
    width: int,
    height: int,
) -> tuple[float, float, float, float, float]:
    row_signatures = [
        tuple(grid[y][x] != grid[y][(x + 1) % width] for x in range(width))
        for y in range(height)
    ]
    column_signatures = [
        tuple(grid[y][x] != grid[(y + 1) % height][x] for y in range(height))
        for x in range(width)
    ]

    row_score = _signature_diversity_score(row_signatures)
    column_score = _signature_diversity_score(column_signatures)
    structure_score = _clamp_score(0.5 * row_score + 0.5 * column_score)

    repeated_row_seam_ratio = 0.0
    if row_signatures:
        repeated_row_seam_ratio = round(
            (len(row_signatures) - len(set(row_signatures))) / len(row_signatures),
            6,
        )

    repeated_column_seam_ratio = 0.0
    if column_signatures:
        repeated_column_seam_ratio = round(
            (len(column_signatures) - len(set(column_signatures))) /
            len(column_signatures),
            6,
        )

    return (
        structure_score,
        row_score,
        column_score,
        repeated_row_seam_ratio,
        repeated_column_seam_ratio,
    )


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

    all_usage_counts = {
        stone.key: solution.usage_counts.get(stone.key, 0)
        for stone in analysis.stones
    }
    balance_score = _usage_balance_score(
        usage_counts=all_usage_counts,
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

    row_seam_signatures = [
        tuple(grid[y][x] != grid[y][x + 1] for x in range(width - 1))
        for y in range(height)
    ] if width > 1 else []

    column_seam_signatures = [
        tuple(grid[y][x] != grid[y + 1][x] for y in range(height - 1))
        for x in range(width)
    ] if height > 1 else []

    repeated_row_seam_ratio = _repeat_penalty_ratio(row_seam_signatures)
    repeated_column_seam_ratio = _repeat_penalty_ratio(column_seam_signatures)

    cut_count = max(1, (width - 1) + (height - 1))
    full_cut_ratio = (vertical_full_cuts + horizontal_full_cuts) / cut_count
    vertical_run_ratio = max_vertical_run / max(1, height)
    horizontal_run_ratio = max_horizontal_run / max(1, width)

    seam_score = _clamp_score(
        100.0
        * (
            1.0
            - 0.50 * full_cut_ratio
            - 0.18 * vertical_run_ratio
            - 0.18 * horizontal_run_ratio
            - 0.07 * repeated_row_seam_ratio
            - 0.07 * repeated_column_seam_ratio
        )
    )

    structure_score, row_pattern_score, column_pattern_score = _modular_structure_score(
        grid=grid,
        width=width,
        height=height,
    )

    notes: list[str] = []
    if vertical_full_cuts or horizontal_full_cuts:
        notes.append("contains full internal seam cuts")
    if len(solution.usage_counts) == len(analysis.stones):
        notes.append("uses all available stone types")
    if balance_score >= 85.0:
        notes.append("stone usage is well balanced")
    if structure_score < 60.0:
        notes.append("layout shows repetitive row or column seam structure")
    if repeated_row_seam_ratio >= 0.4:
        notes.append("row seam pattern repeats heavily")
    if repeated_column_seam_ratio >= 0.4:
        notes.append("column seam pattern repeats heavily")

    pallet_score, pallet_metrics, pallet_notes = evaluate_pallet_alignment(
        product,
        solution.usage_counts,
    )
    notes.extend(pallet_notes)

    return PatternScore(
        kind="modular",
        composite_score=_modular_composite_score(
            size_score=size_score,
            diversity_score=diversity_score,
            seam_score=seam_score,
            balance_score=balance_score,
            structure_score=structure_score,
            pallet_score=pallet_score,
        ),
        size_score=size_score,
        diversity_score=diversity_score,
        seam_score=seam_score,
        balance_score=balance_score,
        structure_score=structure_score,
        pallet_score=pallet_score,
        metrics={
            "actual_area_mm2": actual_area_mm2,
            "preferred_area_mm2": preferred_area_mm2,
            "vertical_full_cuts": vertical_full_cuts,
            "horizontal_full_cuts": horizontal_full_cuts,
            "max_vertical_run": max_vertical_run,
            "max_horizontal_run": max_horizontal_run,
            "row_pattern_score": row_pattern_score,
            "column_pattern_score": column_pattern_score,
            "repeated_row_seam_ratio": round(repeated_row_seam_ratio, 6),
            "repeated_column_seam_ratio": round(repeated_column_seam_ratio, 6),
            **pallet_metrics,
        },
        notes=notes,
    )


def score_wrapped_modular_solution(
    product: ProductSet,
    solution: WrappedModularSolveResult,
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

    all_usage_counts = {
        stone.key: solution.usage_counts.get(stone.key, 0)
        for stone in analysis.stones
    }
    balance_score = _usage_balance_score(
        usage_counts=all_usage_counts,
        total_stone_count=len(analysis.stones),
    )

    wrapped_placements_count = sum(
        1
        for placement in solution.placements
        if placement.wraps_x or placement.wraps_y
    )
    wrapped_placement_ratio = (
        wrapped_placements_count / len(solution.placements)
        if solution.placements
        else 0.0
    )

    grid = _wrapped_modular_owner_grid(solution)
    width = solution.board_width_u
    height = solution.board_height_u

    (
        vertical_full_cuts,
        horizontal_full_cuts,
        max_vertical_run,
        max_horizontal_run,
    ) = _wrapped_modular_seam_metrics(
        grid=grid,
        width=width,
        height=height,
    )

    cut_count = max(1, width + height)
    full_cut_ratio = (vertical_full_cuts + horizontal_full_cuts) / cut_count
    vertical_run_ratio = max_vertical_run / max(1, height)
    horizontal_run_ratio = max_horizontal_run / max(1, width)

    (
        structure_score,
        row_pattern_score,
        column_pattern_score,
        repeated_row_seam_ratio,
        repeated_column_seam_ratio,
    ) = _wrapped_modular_structure_score(
        grid=grid,
        width=width,
        height=height,
    )

    seam_score = _clamp_score(
        100.0
        * (
            1.0
            - 0.52 * full_cut_ratio
            - 0.16 * vertical_run_ratio
            - 0.16 * horizontal_run_ratio
            - 0.08 * repeated_row_seam_ratio
            - 0.08 * repeated_column_seam_ratio
        )
    )

    wrapped_behavior_score = _clamp_score(100.0 * wrapped_placement_ratio)
    effective_structure_score = _clamp_score(
        0.80 * structure_score + 0.20 * wrapped_behavior_score
    )

    notes: list[str] = []
    if vertical_full_cuts or horizontal_full_cuts:
        notes.append("contains full cyclic seam cuts")
    if len(solution.usage_counts) == len(analysis.stones):
        notes.append("uses all available stone types")
    if balance_score >= 85.0:
        notes.append("stone usage is well balanced")
    if effective_structure_score < 60.0:
        notes.append("layout shows repetitive cyclic seam structure")
    if repeated_row_seam_ratio >= 0.5:
        notes.append("row seam pattern repeats heavily")
    if repeated_column_seam_ratio >= 0.5:
        notes.append("column seam pattern repeats heavily")
    if wrapped_placement_ratio >= 0.4:
        notes.append("uses wrap crossings meaningfully")
    elif wrapped_placements_count == 0:
        notes.append("solution does not actually cross the torus boundary")

    pallet_score, pallet_metrics, pallet_notes = evaluate_pallet_alignment(
        product,
        solution.usage_counts,
    )
    notes.extend(pallet_notes)

    return PatternScore(
        kind="modular_wrapped",
        composite_score=_modular_composite_score(
            size_score=size_score,
            diversity_score=diversity_score,
            seam_score=seam_score,
            balance_score=balance_score,
            structure_score=effective_structure_score,
            pallet_score=pallet_score,
        ),
        size_score=size_score,
        diversity_score=diversity_score,
        seam_score=seam_score,
        balance_score=balance_score,
        structure_score=effective_structure_score,
        pallet_score=pallet_score,
        metrics={
            "actual_area_mm2": actual_area_mm2,
            "preferred_area_mm2": preferred_area_mm2,
            "vertical_full_cuts": vertical_full_cuts,
            "horizontal_full_cuts": horizontal_full_cuts,
            "max_vertical_run": max_vertical_run,
            "max_horizontal_run": max_horizontal_run,
            "row_pattern_score": row_pattern_score,
            "column_pattern_score": column_pattern_score,
            "repeated_row_seam_ratio": round(repeated_row_seam_ratio, 6),
            "repeated_column_seam_ratio": round(repeated_column_seam_ratio, 6),
            "wrapped_placements_count": wrapped_placements_count,
            "wrapped_placement_ratio": round(wrapped_placement_ratio, 6),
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

    all_usage_counts = {
        stone.key: solution.usage_counts.get(stone.key, 0)
        for stone in analysis.stones
    }
    balance_score = _usage_balance_score(
        usage_counts=all_usage_counts,
        total_stone_count=len(analysis.stones),
    )

    # Adjacent joint slots (rows 1..N-1) plus cross-tile boundary (row N-1 ↔ row 0)
    internal_possible = sum(
        len(row.internal_joint_positions_mm)
        for row in solution.rows[1:]
    )
    cross_tile_possible = (
        len(solution.rows[0].internal_joint_positions_mm)
        if solution.row_count > 1
        else 0
    )
    total_possible_shared = internal_possible + cross_tile_possible
    total_actual_shared = solution.total_shared_adjacent_joints + solution.cross_tile_shared_joints
    if total_possible_shared <= 0:
        seam_score = 100.0
        shared_ratio = 0.0
    else:
        shared_ratio = total_actual_shared / total_possible_shared
        seam_score = _clamp_score(100.0 * (1.0 - shared_ratio))

    structure_score, row_signature_score, joint_signature_score = _coursed_structure_score(
        solution
    )

    row_signatures = [
        tuple((placement.stone_key, placement.length_mm)
              for placement in row.row.placements)
        for row in solution.rows
    ]
    joint_signatures = [
        tuple(row.internal_joint_positions_mm)
        for row in solution.rows
    ]
    repeated_row_signature_count = len(
        row_signatures) - len(set(row_signatures))
    repeated_joint_signature_count = len(
        joint_signatures) - len(set(joint_signatures))

    notes: list[str] = []
    if total_actual_shared == 0:
        notes.append("no shared joints across any row boundary including tile repeat")
    elif solution.total_shared_adjacent_joints == 0:
        notes.append("no shared adjacent row joints within tile")
    if solution.cross_tile_shared_joints > 0:
        notes.append(f"{solution.cross_tile_shared_joints} joint(s) align at tile repeat boundary")
    if len(solution.usage_counts) == len(analysis.stones):
        notes.append("uses all available stone types")
    if balance_score >= 85.0:
        notes.append("stone usage is well balanced")
    if repeated_row_signature_count > 0:
        notes.append("some row compositions repeat")
    if repeated_joint_signature_count > 0:
        notes.append("some joint patterns repeat across rows")

    pallet_score, pallet_metrics, pallet_notes = evaluate_pallet_alignment(
        product,
        solution.usage_counts,
    )
    notes.extend(pallet_notes)

    return PatternScore(
        kind="coursed",
        composite_score=_coursed_composite_score(
            size_score=size_score,
            diversity_score=diversity_score,
            seam_score=seam_score,
            balance_score=balance_score,
            structure_score=structure_score,
            pallet_score=pallet_score,
        ),
        size_score=size_score,
        diversity_score=diversity_score,
        seam_score=seam_score,
        balance_score=balance_score,
        structure_score=structure_score,
        pallet_score=pallet_score,
        metrics={
            "actual_area_mm2": actual_area_mm2,
            "preferred_area_mm2": preferred_area_mm2,
            "total_shared_adjacent_joints": solution.total_shared_adjacent_joints,
            "cross_tile_shared_joints": solution.cross_tile_shared_joints,
            "total_possible_shared_joints": total_possible_shared,
            "shared_joint_ratio": round(shared_ratio, 6),
            "row_signature_score": row_signature_score,
            "joint_signature_score": joint_signature_score,
            "repeated_row_signature_count": repeated_row_signature_count,
            "repeated_joint_signature_count": repeated_joint_signature_count,
            **pallet_metrics,
        },
        notes=notes,
    )
