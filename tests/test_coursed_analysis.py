from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.coursed_analysis import analyze_coursed_product


def test_coursed_demo_01_analysis() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    analysis = analyze_coursed_product(product)

    assert analysis.course_height_mm == 121
    assert analysis.preferred_repeat_max_width_mm == 2400
    assert analysis.preferred_repeat_max_rows == 19

    lengths = [(stone.key, stone.length_mm) for stone in analysis.stones]
    assert lengths == [
        ("A", 166),
        ("B", 204),
        ("C", 242),
        ("D", 280),
    ]
