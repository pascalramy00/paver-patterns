from __future__ import annotations

from pathlib import Path

from paver_patterns.application.types import (
    CoursedRowBatchResponse,
    CoursedRowResponse,
    CoursedSupertileResponse,
    ModularSolutionWithScore,
    ModularSolveBatchResponse,
    ModularSolveResponse,
    SolveCoursedOptions,
    SolveCoursedRowOptions,
    SolveModularOptions,
)
from paver_patterns.catalog.loader import load_product_set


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
from paver_patterns.engines.coursed.solver import (
    solve_coursed_row,
    solve_coursed_rows,
    solve_coursed_supertile,
)
from paver_patterns.scoring.pallet_alignment import validate_pallet_waste_tolerance
from paver_patterns.engines.modular.solver_unified import (
    solve_modular_rectangle,
    solve_modular_rectangles,
)
from paver_patterns.render.svg import write_coursed_svg, write_modular_svg
from paver_patterns.scoring.pattern_score import (
    score_coursed_supertile,
    score_modular_solution,
)


def generate_modular_patterns(
    options: SolveModularOptions,
) -> ModularSolveResponse | ModularSolveBatchResponse:
    product = load_product_set(options.product_path)

    if options.max_solutions == 1:
        result = solve_modular_rectangle(
            product=product,
            width_u=options.width_u,
            height_u=options.height_u,
            require_all_stones=options.require_all_stones,
        )

        # Check pallet waste tolerance if specified
        if options.pallet_waste_tolerance is not None:
            pallet_ratio = _get_pallet_ratio(product)
            if pallet_ratio:
                is_valid, msg = validate_pallet_waste_tolerance(
                    result.usage_counts,
                    pallet_ratio,
                    options.pallet_waste_tolerance,
                )
                if not is_valid:
                    raise ValueError(msg)

        score = score_modular_solution(product, result)

        svg_out_path: str | None = None
        if options.svg_out is not None:
            written = write_modular_svg(
                result,
                Path(options.svg_out),
                scale=options.scale,
                tiles_x=options.tiles_x,
                tiles_y=options.tiles_y,
                outline_stroke=options.outline_stroke,
            )
            svg_out_path = str(written)

        return ModularSolveResponse(
            result=result,
            score=score,
            svg_out=svg_out_path,
        )

    batch = solve_modular_rectangles(
        product=product,
        width_u=options.width_u,
        height_u=options.height_u,
        require_all_stones=options.require_all_stones,
        max_solutions=options.max_solutions,
    )

    pallet_ratio = _get_pallet_ratio(product) if options.pallet_waste_tolerance is not None else None

    ranked_solutions = []
    for solution in batch.solutions:
        # Check pallet waste tolerance if specified
        if options.pallet_waste_tolerance is not None and pallet_ratio:
            is_valid, _ = validate_pallet_waste_tolerance(
                solution.usage_counts,
                pallet_ratio,
                options.pallet_waste_tolerance,
            )
            if not is_valid:
                continue

        ranked_solutions.append(
            ModularSolutionWithScore(
                solution=solution,
                score=score_modular_solution(product, solution),
            )
        )
    ranked_solutions.sort(
        key=lambda item: item.score.composite_score,
        reverse=True,
    )

    svg_out_paths: list[str] | None = None
    if options.svg_out is not None:
        base = Path(options.svg_out)
        written_paths: list[str] = []

        for index, item in enumerate(ranked_solutions, start=1):
            numbered = base.with_name(
                f"{base.stem}_{index:02d}{base.suffix or '.svg'}"
            )
            written = write_modular_svg(
                item.solution,
                numbered,
                scale=options.scale,
                tiles_x=options.tiles_x,
                tiles_y=options.tiles_y,
                outline_stroke=options.outline_stroke,
            )
            written_paths.append(str(written))

        svg_out_paths = written_paths

    return ModularSolveBatchResponse(
        batch=batch,
        ranked_solutions=ranked_solutions,
        svg_out=svg_out_paths,
    )


def generate_coursed_rows(
    options: SolveCoursedRowOptions,
) -> CoursedRowResponse | CoursedRowBatchResponse:
    product = load_product_set(options.product_path)

    if options.max_solutions == 1:
        result = solve_coursed_row(
            product=product,
            row_length_mm=options.row_length_mm,
            require_all_stones=options.require_all_stones,
        )
        return CoursedRowResponse(result=result)

    batch = solve_coursed_rows(
        product=product,
        row_length_mm=options.row_length_mm,
        require_all_stones=options.require_all_stones,
        max_solutions=options.max_solutions,
    )
    return CoursedRowBatchResponse(batch=batch)


def generate_coursed_supertile(
    options: SolveCoursedOptions,
) -> CoursedSupertileResponse:
    product = load_product_set(options.product_path)

    result = solve_coursed_supertile(
        product=product,
        row_length_mm=options.row_length_mm,
        row_count=options.row_count,
        require_all_stones=options.require_all_stones,
        max_row_solutions=options.max_row_solutions,
    )

    # Check pallet waste tolerance if specified
    if options.pallet_waste_tolerance is not None:
        pallet_ratio = _get_pallet_ratio(product)
        if pallet_ratio:
            is_valid, msg = validate_pallet_waste_tolerance(
                result.usage_counts,
                pallet_ratio,
                options.pallet_waste_tolerance,
            )
            if not is_valid:
                raise ValueError(msg)

    score = score_coursed_supertile(product, result)

    svg_out: str | None = None
    if options.svg_out is not None:
        written = write_coursed_svg(
            result,
            Path(options.svg_out),
            scale=options.scale,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            outline_stroke=options.outline_stroke,
        )
        svg_out = str(written)

    return CoursedSupertileResponse(
        result=result,
        score=score,
        svg_out=svg_out,
    )
