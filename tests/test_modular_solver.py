from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver import solve_modular_rectangle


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
