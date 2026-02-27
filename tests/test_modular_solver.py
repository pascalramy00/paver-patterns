from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver import solve_modular_rectangle
from paver_patterns.engines.modular.solver import solve_modular_rectangles


def test_modular_demo_01_solves_6x2_with_all_stones() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    solution = solve_modular_rectangle(
        product=product,
        width_u=6,
        height_u=2,
        require_all_stones=True,
    )

    assert solution.module_mm == 165
    assert solution.board_width_u == 6
    assert solution.board_height_u == 2
    assert solution.board_width_mm == 990
    assert solution.board_height_mm == 330

    assert solution.usage_counts == {
        "A": 1,
        "B": 1,
        "C": 1,
    }

    assert len(solution.placements) == 3


def test_modular_demo_01_finds_multiple_6x4_solutions() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    batch = solve_modular_rectangles(
        product=product,
        width_u=6,
        height_u=4,
        require_all_stones=True,
        max_solutions=3,
    )

    assert batch.solution_count >= 2

    signatures = [
        tuple(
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
        for solution in batch.solutions
    ]
    assert len(signatures) == len(set(signatures))
