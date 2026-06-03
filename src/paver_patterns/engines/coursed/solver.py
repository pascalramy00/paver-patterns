from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from paver_patterns.domain.coursed_analysis import (
    CoursedProductAnalysis,
    analyze_coursed_product,
)
from paver_patterns.domain.models import ProductSet


@dataclass(frozen=True)
class _RowCandidate:
    stone_key: str
    length_mm: int


class CoursedRowPlacement(BaseModel):
    stone_key: str
    x_mm: int
    length_mm: int
    course_height_mm: int


class CoursedRowSolution(BaseModel):
    slug: str
    name: str
    row_length_mm: int
    course_height_mm: int
    placements: list[CoursedRowPlacement]
    usage_counts: dict[str, int]
    notes: list[str] = Field(default_factory=list)


class CoursedRowSolveBatch(BaseModel):
    slug: str
    name: str
    row_length_mm: int
    course_height_mm: int
    solution_count: int
    solutions: list[CoursedRowSolution]
    notes: list[str] = Field(default_factory=list)


class CoursedSupertileRow(BaseModel):
    row_index: int
    y_mm: int
    row: CoursedRowSolution
    internal_joint_positions_mm: list[int]
    shared_joints_with_previous: list[int] = Field(default_factory=list)
    x_offset_mm: int = 0  # cyclic shift applied when rendering (wrapping stone at x=0)


class CoursedSupertileSolution(BaseModel):
    slug: str
    name: str
    row_length_mm: int
    course_height_mm: int
    row_count: int
    total_height_mm: int
    rows: list[CoursedSupertileRow]
    usage_counts: dict[str, int]
    total_shared_adjacent_joints: int
    cross_tile_shared_joints: int = 0
    shift_mm: int = 0  # horizontal offset per vertical tile repeat (running bond)
    notes: list[str] = Field(default_factory=list)


def _build_row_result(
    analysis: CoursedProductAnalysis,
    row_length_mm: int,
    chosen: list[_RowCandidate],
    require_all_stones: bool,
) -> CoursedRowSolution:
    placements: list[CoursedRowPlacement] = []
    usage_counts: dict[str, int] = {stone.key: 0 for stone in analysis.stones}

    x_mm = 0
    for candidate in chosen:
        placements.append(
            CoursedRowPlacement(
                stone_key=candidate.stone_key,
                x_mm=x_mm,
                length_mm=candidate.length_mm,
                course_height_mm=analysis.course_height_mm,
            )
        )
        usage_counts[candidate.stone_key] += 1
        x_mm += candidate.length_mm

    notes = list(analysis.notes)
    if require_all_stones:
        notes.append("all stones were required at least once")

    return CoursedRowSolution(
        slug=analysis.slug,
        name=analysis.name,
        row_length_mm=row_length_mm,
        course_height_mm=analysis.course_height_mm,
        placements=placements,
        usage_counts={k: v for k, v in usage_counts.items() if v > 0},
        notes=notes,
    )


def _row_signature(solution: CoursedRowSolution) -> tuple:
    return tuple(
        (placement.stone_key, placement.length_mm)
        for placement in solution.placements
    )


def _joint_signature(row: CoursedRowSolution) -> tuple[int, ...]:
    return tuple(_internal_joint_positions(row))


def _first_internal_joint(row: CoursedRowSolution) -> int | None:
    joints = _internal_joint_positions(row)
    return joints[0] if joints else None


def _total_shared_joints_with_selected(
    row: CoursedRowSolution,
    selected: list[CoursedRowSolution],
) -> int:
    return sum(len(_shared_joints(prev, row)) for prev in selected)


def _identical_joint_set_count(
    row: CoursedRowSolution,
    selected: list[CoursedRowSolution],
) -> int:
    sig = _joint_signature(row)
    return sum(1 for prev in selected if _joint_signature(prev) == sig)


def _candidate_orders(candidates: list[_RowCandidate]) -> list[list[_RowCandidate]]:
    orders: list[list[_RowCandidate]] = []
    seen: set[tuple[str, ...]] = set()

    def add(order: list[_RowCandidate]) -> None:
        sig = tuple(candidate.stone_key for candidate in order)
        if sig not in seen:
            seen.add(sig)
            orders.append(order)

    by_length_desc = sorted(
        candidates,
        key=lambda candidate: (-candidate.length_mm, candidate.stone_key),
    )
    add(by_length_desc)
    add(list(reversed(by_length_desc)))

    for first_key in sorted({candidate.stone_key for candidate in candidates}):
        prioritized = sorted(
            candidates,
            key=lambda candidate: (
                candidate.stone_key != first_key,
                -candidate.length_mm,
                candidate.stone_key,
            ),
        )
        add(prioritized)

    return orders




