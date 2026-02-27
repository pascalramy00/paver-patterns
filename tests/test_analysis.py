from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.analysis import analyze_product
from paver_patterns.domain.enums import EngineKind


def test_modular_01_is_modular() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    analysis = analyze_product(product)

    assert analysis.engine == EngineKind.MODULAR
    assert analysis.module_mm == 165


def test_coursed_01_is_coursed() -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    analysis = analyze_product(product)

    assert analysis.engine == EngineKind.COURSED
    assert analysis.common_course_mm == 121
