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


def calculate_pallet_waste_percent(
    usage_counts: dict[str, int],
    pallet_ratio: dict[str, int],
) -> float:
    """Calculate waste % if you buy whole pallets to cover this pattern.

    This is the commercial reality: if you need a certain amount of each stone,
    how many whole pallets must you buy, and how much gets left over?

    Example:
    - Pallet is 100A + 50B + 25C (ratio 4:2:1)
    - Pattern uses 81A + 40B + 20C
    - To get 81A, need ceil(81/4) = 21 pallet units → 84A + 42B + 21C
    - Leftover: 3A + 2B + 1C = 6 stones
    - Waste % = 6 / 147 ≈ 4.1%

    Returns a percentage (0-100).
    """
    if not usage_counts or not pallet_ratio:
        return 0.0

    # For each stone type, calculate how many pallet units needed
    pallet_units_needed: dict[str, int] = {}
    for stone_key, needed_count in usage_counts.items():
        pallet_per_unit = pallet_ratio.get(stone_key, 0)
        if pallet_per_unit <= 0:
            continue
        units = math.ceil(needed_count / pallet_per_unit)
        pallet_units_needed[stone_key] = units

    if not pallet_units_needed:
        return 0.0

    # The limiting factor: buy enough pallet units to cover the most demanding stone
    max_units = max(pallet_units_needed.values())

    # Calculate total stones if we buy max_units of each pallet
    total_purchased = sum(
        max_units * pallet_ratio.get(k, 0)
        for k in usage_counts.keys()
    )
    total_used = sum(usage_counts.values())

    if total_purchased <= 0:
        return 0.0

    waste_fraction = (total_purchased - total_used) / total_purchased
    return round(waste_fraction * 100, 2)


# Alternative metric (commented out): ratio consistency
# This measures how far the pattern's ratio is from the pallet's ratio.
# Useful if you care about composition consistency, but not commercial waste.
#
# def calculate_pallet_ratio_distance_percent(
#     usage_counts: dict[str, int],
#     pallet_ratio: dict[str, int],
# ) -> float:
#     """Calculate how far pattern ratio deviates from pallet ratio.
#
#     This is the normalized Euclidean distance between the actual pattern
#     ratio and the target pallet ratio.
#
#     Example:
#     - Pallet ratio: 4A : 2B : 1C (normalized)
#     - Pattern uses 81A + 40B + 20C → ratio 4.05:2:1 (normalized ~81:40:20)
#     - Distance measures how far this is from 4:2:1
#     - Returns as a percentage (0-100)
#
#     Returns a percentage (0-100).
#     """
#     pattern_ratio = _normalize_ratio(usage_counts)
#     pallet_ratio_norm = _normalize_ratio(pallet_ratio)
#
#     distance = _ratio_distance(pattern_ratio, pallet_ratio_norm)
#     return round(distance * 100, 2)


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


def validate_pallet_waste_tolerance(
    usage_counts: dict[str, int],
    pallet_ratio: dict[str, int],
    waste_tolerance: float | None,
) -> tuple[bool, str]:
    """Validate if usage_counts meets the pallet waste tolerance.

    Args:
        usage_counts: Dict of stone_key -> count in the pattern
        pallet_ratio: Dict of stone_key -> count per pallet unit (normalized)
        waste_tolerance: Max acceptable waste % (0-100), or None to skip check

    Returns:
        (is_valid, message): Whether solution meets tolerance and why
    """
    if waste_tolerance is None:
        return True, "pallet waste check skipped (tolerance: ignore)"

    if not pallet_ratio:
        return True, "no pallet ratio data available"

    pattern_keys = {k for k, v in usage_counts.items() if v > 0}
    pallet_keys = {k for k, v in pallet_ratio.items() if v > 0}

    if pattern_keys != pallet_keys:
        return (
            False,
            f"pattern uses {pattern_keys} but pallet has {pallet_keys}",
        )

    waste_pct = calculate_pallet_waste_percent(usage_counts, pallet_ratio)

    if waste_pct <= waste_tolerance:
        return True, f"{waste_pct:.1f}% waste (within {waste_tolerance:.1f}% tolerance)"
    else:
        return (
            False,
            f"no solution found: {waste_pct:.1f}% waste exceeds {waste_tolerance:.1f}% tolerance",
        )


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
