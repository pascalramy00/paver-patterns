from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.modular_analysis import analyze_modular_product


def test_modular_demo_01_units() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    analysis = analyze_modular_product(product)

    assert analysis.module_mm == 165
    assert analysis.preferred_repeat_max_width_u == 14
    assert analysis.preferred_repeat_max_height_u == 14

    dims = [(stone.key, stone.width_u, stone.height_u)
            for stone in analysis.stones]
    assert dims == [
        ("A", 1, 2),
        ("B", 2, 2),
        ("C", 3, 2),
    ]

    a_variants = [
        (variant.width_u, variant.height_u, variant.rotated)
        for variant in analysis.stones[0].variants
    ]
    assert a_variants == [
        (1, 2, False),
        (2, 1, True),
    ]
