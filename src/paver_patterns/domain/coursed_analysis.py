from __future__ import annotations

from pydantic import BaseModel, Field

from paver_patterns.domain.analysis import analyze_product
from paver_patterns.domain.enums import EngineKind
from paver_patterns.domain.models import ProductSet


class CoursedStone(BaseModel):
    key: str
    length_mm: int = Field(gt=0)
    course_height_mm: int = Field(gt=0)
    pallet_units: int | None = None


class CoursedProductAnalysis(BaseModel):
    slug: str
    name: str
    course_height_mm: int = Field(gt=0)
    preferred_repeat_max_width_mm: int = Field(gt=0)
    preferred_repeat_max_rows: int = Field(gt=0)
    stones: list[CoursedStone]
    notes: list[str] = Field(default_factory=list)


def _shared_course_dimension_mm(product: ProductSet) -> int | None:
    widths = set(product.widths_mm)
    heights = set(product.heights_mm)

    if len(widths) == 1:
        return next(iter(widths))
    if len(heights) == 1:
        return next(iter(heights))
    return None


def analyze_coursed_product(product: ProductSet) -> CoursedProductAnalysis:
    base = analyze_product(product)
    if base.engine != EngineKind.COURSED:
        raise ValueError(
            f"product '{product.slug}' is not coursed (detected engine: {base.engine.value})"
        )

    course_height_mm = base.common_course_mm or _shared_course_dimension_mm(
        product)
    if course_height_mm is None or course_height_mm <= 0:
        raise ValueError("could not determine shared course dimension")

    stones: list[CoursedStone] = []
    for stone in product.stones:
        if stone.width_mm == course_height_mm and stone.height_mm != course_height_mm:
            length_mm = stone.height_mm
        elif stone.height_mm == course_height_mm and stone.width_mm != course_height_mm:
            length_mm = stone.width_mm
        else:
            raise ValueError(
                f"stone '{stone.key}' does not map cleanly to a coursed orientation"
            )

        stones.append(
            CoursedStone(
                key=stone.key,
                length_mm=length_mm,
                course_height_mm=course_height_mm,
                pallet_units=stone.pallet_units,
            )
        )

    preferred_repeat_max_rows = max(
        1, product.hints.preferred_repeat_max_height_mm // course_height_mm
    )

    notes = list(base.notes)
    snapped_height_mm = preferred_repeat_max_rows * course_height_mm
    if snapped_height_mm != product.hints.preferred_repeat_max_height_mm:
        notes.append(
            f"preferred repeat max height snapped down to {snapped_height_mm} mm"
        )

    return CoursedProductAnalysis(
        slug=product.slug,
        name=product.name,
        course_height_mm=course_height_mm,
        preferred_repeat_max_width_mm=product.hints.preferred_repeat_max_width_mm,
        preferred_repeat_max_rows=preferred_repeat_max_rows,
        stones=stones,
        notes=notes,
    )
