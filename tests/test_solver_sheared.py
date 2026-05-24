from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.engines.modular.solver_sheared import (
    Lattice,
    enumerate_lattices,
    solve_sheared,
)
from paver_patterns.application.search_sheared_patterns import search_sheared_patterns
from paver_patterns.application.types import SearchShearedPatternsOptions

DEMO = "src/paver_patterns/catalog/fixtures/modular_demo_01.json"


def test_enumerate_lattices_includes_shear() -> None:
    lats = enumerate_lattices(18, max_W=10, max_H=10, require_shear=True)
    assert any(lat.S > 0 for lat in lats)
    for lat in lats:
        assert lat.W * lat.H == 18


def test_enumerate_lattices_no_shear() -> None:
    lats = enumerate_lattices(18, max_W=10, max_H=10, require_shear=False)
    assert any(lat.S == 0 for lat in lats)


def test_enumerate_lattices_sorted_compact_first() -> None:
    lats = enumerate_lattices(36, max_W=20, max_H=20, require_shear=False)
    perimeters = [lat.W + lat.H for lat in lats]
    assert perimeters == sorted(perimeters)


def test_solve_sheared_finds_solution() -> None:
    product = load_product_set(DEMO)
    analysis = analyze_modular_product(product)
    # 2:2:1 ratio at k=1: 2A(2u²) + 2B(4u²) + 1C(6u²) = 18u²
    counts = {"A": 2, "B": 2, "C": 1}
    lat = Lattice(W=3, H=6, S=1)
    result = solve_sheared(lat, counts, analysis, time_limit_sec=10.0)
    assert result is not None
    assert len(result.placements) == 5
    assert result.lattice_W == 3
    assert result.lattice_H == 6
    assert result.lattice_S == 1


def test_solve_sheared_exact_counts() -> None:
    product = load_product_set(DEMO)
    analysis = analyze_modular_product(product)
    counts = {"A": 2, "B": 2, "C": 1}
    lats = enumerate_lattices(18, max_W=10, max_H=10, require_shear=True)
    result = None
    for lat in lats:
        result = solve_sheared(lat, counts, analysis, time_limit_sec=5.0)
        if result is not None:
            break
    assert result is not None
    usage: dict[str, int] = {}
    for p in result.placements:
        usage[p.stone_key] = usage.get(p.stone_key, 0) + 1
    assert usage == counts


def test_solve_sheared_infeasible_returns_none() -> None:
    product = load_product_set(DEMO)
    analysis = analyze_modular_product(product)
    # 1x1 lattice is too small for any stone
    result = solve_sheared(Lattice(1, 1, 0), {"A": 1}, analysis, time_limit_sec=2.0)
    assert result is None


def test_search_sheared_finds_results() -> None:
    result = search_sheared_patterns(
        SearchShearedPatternsOptions(
            product_path=DEMO,
            max_results=2,
            k_max=3,
            time_limit_sec=30.0,
            per_lattice_sec=5.0,
            require_shear=True,
        )
    )
    assert result.solved_count >= 1
    assert len(result.results) == result.solved_count
    for r in result.results:
        assert r.lattice_S > 0


def test_search_sheared_exact_pallet_ratio() -> None:
    result = search_sheared_patterns(
        SearchShearedPatternsOptions(
            product_path=DEMO,
            max_results=1,
            k_max=2,
            time_limit_sec=30.0,
            per_lattice_sec=5.0,
            require_shear=True,
        )
    )
    assert result.solved_count >= 1
    r = result.results[0]
    usage: dict[str, int] = {}
    for p in r.placements:
        usage[p.stone_key] = usage.get(p.stone_key, 0) + 1
    assert usage == r.counts


def test_search_sheared_placements_cover_lattice() -> None:
    result = search_sheared_patterns(
        SearchShearedPatternsOptions(
            product_path=DEMO,
            max_results=1,
            k_max=3,
            time_limit_sec=30.0,
            per_lattice_sec=5.0,
        )
    )
    assert result.solved_count >= 1
    r = result.results[0]
    expected_area = r.lattice_W * r.lattice_H
    actual_area = sum(p.width_u * p.height_u for p in r.placements)
    assert actual_area == expected_area
