from __future__ import annotations

from pydantic import BaseModel, Field

from paver_patterns.domain.enums import EngineKind
from paver_patterns.domain.models import ProductSet
from paver_patterns.utils.math_utils import gcd_many


class ProductAnalysis(BaseModel):
    engine: EngineKind
    common_course_mm: int | None = None
    module_mm: int | None = None
    notes: list[str] = Field(default_factory=list)


def _common_dimension_mm(product: ProductSet) -> int | None:
    widths = set(product.widths_mm)
    heights = set(product.heights_mm)

    if len(widths) == 1:
        return next(iter(widths))
    if len(heights) == 1:
        return next(iter(heights))
    return None


def _candidate_module_mm(product: ProductSet) -> int:
    dims: list[int] = []
    for stone in product.stones:
        dims.append(stone.width_mm)
        dims.append(stone.height_mm)
    return gcd_many(dims)


def analyze_product(product: ProductSet) -> ProductAnalysis:
    notes: list[str] = []

    if product.hints.force_common_course:
        common = _common_dimension_mm(product)
        return ProductAnalysis(
            engine=EngineKind.COURSED,
            common_course_mm=common,
            notes=["forced coursed by product hints"],
        )

    if product.hints.force_modular:
        module = _candidate_module_mm(product)
        return ProductAnalysis(
            engine=EngineKind.MODULAR,
            module_mm=module,
            notes=["forced modular by product hints"],
        )

    module = _candidate_module_mm(product)
    if module >= 25:
        notes.append(f"all dimensions share a usable module: {module} mm")
        return ProductAnalysis(
            engine=EngineKind.MODULAR,
            module_mm=module,
            notes=notes,
        )

    common = _common_dimension_mm(product)
    if common is not None:
        notes.append(f"all pieces share a common dimension: {common} mm")
        return ProductAnalysis(
            engine=EngineKind.COURSED,
            common_course_mm=common,
            notes=notes,
        )

    notes.append("no strong common course and module is too fine")
    return ProductAnalysis(
        engine=EngineKind.FALLBACK,
        module_mm=module,
        notes=notes,
    )
