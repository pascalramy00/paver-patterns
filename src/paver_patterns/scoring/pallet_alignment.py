from __future__ import annotations

import math

from paver_patterns.domain.models import ProductSet

PalletMetrics = dict[str, int | float]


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

    best: PalletMetrics | None = None

    for repeat_multiplier in range(1, max_repeat_multiplier + 1):
        used_vector = {
            stone_key: usage_counts.get(stone_key, 0) * repeat_multiplier
            for stone_key in used_keys
        }

        pallet_multiplier = max(
            math.ceil(used_vector[stone_key] / pallet_mix[stone_key])
            for stone_key in used_keys
        )

        ordered_vector = {
            stone_key: pallet_mix[stone_key] * pallet_multiplier
            for stone_key in used_keys
        }

        leftover_vector = {
            stone_key: ordered_vector[stone_key] - used_vector[stone_key]
            for stone_key in used_keys
        }

        total_used_units = sum(used_vector.values())
        total_ordered_units = sum(ordered_vector.values())
        total_leftover_units = sum(leftover_vector.values())
        leftover_ratio = (
            total_leftover_units / total_ordered_units
            if total_ordered_units > 0
            else 0.0
        )

        candidate: PalletMetrics = {
            "best_repeat_multiplier": repeat_multiplier,
            "best_pallet_multiplier": pallet_multiplier,
            "total_used_units": total_used_units,
            "total_ordered_units": total_ordered_units,
            "total_leftover_units": total_leftover_units,
            "leftover_ratio": round(leftover_ratio, 6),
            "exact_fit": 1 if total_leftover_units == 0 else 0,
            "pallet_types_considered": len(pallet_mix),
            "used_pallet_types": len(used_keys),
        }

        if best is None:
            best = candidate
            continue

        best_key = (
            best["leftover_ratio"],
            best["best_pallet_multiplier"],
            best["best_repeat_multiplier"],
        )
        candidate_key = (
            candidate["leftover_ratio"],
            candidate["best_pallet_multiplier"],
            candidate["best_repeat_multiplier"],
        )

        if candidate_key < best_key:
            best = candidate

    if best is None:
        return None, {"pallet_types_considered": len(pallet_mix)}, ["no feasible mixed pallet alignment found"]

    best_repeat_multiplier = int(best["best_repeat_multiplier"])
    best_pallet_multiplier = int(best["best_pallet_multiplier"])
    total_leftover_units = int(best["total_leftover_units"])
    leftover_ratio = float(best["leftover_ratio"])

    pallet_multiplier_ratio = (
        (best_pallet_multiplier - 1) / max(1, max_repeat_multiplier - 1)
    )

    leftover_penalty = leftover_ratio ** 0.75
    pallet_score = max(
        0.0,
        min(
            100.0,
            100.0 * (1.0 - 0.92 * leftover_penalty -
                     0.08 * pallet_multiplier_ratio),
        ),
    )

    if total_leftover_units == 0:
        pallet_score = min(100.0, pallet_score + 12.0)

    pallet_score = round(pallet_score, 3)

    notes: list[str] = ["inventory mode: mixed pallet"]
    if total_leftover_units == 0:
        notes.append("exact mixed-pallet alignment found within search window")
        notes.append("zero pallet waste at the best repeat multiplier")
    else:
        notes.append(
            f"best mixed-pallet alignment found at repeat multiplier {best_repeat_multiplier} and pallet multiplier {best_pallet_multiplier}"
        )

    return pallet_score, best, notes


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

    best: PalletMetrics | None = None

    for repeat_multiplier in range(1, max_repeat_multiplier + 1):
        total_used_units = 0
        total_ordered_units = 0
        total_leftover_units = 0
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

        if used_type_count == 0:
            continue

        leftover_ratio = (
            total_leftover_units / total_ordered_units
            if total_ordered_units > 0
            else 0.0
        )

        candidate: PalletMetrics = {
            "best_repeat_multiplier": repeat_multiplier,
            "total_used_units": total_used_units,
            "total_ordered_units": total_ordered_units,
            "total_leftover_units": total_leftover_units,
            "leftover_ratio": round(leftover_ratio, 6),
            "exact_fit": 1 if total_leftover_units == 0 else 0,
            "pallet_types_considered": len(pallet_units_by_key),
            "used_pallet_types": used_type_count,
        }

        if best is None:
            best = candidate
            continue

        best_key = (
            best["leftover_ratio"],
            best["best_repeat_multiplier"],
        )
        candidate_key = (
            candidate["leftover_ratio"],
            candidate["best_repeat_multiplier"],
        )

        if candidate_key < best_key:
            best = candidate

    if best is None:
        return None, {"pallet_types_considered": len(pallet_units_by_key)}, ["no feasible per-stone pallet alignment found"]

    best_repeat_multiplier = int(best["best_repeat_multiplier"])
    total_leftover_units = int(best["total_leftover_units"])
    leftover_ratio = float(best["leftover_ratio"])

    multiplier_ratio = (
        (best_repeat_multiplier - 1) / max(1, max_repeat_multiplier - 1)
    )

    leftover_penalty = leftover_ratio ** 0.75
    pallet_score = max(
        0.0,
        min(
            100.0,
            100.0 * (1.0 - 0.90 * leftover_penalty - 0.10 * multiplier_ratio),
        ),
    )

    if total_leftover_units == 0:
        pallet_score = min(100.0, pallet_score + 12.0)

    pallet_score = round(pallet_score, 3)

    notes: list[str] = ["inventory mode: per-stone pallet"]
    if total_leftover_units == 0:
        notes.append(
            "exact per-stone pallet alignment found within search window")
        notes.append("zero pallet waste at the best repeat multiplier")
    else:
        notes.append(
            f"best per-stone pallet alignment found at repeat multiplier {best_repeat_multiplier}"
        )

    return pallet_score, best, notes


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
