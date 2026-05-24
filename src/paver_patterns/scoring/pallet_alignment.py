from __future__ import annotations

import math
from functools import reduce
from math import gcd

from paver_patterns.domain.models import ProductSet

PalletMetrics = dict[str, int | float]


def _gcd_of_list(values: list[int]) -> int:
    if not values:
        return 1
    return reduce(gcd, values)


def _normalize_ratio(counts: dict[str, int]) -> dict[str, int]:
    values = [v for v in counts.values() if v > 0]
    if not values:
        return counts
    common_divisor = _gcd_of_list(values)
    return {k: v // common_divisor if v > 0 else 0 for k, v in counts.items()}


def _ratio_distance(pattern_ratio: dict[str, int], pallet_ratio: dict[str, int]) -> float:
    pattern_keys = set(k for k, v in pattern_ratio.items() if v > 0)
    pallet_keys = set(k for k, v in pallet_ratio.items() if v > 0)

    if pattern_keys != pallet_keys:
        return 1.0

    sum_sq_diff = sum((pattern_ratio[k] - pallet_ratio[k]) ** 2 for k in pattern_keys)
    total = sum(pattern_ratio[k] + pallet_ratio[k] for k in pattern_keys)

    if total == 0:
        return 0.0
    distance = math.sqrt(sum_sq_diff) / total
    return min(1.0, distance)


def usage_counts_match_pallet_ratio(
    product: ProductSet,
    usage_counts: dict[str, int],
) -> bool:
    """Check if usage_counts ratio matches the pallet ratio exactly."""
    if product.inventory is None:
        return False

    pallet_ratio: dict[str, int] | None = None

    if product.inventory.mixed_pallet is not None:
        pallet_ratio = {
            item.stone_key: item.units
            for item in product.inventory.mixed_pallet.items
        }
    elif product.inventory.per_stone_pallet is not None:
        pallet_ratio = {
            item.stone_key: item.units_per_pallet
            for item in product.inventory.per_stone_pallet.items
        }

    if pallet_ratio is None:
        return False

    pattern_ratio = _normalize_ratio(usage_counts)
    pallet_ratio_norm = _normalize_ratio(pallet_ratio)

    pattern_keys = set(k for k, v in pattern_ratio.items() if v > 0)
    pallet_keys = set(k for k, v in pallet_ratio_norm.items() if v > 0)

    if pattern_keys != pallet_keys:
        return False

    return all(pattern_ratio[k] == pallet_ratio_norm[k] for k in pattern_keys)


def _evaluate_mixed_pallet_alignment(
    product: ProductSet,
    usage_counts: dict[str, int],
    *,
    max_repeat_multiplier: int,
) -> tuple[float | None, PalletMetrics, list[str]]:
    if product.inventory is None or product.inventory.mixed_pallet is None:
        return None, {"pallet_types_considered": 0}, ["no mixed pallet data available"]

    pallet_mix = {
        item.stone_key: item.units
        for item in product.inventory.mixed_pallet.items
    }

    used_keys = [stone_key for stone_key,
                 count in usage_counts.items() if count > 0]
    if not used_keys:
        return None, {"pallet_types_considered": len(pallet_mix)}, ["no used stone types"]

    pattern_ratio = _normalize_ratio(usage_counts)
    pallet_ratio = _normalize_ratio(pallet_mix)

    distance = _ratio_distance(pattern_ratio, pallet_ratio)
    pallet_score = round(100.0 * (1.0 - distance), 3)

    metrics: PalletMetrics = {
        "pallet_types_considered": len(pallet_mix),
        "used_pallet_types": len(used_keys),
        "ratio_distance": round(distance, 6),
    }

    notes: list[str] = ["inventory mode: mixed pallet"]
    if distance == 0.0:
        notes.append("pattern ratio matches pallet ratio perfectly")
    else:
        notes.append(
            f"pattern ratio differs from pallet ratio (distance: {distance:.3f})"
        )

    return pallet_score, metrics, notes


def _evaluate_per_stone_pallet_alignment(
    product: ProductSet,
    usage_counts: dict[str, int],
    *,
    max_repeat_multiplier: int,
) -> tuple[float | None, PalletMetrics, list[str]]:
    if product.inventory is None or product.inventory.per_stone_pallet is None:
        return None, {"pallet_types_considered": 0}, ["no per-stone pallet data available"]

    pallet_units_by_key = {
        item.stone_key: item.units_per_pallet
        for item in product.inventory.per_stone_pallet.items
    }

    used_keys = [stone_key for stone_key,
                 count in usage_counts.items() if count > 0]
    if not used_keys:
        return None, {"pallet_types_considered": len(pallet_units_by_key)}, ["no used stone types"]

    pattern_ratio = _normalize_ratio(usage_counts)
    pallet_ratio = _normalize_ratio(pallet_units_by_key)

    distance = _ratio_distance(pattern_ratio, pallet_ratio)
    pallet_score = round(100.0 * (1.0 - distance), 3)

    metrics: PalletMetrics = {
        "pallet_types_considered": len(pallet_units_by_key),
        "used_pallet_types": len(used_keys),
        "ratio_distance": round(distance, 6),
    }

    notes: list[str] = ["inventory mode: per-stone pallet"]
    if distance == 0.0:
        notes.append("pattern ratio matches pallet ratio perfectly")
    else:
        notes.append(
            f"pattern ratio differs from pallet ratio (distance: {distance:.3f})"
        )

    return pallet_score, metrics, notes


def evaluate_pallet_alignment(
    product: ProductSet,
    usage_counts: dict[str, int],
    *,
    max_repeat_multiplier: int = 48,
) -> tuple[float | None, PalletMetrics, list[str]]:
    if product.inventory is None:
        return None, {"pallet_types_considered": 0}, ["no pallet pack data available"]

    if product.inventory.mixed_pallet is not None:
        return _evaluate_mixed_pallet_alignment(
            product,
            usage_counts,
            max_repeat_multiplier=max_repeat_multiplier,
        )

    if product.inventory.per_stone_pallet is not None:
        return _evaluate_per_stone_pallet_alignment(
            product,
            usage_counts,
            max_repeat_multiplier=max_repeat_multiplier,
        )

    return None, {"pallet_types_considered": 0}, ["no pallet pack data available"]
