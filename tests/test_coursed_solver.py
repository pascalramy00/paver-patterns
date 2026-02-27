from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.coursed.solver import (
    solve_coursed_row,
    solve_coursed_rows,
    solve_coursed_supertile
)


def test_coursed_demo_01_solves_single_row() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_row(
        product=product,
        row_length_mm=892,
        require_all_stones=True,
    )

    assert solution.row_length_mm == 892
    assert solution.course_height_mm == 121
    assert solution.usage_counts == {
        "A": 1,
        "B": 1,
        "C": 1,
        "D": 1,
    }


def test_coursed_demo_01_finds_multiple_rows() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    batch = solve_coursed_rows(
        product=product,
        row_length_mm=1300,
        require_all_stones=True,
        max_solutions=6,
    )

    assert batch.solution_count >= 3

    signatures = [
        tuple((placement.stone_key, placement.length_mm)
              for placement in solution.placements)
        for solution in batch.solutions
    ]
    assert len(signatures) == len(set(signatures))

    first_stone_keys = {
        solution.placements[0].stone_key for solution in batch.solutions}
    assert len(first_stone_keys) >= 2


def test_coursed_demo_01_builds_supertile() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=1300,
        row_count=3,
        require_all_stones=True,
        max_row_solutions=6,
    )

    assert solution.row_length_mm == 1300
    assert solution.course_height_mm == 121
    assert solution.row_count == 3
    assert solution.total_height_mm == 363
    assert len(solution.rows) == 3
    assert solution.total_shared_adjacent_joints >= 0


def test_coursed_demo_01_adjacent_rows_prefer_different_joint_sets_when_possible() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=1300,
        row_count=3,
        require_all_stones=True,
        max_row_solutions=8,
    )

    if len(solution.rows) >= 2:
        first = tuple(solution.rows[0].internal_joint_positions_mm)
        second = tuple(solution.rows[1].internal_joint_positions_mm)
        assert first != second


def test_coursed_demo_01_supertile_uses_varied_first_joints() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=1300,
        row_count=4,
        require_all_stones=True,
        max_row_solutions=12,
    )

    first_joints = [
        row.internal_joint_positions_mm[0]
        for row in solution.rows
        if row.internal_joint_positions_mm
    ]
    assert len(set(first_joints)) >= 2
