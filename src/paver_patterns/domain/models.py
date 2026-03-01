from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, model_validator

from paver_patterns.domain.enums import JointMode, RotationPolicy


class StoneSpec(BaseModel):
    key: str = Field(min_length=1)
    width_mm: int = Field(gt=0)
    height_mm: int = Field(gt=0)

    rotation_policy: RotationPolicy = RotationPolicy.FORBID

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


class MixedPalletItem(BaseModel):
    stone_key: str = Field(min_length=1)
    units: int = Field(gt=0)


class MixedPalletSpec(BaseModel):
    items: list[MixedPalletItem] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_keys(self) -> "MixedPalletSpec":
        keys = [item.stone_key for item in self.items]
        if len(keys) != len(set(keys)):
            raise ValueError("mixed pallet item stone keys must be unique")
        return self


class PerStonePalletItem(BaseModel):
    stone_key: str = Field(min_length=1)
    units_per_pallet: int = Field(gt=0)


class PerStonePalletSpec(BaseModel):
    items: list[PerStonePalletItem] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_keys(self) -> "PerStonePalletSpec":
        keys = [item.stone_key for item in self.items]
        if len(keys) != len(set(keys)):
            raise ValueError("per-stone pallet item stone keys must be unique")
        return self


class InventorySpec(BaseModel):
    mixed_pallet: MixedPalletSpec | None = None
    per_stone_pallet: PerStonePalletSpec | None = None

    @model_validator(mode="after")
    def validate_exactly_one_strategy(self) -> "InventorySpec":
        strategies = [
            self.mixed_pallet is not None,
            self.per_stone_pallet is not None,
        ]
        if sum(strategies) > 1:
            raise ValueError("inventory can define only one pallet strategy")
        return self


class ProductSet(BaseModel):
    slug: str = Field(min_length=1)
    name: str = Field(min_length=1)
    manufacturer: Optional[str] = None

    stones: list[StoneSpec] = Field(min_length=1)
    joint: JointSpec = Field(default_factory=JointSpec)
    hints: ProductHints = Field(default_factory=ProductHints)

    inventory: InventorySpec | None = None

    @model_validator(mode="after")
    def validate_unique_keys(self) -> "ProductSet":
        keys = [s.key for s in self.stones]
        if len(keys) != len(set(keys)):
            raise ValueError("stone keys must be unique")

        valid_keys = set(keys)

        if self.inventory and self.inventory.mixed_pallet:
            for item in self.inventory.mixed_pallet.items:
                if item.stone_key not in valid_keys:
                    raise ValueError(
                        f"mixed pallet references unknown stone key '{item.stone_key}'"
                    )

        if self.inventory and self.inventory.per_stone_pallet:
            for item in self.inventory.per_stone_pallet.items:
                if item.stone_key not in valid_keys:
                    raise ValueError(
                        f"per-stone pallet references unknown stone key '{item.stone_key}'"
                    )

        return self

    @property
    def widths_mm(self) -> list[int]:
        return [s.width_mm for s in self.stones]

    @property
    def heights_mm(self) -> list[int]:
        return [s.height_mm for s in self.stones]
