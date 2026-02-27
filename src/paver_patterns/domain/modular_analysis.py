from __future__ import annotations

from pydantic import BaseModel, Field

from paver_patterns.domain.analysis import analyze_product
from paver_patterns.domain.enums import EngineKind, RotationPolicy
from paver_patterns.domain.models import ProductSet, StoneSpec
from paver_patterns.utils.math_utils import gcd_many


class ModularVariant(BaseModel):
    width_u: int = Field(gt=0)
    height_u: int = Field(gt=0)
    rotated: bool = False


class ModularStone(BaseModel):
    key: str
    width_mm: int
    height_mm: int
    width_u: int = Field(gt=0)
    height_u: int = Field(gt=0)
    pallet_units: int | None = None
    variants: list[ModularVariant] = Field(default_factory=list)


class ModularProductAnalysis(BaseModel):
    slug: str
    name: str
    module_mm: int = Field(gt=0)
    preferred_repeat_max_width_u: int = Field(gt=0)
    preferred_repeat_max_height_u: int = Field(gt=0)
    stones: list[ModularStone]
    notes: list[str] = Field(default_factory=list)


def square_module_mm(product: ProductSet) -> int:
    dims: list[int] = []
    for stone in product.stones:
        dims.append(stone.width_mm)
        dims.append(stone.height_mm)
    return gcd_many(dims)


def _variants_for_stone(stone: StoneSpec, module_mm: int) -> list[ModularVariant]:
    width_u = stone.width_mm // module_mm
    height_u = stone.height_mm // module_mm

    variants = [
        ModularVariant(width_u=width_u, height_u=height_u, rotated=False)
    ]

    if stone.rotation_policy == RotationPolicy.ALLOW and width_u != height_u:
        variants.append(
            ModularVariant(width_u=height_u, height_u=width_u, rotated=True)
        )

    return variants


def analyze_modular_product(product: ProductSet) -> ModularProductAnalysis:
    base = analyze_product(product)
    if base.engine != EngineKind.MODULAR:
        raise ValueError(
            f"product '{product.slug}' is not modular (detected engine: {base.engine.value})"
        )

    module_mm = base.module_mm or square_module_mm(product)
    if module_mm <= 0:
        raise ValueError("module_mm must be > 0")

    stones: list[ModularStone] = []
    for stone in product.stones:
        if stone.width_mm % module_mm != 0 or stone.height_mm % module_mm != 0:
            raise ValueError(
                f"stone '{stone.key}' does not fit cleanly on module {module_mm} mm"
            )

        stones.append(
            ModularStone(
                key=stone.key,
                width_mm=stone.width_mm,
                height_mm=stone.height_mm,
                width_u=stone.width_mm // module_mm,
                height_u=stone.height_mm // module_mm,
                pallet_units=stone.pallet_units,
                variants=_variants_for_stone(stone, module_mm),
            )
        )

    max_width_u = max(
        1, product.hints.preferred_repeat_max_width_mm // module_mm)
    max_height_u = max(
        1, product.hints.preferred_repeat_max_height_mm // module_mm)

    notes = list(base.notes)
    snapped_width_mm = max_width_u * module_mm
    snapped_height_mm = max_height_u * module_mm

    if snapped_width_mm != product.hints.preferred_repeat_max_width_mm:
        notes.append(
            f"preferred repeat max width snapped down to {snapped_width_mm} mm"
        )
    if snapped_height_mm != product.hints.preferred_repeat_max_height_mm:
        notes.append(
            f"preferred repeat max height snapped down to {snapped_height_mm} mm"
        )

    return ModularProductAnalysis(
        slug=product.slug,
        name=product.name,
        module_mm=module_mm,
        preferred_repeat_max_width_u=max_width_u,
        preferred_repeat_max_height_u=max_height_u,
        stones=stones,
        notes=notes,
    )
