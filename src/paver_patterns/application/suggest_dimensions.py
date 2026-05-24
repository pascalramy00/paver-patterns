from __future__ import annotations

import math
from math import gcd

from paver_patterns.application.types import (
    CoursedDimensionSuggestion,
    SuggestCoursedDimensionsOptions,
    SuggestCoursedDimensionsResponse,
    SuggestModularDimensionsOptions,
    SuggestModularDimensionsResponse,
    ModularDimensionSuggestion,
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.coursed_analysis import analyze_coursed_product
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.domain.models import ProductSet
from paver_patterns.utils.math_utils import gcd_many
from paver_patterns.scoring.pallet_alignment import _normalize_ratio


def _clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 3)


def _aspect_score(width: int, height: int) -> float:
    ratio = max(width / height, height / width)
    if ratio <= 1.0:
        return 100.0
    return _clamp_score(100.0 / ratio)


def _size_score(actual: int, minimum: int, maximum: int) -> float:
    if maximum <= minimum:
        return 100.0
    ratio = (actual - minimum) / (maximum - minimum)
    return _clamp_score(100.0 * (1.0 - ratio))


def _modular_fit_count(width_u: int, height_u: int, stone_variants: list[list[tuple[int, int]]]) -> int:
    count = 0
    for variants in stone_variants:
        if any(vw <= width_u and vh <= height_u for vw, vh in variants):
            count += 1
    return count


def _gcd_from_values(values: list[int]) -> int:
    current = 0
    for value in values:
        current = gcd(current, value)
    return current


def _calculate_min_area_for_pallet_ratio(
    product: ProductSet,
    stone_area_by_key: dict[str, int],
) -> int | None:
    """Calculate minimum board area needed to achieve pallet ratio.

    Returns the area of one unit of the pallet ratio pattern.
    For example, if pallet is {A: 32, B: 32, C: 16} (ratio 2:2:1),
    and stone areas are {A: 1, B: 4, C: 6}, then minimum area = 2*1 + 2*4 + 1*6 = 16.
    """
    if product.inventory is None:
        return None

    pallet_dict: dict[str, int] | None = None
    if product.inventory.mixed_pallet is not None:
        pallet_dict = {
            item.stone_key: item.units
            for item in product.inventory.mixed_pallet.items
        }
    elif product.inventory.per_stone_pallet is not None:
        pallet_dict = {
            item.stone_key: item.units_per_pallet
            for item in product.inventory.per_stone_pallet.items
        }

    if pallet_dict is None:
        return None

    normalized_ratio = _normalize_ratio(pallet_dict)

    min_area = sum(
        normalized_ratio.get(key, 0) * stone_area_by_key.get(key, 0)
        for key in normalized_ratio.keys()
    )

    return min_area if min_area > 0 else None


