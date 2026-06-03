from __future__ import annotations

import time
from math import gcd
from pathlib import Path

from paver_patterns.application.types import (
    SearchShearedPatternsOptions,
    SearchShearedPatternsResponse,
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.engines.modular.solver_unified import (
    solve_sheared,
)

# For lattice enumeration, keep using the original enumerate_lattices
# This is search-specific logic, not solver logic
from dataclasses import dataclass

@dataclass(frozen=True)
class Lattice:
    W: int
    H: int
    S: int

    @property
    def area(self) -> int:
        return self.W * self.H


def enumerate_lattices(
    area: int,
    *,
    max_W: int,
    max_H: int,
    max_shear: int | None = None,
    require_shear: bool = False,
) -> list[Lattice]:
    """Enumerate lattice configurations for a given area."""
    lattices: list[Lattice] = []
    for W in range(1, min(max_W, area) + 1):
        if area % W != 0:
            continue
        H = area // W
        if H > max_H:
            continue
        s_max = W - 1
        if max_shear is not None:
            s_max = min(s_max, max_shear)
        s_start = 1 if require_shear else 0
        for S in range(s_start, s_max + 1):
            lattices.append(Lattice(W, H, S))

    lattices.sort(key=lambda lat: (lat.W + lat.H, 0 if lat.S > 0 else 1, lat.S))
    return lattices
from paver_patterns.render.svg import write_sheared_svg
from paver_patterns.scoring.pallet_alignment import validate_pallet_waste_tolerance


def _get_pallet_ratio(product) -> dict[str, int] | None:
    """Extract and normalize pallet ratio from product inventory."""
    if product.inventory is None:
        return None

    if product.inventory.mixed_pallet is not None:
        ratio = {
            item.stone_key: item.units
            for item in product.inventory.mixed_pallet.items
        }
    elif product.inventory.per_stone_pallet is not None:
        ratio = {
            item.stone_key: item.units_per_pallet
            for item in product.inventory.per_stone_pallet.items
        }
    else:
        return None

    # Normalize the ratio
    from math import gcd
    from functools import reduce

    values = [v for v in ratio.values() if v > 0]
    if not values:
        return None
    divisor = reduce(gcd, values)
    return {k: v // divisor if v > 0 else 0 for k, v in ratio.items()}


def _normalize_ratio(counts: dict[str, int]) -> dict[str, int]:
    vals = [v for v in counts.values() if v > 0]
    if not vals:
        return counts
    g = vals[0]
    for v in vals[1:]:
        g = gcd(g, v)
    return {k: v // g for k, v in counts.items() if v > 0}


def search_sheared_patterns(
    options: SearchShearedPatternsOptions,
) -> SearchShearedPatternsResponse:
    product = load_product_set(options.product_path)
    analysis = analyze_modular_product(product)

    if product.inventory is None or product.inventory.mixed_pallet is None:
        return SearchShearedPatternsResponse(
            slug=analysis.slug,
            name=analysis.name,
            module_mm=analysis.module_mm,
            solved_count=0,
            results=[],
            notes=["no mixed_pallet inventory — cannot derive pallet ratio"],
        )

    raw_counts = {
        item.stone_key: item.units
        for item in product.inventory.mixed_pallet.items
    }
    ratio = _normalize_ratio(raw_counts)

    stone_area_by_key = {
        stone.key: stone.width_u * stone.height_u
        for stone in analysis.stones
    }
    min_ratio_area = sum(ratio[k] * stone_area_by_key[k] for k in ratio)

    max_W = int(
        (options.max_repeat_width_mm or analysis.preferred_repeat_max_width_u * analysis.module_mm)
        / analysis.module_mm
    )
    max_H = int(
        (options.max_repeat_height_mm or analysis.preferred_repeat_max_height_u * analysis.module_mm)
        / analysis.module_mm
    )

    results: list[ShearedSolveResult] = []
    notes: list[str] = []
    t0 = time.time()
    lattices_tried = 0
    pallet_ratio = _get_pallet_ratio(product) if options.pallet_waste_tolerance is not None else None

    for k in range(1, options.k_max + 1):
        if time.time() - t0 >= options.time_limit_sec:
            notes.append(f"time limit reached after {lattices_tried} lattices tried")
            break
        if len(results) >= options.max_results:
            break

        total_area = k * min_ratio_area
        counts = {key: k * ratio[key] for key in ratio}

        lattices = enumerate_lattices(
            total_area,
            max_W=max_W,
            max_H=max_H,
            require_shear=options.require_shear,
        )

        for lat in lattices:
            if time.time() - t0 >= options.time_limit_sec:
                break
            if len(results) >= options.max_results:
                break

            lattices_tried += 1
            remaining = max(0.1, options.time_limit_sec - (time.time() - t0))
            result = solve_sheared(
                lat,
                counts,
                analysis,
                time_limit_sec=min(options.per_lattice_sec, remaining),
            )
            if result is not None:
                # Check pallet waste tolerance if specified
                if options.pallet_waste_tolerance is not None and pallet_ratio:
                    is_valid, _ = validate_pallet_waste_tolerance(
                        result.counts,
                        pallet_ratio,
                        options.pallet_waste_tolerance,
                    )
                    if not is_valid:
                        continue

                result.k = k
                results.append(result)

    if options.svg_out_dir is not None:
        out_dir = Path(options.svg_out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for i, result in enumerate(results, start=1):
            filename = f"{i:02d}_{result.lattice_W}x{result.lattice_H}_S{result.lattice_S}_k{result.k}.svg"
            write_sheared_svg(
                result,
                out_dir / filename,
                tiles_x=options.tiles_x,
                tiles_y=options.tiles_y,
                scale=options.scale,
                outline_stroke=options.outline_stroke,
            )
            result.notes.append(f"svg: {out_dir / filename}")

    notes.append(f"searched {lattices_tried} lattice(s) across k=1..{min(options.k_max, k)}")
    if not results:
        notes.append(
            f"no pattern found within repeat limits ({max_W}×{max_H} u, "
            f"k≤{options.k_max}) for ratio {ratio}"
        )

    return SearchShearedPatternsResponse(
        slug=analysis.slug,
        name=analysis.name,
        module_mm=analysis.module_mm,
        solved_count=len(results),
        results=results,
        notes=notes,
    )
