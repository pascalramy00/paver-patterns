from __future__ import annotations

import math

from paver_patterns.domain.models import ProductSet


def evaluate_pallet_alignment(
    product: ProductSet,
    usage_counts: dict[str, int],
    *,
    max_repeat_multiplier: int = 48,
) -> tuple[float | None, dict[str, int | float], list[str]]:
    pallet_units_by_key = {
        stone.key: stone.pallet_units
        for stone in product.stones
        if stone.pallet_units is not None
    }

    if not pallet_units_by_key:
        return (
            None,
            {"pallet_types_considered": 0},
            ["no pallet pack data available"],
        )

    best: dict[str, int | float] | None = None

    for repeat_multiplier in range(1, max_repeat_multiplier + 1):
        total_used_units = 0
        total_ordered_units = 0
        total_leftover_units = 0
        partial_type_count = 0
        exact_type_count = 0
        used_type_count = 0

        for stone_key, pallet_units in pallet_units_by_key.items():
            used_per_repeat = usage_counts.get(stone_key, 0)
            if used_per_repeat <= 0:
                continue

            used_type_count += 1
            used_units = used_per_repeat * repeat_multiplier
            pallets_opened = math.ceil(used_units / pallet_units)
            ordered_units = pallets_opened * pallet_units
            leftover_units = ordered_units - used_units

            total_used_units += used_units
            total_ordered_units += ordered_units
            total_leftover_units += leftover_units

            if leftover_units == 0:
                exact_type_count += 1
            else:
                partial_type_count += 1

        if used_type_count == 0:
            continue

        leftover_ratio = (
            total_leftover_units / total_ordered_units
            if total_ordered_units > 0
            else 0.0
        )

        candidate = {
            "best_repeat_multiplier": repeat_multiplier,
            "total_used_units": total_used_units,
            "total_ordered_units": total_ordered_units,
            "total_leftover_units": total_leftover_units,
            "leftover_ratio": round(leftover_ratio, 6),
            "partial_type_count": partial_type_count,
            "exact_type_count": exact_type_count,
            "pallet_types_considered": len(pallet_units_by_key),
            "used_pallet_types": used_type_count,
        }

        if best is None:
            best = candidate
            continue

        best_key = (
            best["leftover_ratio"],
            best["partial_type_count"],
            best["best_repeat_multiplier"],
        )
        candidate_key = (
            candidate["leftover_ratio"],
            candidate["partial_type_count"],
            candidate["best_repeat_multiplier"],
        )

        if candidate_key < best_key:
            best = candidate

    if best is None:
        return (
            None,
            {"pallet_types_considered": len(pallet_units_by_key)},
            ["no used stone types had pallet data"],
        )

    multiplier_ratio = (
        (best["best_repeat_multiplier"] - 1) /
        max(1, max_repeat_multiplier - 1)
    )
    pallet_score = max(
        0.0,
        min(
            100.0,
            100.0
            * (
                1.0
                - 0.80 * best["leftover_ratio"]
                - 0.20 * multiplier_ratio
            ),
        ),
    )
    pallet_score = round(pallet_score, 3)

    notes: list[str] = []
    if best["total_leftover_units"] == 0:
        notes.append("exact pallet alignment found within search window")
    else:
        notes.append(
            f"best pallet alignment found at repeat multiplier {best['best_repeat_multiplier']}"
        )

    return pallet_score, best, notes
