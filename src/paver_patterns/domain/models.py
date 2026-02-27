from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, model_validator

from paver_patterns.domain.enums import JointMode, RotationPolicy


class StoneSpec(BaseModel):
    key: str = Field(min_length=1)
    width_mm: int = Field(gt=0)
    height_mm: int = Field(gt=0)

    rotation_policy: RotationPolicy = RotationPolicy.FORBID

    pallet_units: Optional[int] = Field(default=None, ge=1)
    pallet_rows: Optional[int] = Field(default=None, ge=1)

    color: Optional[str] = None
    label: Optional[str] = None


class JointSpec(BaseModel):
    mode: JointMode = JointMode.UNIFORM
    width_mm: int = Field(default=0, ge=0)


class ProductHints(BaseModel):
    preferred_repeat_max_width_mm: int = Field(default=2400, ge=1)
    preferred_repeat_max_height_mm: int = Field(default=2400, ge=1)
    force_common_course: bool = False
    force_modular: bool = False


class ProductSet(BaseModel):
    slug: str = Field(min_length=1)
    name: str = Field(min_length=1)
    manufacturer: Optional[str] = None

    stones: list[StoneSpec] = Field(min_length=1)
    joint: JointSpec = Field(default_factory=JointSpec)
    hints: ProductHints = Field(default_factory=ProductHints)

    @model_validator(mode="after")
    def validate_unique_keys(self) -> "ProductSet":
        keys = [s.key for s in self.stones]
        if len(keys) != len(set(keys)):
            raise ValueError("stone keys must be unique")
        return self

    @property
    def widths_mm(self) -> list[int]:
        return [s.width_mm for s in self.stones]

    @property
    def heights_mm(self) -> list[int]:
        return [s.height_mm for s in self.stones]