def _mixed_pallet_inventory_fit_score(
    stone_keys: list[str],
    stone_areas: dict[str, int],
    inventory_units: dict[str, int],
    board_area_u2: int,
) -> tuple[float | None, list[str]]:
    relevant_units = [
        inventory_units[key]
        for key in stone_keys
        if key in inventory_units and inventory_units[key] > 0
    ]
    if len(relevant_units) != len(stone_keys):
        return None, []

    ratio_gcd = _gcd_from_values(relevant_units)
    if ratio_gcd <= 0:
        return None, []

    normalized_counts = {
        key: inventory_units[key] // ratio_gcd
        for key in stone_keys
    }

    recipe_area_block = sum(
        normalized_counts[key] * stone_areas[key]
        for key in stone_keys
    )
    if recipe_area_block <= 0:
        return None, []

    remainder = board_area_u2 % recipe_area_block
    distance_to_multiple = min(remainder, recipe_area_block - remainder)
    closeness = 1.0 - (distance_to_multiple / recipe_area_block)

    score = _clamp_score(100.0 * closeness)

    notes: list[str] = []
    if remainder == 0:
        notes.append(
            "board area matches an exact mixed-pallet recipe area block")
    elif distance_to_multiple <= max(1, recipe_area_block // 6):
        notes.append(
            "board area is close to a mixed-pallet recipe area multiple")

    return score, notes


def suggest_modular_dimensions(
    options: SuggestModularDimensionsOptions,
) -> SuggestModularDimensionsResponse:
    product = load_product_set(options.product_path)
    analysis = analyze_modular_product(product)

    stone_variants = [
        [(variant.width_u, variant.height_u) for variant in stone.variants]
        for stone in analysis.stones
    ]
    stone_area_by_key = {
        stone.key: stone.width_u * stone.height_u
        for stone in analysis.stones
    }
    stone_areas = list(stone_area_by_key.values())
    stone_keys = [stone.key for stone in analysis.stones]

    inventory_units_by_key: dict[str, int] | None = None
    if product.inventory is not None and product.inventory.mixed_pallet is not None:
        inventory_units_by_key = {
            item.stone_key: item.units
            for item in product.inventory.mixed_pallet.items
        }

    pallet_ratio_min_area: int | None = None
    if options.prioritize_pallet_ratio:
        pallet_ratio_min_area = _calculate_min_area_for_pallet_ratio(
            product, stone_area_by_key
        )

    area_gcd = gcd_many(stone_areas)
    min_required_area = sum(
        stone_areas) if options.require_all_stones else min(stone_areas)
    max_area = analysis.preferred_repeat_max_width_u * \
        analysis.preferred_repeat_max_height_u

    start_width = options.min_width_u or 1
    start_height = options.min_height_u or 1

    candidates: list[ModularDimensionSuggestion] = []

    for width_u in range(start_width, analysis.preferred_repeat_max_width_u + 1):
        for height_u in range(start_height, analysis.preferred_repeat_max_height_u + 1):
            area_u2 = width_u * height_u

            if area_u2 < min_required_area:
                continue

            if area_u2 % area_gcd != 0:
                continue

            if pallet_ratio_min_area is not None and area_u2 % pallet_ratio_min_area != 0:
                continue

            fit_count = _modular_fit_count(width_u, height_u, stone_variants)
            if fit_count < len(analysis.stones):
                continue

            aspect = _aspect_score(width_u, height_u)
            size = _size_score(area_u2, min_required_area, max_area)

            edge_fit_hits = 0
            for variants in stone_variants:
                if any(width_u % vw == 0 or height_u % vh == 0 for vw, vh in variants):
                    edge_fit_hits += 1

            edge_fit_score = _clamp_score(
                100.0 * (edge_fit_hits / max(1, len(analysis.stones)))
            )

            inventory_fit_score: float | None = None
            inventory_notes: list[str] = []
            if inventory_units_by_key is not None:
                inventory_fit_score, inventory_notes = _mixed_pallet_inventory_fit_score(
                    stone_keys=stone_keys,
                    stone_areas=stone_area_by_key,
                    inventory_units=inventory_units_by_key,
                    board_area_u2=area_u2,
                )

            if inventory_fit_score is None:
                score = _clamp_score(
                    0.45 * aspect
                    + 0.40 * size
                    + 0.15 * edge_fit_score
                )
            else:
                score = _clamp_score(
                    0.30 * aspect
                    + 0.25 * size
                    + 0.15 * edge_fit_score
                    + 0.30 * inventory_fit_score
                )

            notes: list[str] = []
            if area_u2 == min_required_area:
                notes.append("minimum area to fit all stones once")
            if width_u == height_u:
                notes.append("square repeat")
            if edge_fit_hits == len(analysis.stones):
                notes.append("every stone has at least one edge-friendly fit")
            notes.extend(inventory_notes)

            candidates.append(
                ModularDimensionSuggestion(
                    width_u=width_u,
                    height_u=height_u,
                    board_width_mm=width_u * analysis.module_mm,
                    board_height_mm=height_u * analysis.module_mm,
                    area_u2=area_u2,
                    score=score,
                    notes=notes,
                )
            )

    candidates.sort(
        key=lambda item: (
            -item.score,
            item.area_u2,
            abs(item.width_u - item.height_u),
            item.width_u,
            item.height_u,
        )
    )

    return SuggestModularDimensionsResponse(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        suggestions=candidates[: options.max_suggestions],
        notes=[
            *analysis.notes,
            "suggestions are heuristic only and do not guarantee a valid exact-cover solve",
        ],
    )


def _can_make_exact_sum(lengths: list[int], target: int) -> bool:
    if target < 0:
        return False
    reachable = [False] * (target + 1)
    reachable[0] = True

    for subtotal in range(target + 1):
        if not reachable[subtotal]:
            continue
        for length in lengths:
            nxt = subtotal + length
            if nxt <= target:
                reachable[nxt] = True

    return reachable[target]


def _coursed_row_length_is_feasible(
    lengths: list[int],
    row_length_mm: int,
    require_all_stones: bool,
) -> bool:
    if require_all_stones:
        required_once = sum(lengths)
        if row_length_mm < required_once:
            return False
        return _can_make_exact_sum(lengths, row_length_mm - required_once)

    return _can_make_exact_sum(lengths, row_length_mm)


def _row_count_score(row_count: int) -> float:
    if row_count == 1:
        return 45.0
    if row_count == 2:
        return 80.0
    if row_count in {3, 4, 5, 6}:
        return 100.0
    if row_count <= 8:
        return 85.0
    return max(40.0, 100.0 - (row_count - 8) * 8.0)


def suggest_coursed_dimensions(
    options: SuggestCoursedDimensionsOptions,
) -> SuggestCoursedDimensionsResponse:
    product = load_product_set(options.product_path)
    analysis = analyze_coursed_product(product)

    lengths = [stone.length_mm for stone in analysis.stones]
    row_length_gcd = gcd_many(lengths)
    min_row_length = sum(
        lengths) if options.require_all_stones else min(lengths)
    max_row_count = options.max_row_count or analysis.preferred_repeat_max_rows
    max_row_count = min(max_row_count, analysis.preferred_repeat_max_rows)

    suggestions: list[CoursedDimensionSuggestion] = []

    for row_length_mm in range(
        row_length_gcd,
        analysis.preferred_repeat_max_width_mm + 1,
        row_length_gcd,
    ):
        if row_length_mm < min_row_length:
            continue

        if not _coursed_row_length_is_feasible(
            lengths,
            row_length_mm,
            options.require_all_stones,
        ):
            continue

        for row_count in range(options.min_row_count, max_row_count + 1):
            total_height_mm = row_count * analysis.course_height_mm
            area_mm2 = row_length_mm * total_height_mm

            aspect = _aspect_score(row_length_mm, total_height_mm)
            size = _size_score(
                area_mm2,
                min_row_length * analysis.course_height_mm,
                analysis.preferred_repeat_max_width_mm
                * analysis.preferred_repeat_max_rows
                * analysis.course_height_mm,
            )
            rows = _row_count_score(row_count)

            score = _clamp_score(
                0.45 * aspect
                + 0.30 * size
                + 0.25 * rows
            )

            notes: list[str] = []
            if row_length_mm == min_row_length:
                notes.append("minimum row length to use all stones once")
            if row_count in {3, 4, 5, 6}:
                notes.append("good row-count range for varied supertiles")
            if row_length_mm % max(lengths) == 0:
                notes.append(
                    "row length aligns cleanly with longest stone length")

            suggestions.append(
                CoursedDimensionSuggestion(
                    row_length_mm=row_length_mm,
                    row_count=row_count,
                    total_height_mm=total_height_mm,
                    area_mm2=area_mm2,
                    score=score,
                    notes=notes,
                )
            )

    suggestions.sort(
        key=lambda item: (
            -item.score,
            item.area_mm2,
            item.row_length_mm,
            item.row_count,
        )
    )

    return SuggestCoursedDimensionsResponse(
        slug=analysis.slug,
        name=analysis.name,
        course_height_mm=analysis.course_height_mm,
        suggestions=suggestions[: options.max_suggestions],
        notes=[
            *analysis.notes,
            "suggestions are heuristic only and do not guarantee a high-quality multi-row supertile",
        ],
    )


def suggest_wrapped_modular_dimensions(
    options: SuggestModularDimensionsOptions,
) -> SuggestModularDimensionsResponse:
    product = load_product_set(options.product_path)
    analysis = analyze_modular_product(product)

    stone_variants = [
        [(variant.width_u, variant.height_u) for variant in stone.variants]
        for stone in analysis.stones
    ]
    stone_area_by_key = {
        stone.key: stone.width_u * stone.height_u
        for stone in analysis.stones
    }
    stone_areas = list(stone_area_by_key.values())
    stone_keys = [stone.key for stone in analysis.stones]

    inventory_units_by_key: dict[str, int] | None = None
    if product.inventory is not None and product.inventory.mixed_pallet is not None:
        inventory_units_by_key = {
            item.stone_key: item.units
            for item in product.inventory.mixed_pallet.items
        }

    pallet_ratio_min_area: int | None = None
    if options.prioritize_pallet_ratio:
        pallet_ratio_min_area = _calculate_min_area_for_pallet_ratio(
            product, stone_area_by_key
        )

    area_gcd = gcd_many(stone_areas)
    min_required_area = (
        sum(stone_areas) if options.require_all_stones else min(stone_areas)
    )
    max_area = (
        analysis.preferred_repeat_max_width_u
        * analysis.preferred_repeat_max_height_u
    )

    start_width = options.min_width_u or 1
    start_height = options.min_height_u or 1

    candidates: list[ModularDimensionSuggestion] = []

    for width_u in range(start_width, analysis.preferred_repeat_max_width_u + 1):
        for height_u in range(start_height, analysis.preferred_repeat_max_height_u + 1):
            area_u2 = width_u * height_u

            if area_u2 < min_required_area:
                continue

            if area_u2 % area_gcd != 0:
                continue

            if pallet_ratio_min_area is not None and area_u2 % pallet_ratio_min_area != 0:
                continue

            fit_count = _modular_fit_count(width_u, height_u, stone_variants)
            if fit_count < len(analysis.stones):
                continue

            aspect = _aspect_score(width_u, height_u)
            size = _size_score(area_u2, min_required_area, max_area)

            min_side = min(width_u, height_u)
            torus_balance_score = _clamp_score(
                100.0 * min(1.0, min_side / 3.0)
            )

            wrap_ok_hits = 0
            wrap_interior_hits = 0

            for variants in stone_variants:
                if any(vw <= width_u and vh <= height_u for vw, vh in variants):
                    wrap_ok_hits += 1
                if any(vw < width_u and vh < height_u for vw, vh in variants):
                    wrap_interior_hits += 1

            if wrap_ok_hits < len(analysis.stones):
                continue

            wrap_friendly_score = _clamp_score(
                100.0 * (wrap_interior_hits / max(1, len(analysis.stones)))
            )

            inventory_fit_score: float | None = None
            inventory_notes: list[str] = []
            if inventory_units_by_key is not None:
                inventory_fit_score, inventory_notes = _mixed_pallet_inventory_fit_score(
                    stone_keys=stone_keys,
                    stone_areas=stone_area_by_key,
                    inventory_units=inventory_units_by_key,
                    board_area_u2=area_u2,
                )

            if inventory_fit_score is None:
                score = _clamp_score(
                    0.24 * aspect
                    + 0.20 * size
                    + 0.28 * torus_balance_score
                    + 0.28 * wrap_friendly_score
                )
            else:
                score = _clamp_score(
                    0.22 * aspect
                    + 0.18 * size
                    + 0.28 * torus_balance_score
                    + 0.22 * wrap_friendly_score
                    + 0.10 * inventory_fit_score
                )

            notes: list[str] = []
            if area_u2 == min_required_area:
                notes.append("minimum area to fit all stones once")
            if width_u == height_u:
                notes.append("square repeat")
            if min_side >= 3:
                notes.append("good torus proportions for wrapped search")
            if wrap_interior_hits == len(analysis.stones):
                notes.append(
                    "every stone has at least one interior-friendly fit")
            notes.extend(inventory_notes)

            candidates.append(
                ModularDimensionSuggestion(
                    width_u=width_u,
                    height_u=height_u,
                    board_width_mm=width_u * analysis.module_mm,
                    board_height_mm=height_u * analysis.module_mm,
                    area_u2=area_u2,
                    score=score,
                    notes=notes,
                )
            )

    candidates.sort(
        key=lambda item: (
            -item.score,
            item.area_u2,
            abs(item.width_u - item.height_u),
            item.width_u,
            item.height_u,
        )
    )

    return SuggestModularDimensionsResponse(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        suggestions=candidates[: options.max_suggestions],
        notes=[
            *analysis.notes,
            "wrapped suggestions are heuristic only and prefer torus-friendly repeat units",
        ],
    )
