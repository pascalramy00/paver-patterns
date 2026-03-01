from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.coursed.solver import solve_coursed_supertile
from paver_patterns.engines.modular.solver import solve_modular_rectangle
from paver_patterns.scoring.pattern_score import (
    score_coursed_supertile,
    score_modular_solution,
)


def test_score_modular_solution_returns_breakdown() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    solution = solve_modular_rectangle(
        product=product,
        width_u=6,
        height_u=2,
        require_all_stones=True,
    )
    score = score_modular_solution(product, solution)

    assert score.kind == "modular"
    assert 0 <= score.composite_score <= 100
    assert 0 <= score.seam_score <= 100
    assert score.pallet_score is not None
    assert score.metrics["best_repeat_multiplier"] >= 1
    assert score.metrics["best_pallet_multiplier"] >= 1
    assert score.metrics["total_leftover_units"] > 0


def test_score_coursed_supertile_returns_breakdown() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=1300,
        row_count=4,
        require_all_stones=True,
        max_row_solutions=12,
    )
    score = score_coursed_supertile(product, solution)

    assert score.kind == "coursed"
    assert 0 <= score.composite_score <= 100
    assert 0 <= score.seam_score <= 100
    assert score.pallet_score is None
    assert score.metrics["total_shared_adjacent_joints"] == 0
    assert score.metrics["pallet_types_considered"] == 0
