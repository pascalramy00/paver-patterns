from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver_wrapped_cpsat import (
    solve_modular_torus_cpsat,
    solve_modular_tori_cpsat,
)


def test_solve_modular_torus_cpsat_returns_result() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    result = solve_modular_torus_cpsat(
        product=product,
        width_u=3,
        height_u=6,
        require_all_stones=True,
    )

    assert result.module_mm == 165
    assert result.board_width_u == 3
    assert result.board_height_u == 6
    assert result.board_width_mm == 495
    assert result.board_height_mm == 990
    assert len(result.placements) > 0
    assert len(result.usage_counts) > 0


def test_solve_modular_tori_cpsat_returns_batch() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    batch = solve_modular_tori_cpsat(
        product=product,
        width_u=4,
        height_u=4,
        require_all_stones=True,
        max_solutions=2,
    )

    assert batch.module_mm == 165
    assert batch.solution_count <= 2
    assert batch.solution_count >= 1
    assert len(batch.solutions) == batch.solution_count


def test_solve_modular_torus_cpsat_placements_have_wrap_fields() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    result = solve_modular_torus_cpsat(
        product=product,
        width_u=3,
        height_u=6,
        require_all_stones=True,
    )

    for placement in result.placements:
        assert hasattr(placement, 'wraps_x')
        assert hasattr(placement, 'wraps_y')
        assert isinstance(placement.wraps_x, bool)
        assert isinstance(placement.wraps_y, bool)


def test_solve_modular_torus_cpsat_require_all_stones() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    result = solve_modular_torus_cpsat(
        product=product,
        width_u=4,
        height_u=4,
        require_all_stones=True,
    )

    for stone in product.stones:
        assert stone.key in result.usage_counts
        assert result.usage_counts[stone.key] >= 1


def test_solve_modular_torus_cpsat_no_solution_raises() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")

    try:
        solve_modular_torus_cpsat(
            product=product,
            width_u=1,
            height_u=1,
            require_all_stones=True,
        )
        assert False, "expected ValueError"
    except ValueError:
        pass