def _internal_joint_positions(row: CoursedRowSolution) -> list[int]:
    joints: list[int] = []
    for placement in row.placements[:-1]:
        joints.append(placement.x_mm + placement.length_mm)
    return joints


def _shared_joints(a: CoursedRowSolution, b: CoursedRowSolution) -> list[int]:
    aj = set(_internal_joint_positions(a))
    bj = set(_internal_joint_positions(b))
    return sorted(aj & bj)


def solve_coursed_rows(
    product: ProductSet,
    row_length_mm: int,
    require_all_stones: bool = True,
    max_solutions: int = 8,
) -> CoursedRowSolveBatch:
    if max_solutions < 1:
        raise ValueError("max_solutions must be >= 1")

    analysis = analyze_coursed_product(product)

    if row_length_mm > analysis.preferred_repeat_max_width_mm:
        raise ValueError(
            f"row_length_mm={row_length_mm} exceeds preferred max {analysis.preferred_repeat_max_width_mm}"
        )

    candidates = [
        _RowCandidate(stone_key=stone.key, length_mm=stone.length_mm)
        for stone in analysis.stones
    ]
    min_length_by_stone = {
        stone.key: stone.length_mm for stone in analysis.stones}

    chosen: list[_RowCandidate] = []
    used_counts: dict[str, int] = {stone.key: 0 for stone in analysis.stones}
    solutions: list[CoursedRowSolution] = []
    seen_signatures: set[tuple] = set()

    def current_length() -> int:
        return sum(candidate.length_mm for candidate in chosen)

    def missing_required_length() -> int:
        if not require_all_stones:
            return 0
        total = 0
        for stone_key, count in used_counts.items():
            if count == 0:
                total += min_length_by_stone[stone_key]
        return total

    orders = _candidate_orders(candidates)
    remaining_budget = max_solutions

    for idx, ordered_candidates in enumerate(orders):
        if remaining_budget <= 0:
            break

        orders_left = len(orders) - idx
        order_limit = max(1, remaining_budget // orders_left)
        solutions_before = len(solutions)

        def rec_for_order() -> bool:
            used = current_length()
            remaining = row_length_mm - used

            if remaining < 0:
                return False

            if remaining < missing_required_length():
                return False

            if used == row_length_mm:
                if require_all_stones and any(count == 0 for count in used_counts.values()):
                    return False

                solution = _build_row_result(
                    analysis=analysis,
                    row_length_mm=row_length_mm,
                    chosen=chosen,
                    require_all_stones=require_all_stones,
                )
                signature = _row_signature(solution)
                if signature not in seen_signatures:
                    seen_signatures.add(signature)
                    solutions.append(solution)

                return (
                    (len(solutions) - solutions_before) >= order_limit
                    or len(solutions) >= max_solutions
                )

            for candidate in ordered_candidates:
                if candidate.length_mm > remaining:
                    continue

                chosen.append(candidate)
                used_counts[candidate.stone_key] += 1

                should_stop = rec_for_order()

                used_counts[candidate.stone_key] -= 1
                chosen.pop()

                if should_stop:
                    return True

            return False

        rec_for_order()
        remaining_budget = max_solutions - len(solutions)

    if not solutions:
        raise ValueError(
            f"no coursed row solution found for {analysis.slug} at row length {row_length_mm} mm"
        )

    return CoursedRowSolveBatch(
        slug=analysis.slug,
        name=analysis.name,
        row_length_mm=row_length_mm,
        course_height_mm=analysis.course_height_mm,
        solution_count=len(solutions),
        solutions=solutions,
        notes=list(analysis.notes),
    )


def solve_coursed_row(
    product: ProductSet,
    row_length_mm: int,
    require_all_stones: bool = True,
) -> CoursedRowSolution:
    batch = solve_coursed_rows(
        product=product,
        row_length_mm=row_length_mm,
        require_all_stones=require_all_stones,
        max_solutions=1,
    )
    return batch.solutions[0]


def solve_coursed_supertile(
    product: ProductSet,
    row_length_mm: int,
    row_count: int,
    require_all_stones: bool = True,
    max_row_solutions: int = 24,
) -> CoursedSupertileSolution:
    if row_count < 1:
        raise ValueError("row_count must be >= 1")

    analysis = analyze_coursed_product(product)
    if row_count > analysis.preferred_repeat_max_rows:
        raise ValueError(
            f"row_count={row_count} exceeds preferred max {analysis.preferred_repeat_max_rows}"
        )

    batch = solve_coursed_rows(
        product=product,
        row_length_mm=row_length_mm,
        require_all_stones=require_all_stones,
        max_solutions=max_row_solutions,
    )

    candidates = batch.solutions
    if not candidates:
        raise ValueError("no row candidates available")

    def row_sort_key(row: CoursedRowSolution) -> tuple[int, int, tuple[int, ...]]:
        return (-len(row.usage_counts), -len(row.placements), _joint_signature(row))

    first_row = sorted(candidates, key=row_sort_key)[0]
    selected: list[CoursedRowSolution] = [first_row]

    while len(selected) < row_count:
        previous = selected[-1]
        used_row_signatures = {_row_signature(row) for row in selected}
        used_joint_signatures = {_joint_signature(row) for row in selected}
        previous_first_joint = _first_internal_joint(previous)
        is_last_row = len(selected) == row_count - 1
        first_row = selected[0] if is_last_row and len(selected) > 1 else None

        ranked = sorted(
            candidates,
            key=lambda row: (
                len(_shared_joints(previous, row)),
                _total_shared_joints_with_selected(row, selected),
                _identical_joint_set_count(row, selected),
                len(_shared_joints(row, first_row)) if first_row is not None else 0,
                _first_internal_joint(row) == previous_first_joint,
                _row_signature(row) in used_row_signatures,
                _joint_signature(row) in used_joint_signatures,
                -len(row.usage_counts),
                -len(row.placements),
                _row_signature(row),
            ),
        )

        picked = None

        for row in ranked:
            if (
                _row_signature(row) not in used_row_signatures
                and _joint_signature(row) not in used_joint_signatures
            ):
                picked = row
                break

        if picked is None:
            for row in ranked:
                if _row_signature(row) not in used_row_signatures:
                    picked = row
                    break

        if picked is None:
            picked = ranked[0] if ranked else None

        if picked is None:
            raise ValueError(f"could not find valid row selection at position {len(selected)}")

        selected.append(picked)

    rows: list[CoursedSupertileRow] = []
    total_usage_counts: dict[str, int] = {
        stone.key: 0 for stone in analysis.stones}
    total_shared_adjacent_joints = 0

    for idx, row in enumerate(selected):
        shared_with_previous: list[int] = []
        if idx > 0:
            shared_with_previous = _shared_joints(selected[idx - 1], row)
            total_shared_adjacent_joints += len(shared_with_previous)

        for stone_key, count in row.usage_counts.items():
            total_usage_counts[stone_key] += count

        # Shift row so the first stone straddles x=0 (toroidal wrapping)
        x_offset_mm = -(row.placements[0].length_mm // 2)

        rows.append(
            CoursedSupertileRow(
                row_index=idx,
                y_mm=idx * analysis.course_height_mm,
                row=row,
                internal_joint_positions_mm=_internal_joint_positions(row),
                shared_joints_with_previous=shared_with_previous,
                x_offset_mm=x_offset_mm,
            )
        )

    cross_tile_shared_joints = (
        len(_shared_joints(selected[-1], selected[0]))
        if len(selected) > 1
        else 0
    )

    # Choose running-bond shift: use row_length_mm // 2, but nudge to avoid
    # landing exactly on any internal joint position in any row.
    all_joints: set[int] = set()
    for row in selected:
        all_joints.update(_internal_joint_positions(row))
    shift_mm = row_length_mm // 2
    if shift_mm in all_joints:
        for delta in range(1, row_length_mm // 4):
            if shift_mm + delta not in all_joints:
                shift_mm = shift_mm + delta
                break
            if shift_mm - delta not in all_joints and shift_mm - delta > 0:
                shift_mm = shift_mm - delta
                break

    notes = list(batch.notes)
    notes.append(
        "rows selected greedily to reduce shared joints with the previous row")
    if cross_tile_shared_joints > 0:
        notes.append(
            f"{cross_tile_shared_joints} joint(s) align at the tile repeat boundary (last row ↔ first row)")

    return CoursedSupertileSolution(
        slug=analysis.slug,
        name=analysis.name,
        row_length_mm=row_length_mm,
        course_height_mm=analysis.course_height_mm,
        row_count=row_count,
        total_height_mm=row_count * analysis.course_height_mm,
        rows=rows,
        usage_counts={k: v for k, v in total_usage_counts.items() if v > 0},
        total_shared_adjacent_joints=total_shared_adjacent_joints,
        cross_tile_shared_joints=cross_tile_shared_joints,
        shift_mm=shift_mm,
        notes=notes,
    )
