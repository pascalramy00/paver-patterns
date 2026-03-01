from __future__ import annotations

from paver_patterns.application.types import InspectProductResult
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.analysis import analyze_product


def inspect_product(product_path: str) -> InspectProductResult:
    product = load_product_set(product_path)
    analysis = analyze_product(product)

    return InspectProductResult(
        slug=product.slug,
        name=product.name,
        engine=analysis.engine.value,
        common_course_mm=analysis.common_course_mm,
        module_mm=analysis.module_mm,
        notes=analysis.notes,
    )
