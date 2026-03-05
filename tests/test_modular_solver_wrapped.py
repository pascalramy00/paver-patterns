from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver_wrapped import (
    _wrapped_rect_cells,
    solve_modular_tori,
    solve_modular_torus,
)


def test_wrapped_rect_cells_wraps_x_without_self_overlap() -> None:
    wrapped = _wrapped_rect_cells(
        x_u=2,
        y_u=0,
        width_u=3,
        height_u=2,
        board_width_u=4,
        board_height_u=4,
    )

    assert wrapped is not None
    assert wrapped.wraps_x is True
    assert wrapped.wraps_y is False
    assert len(wrapped.cells) == 6
    assert len(set(wrapped.cells)) == 6


def test_wrapped_rect_cells_rejects_self_overlap() -> None:
    wrapped = _wrapped_rect_cells(
        x_u=0,
        y_u=0,
        width_u=3,
        height_u=2,
        board_width_u=2,
        board_height_u=4,
    )

    assert wrapped is None


def test_wrapped_modular_demo_01_solves_6x2_with_all_stones() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json"
    )
    solution = solve_modular_torus(
        product=product,
        width_u=6,
        height_u=2,
        require_all_stones=True,
    )

    assert solution.module_mm == 165
    assert solution.board_width_u == 6
    assert solution.board_height_u == 2
    assert solution.usage_counts == {
        "A": 1,
        "B": 1,
        "C": 1,
    }
    assert len(solution.placements) == 3


def test_wrapped_modular_demo_01_finds_multiple_6x4_solutions() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json"
    )
    batch = solve_modular_tori(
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
                    placement.wraps_x,
                    placement.wraps_y,
                )
                for placement in solution.placements
            )
        )
        for solution in batch.solutions
    ]
    assert len(signatures) == len(set(signatures))
