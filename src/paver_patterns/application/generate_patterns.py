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
from paver_patterns.engines.coursed.solver import (
    solve_coursed_row,
    solve_coursed_rows,
    solve_coursed_supertile,
    calculate_target_pallet_counts,
)
from paver_patterns.engines.modular.solver import (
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

    ranked_solutions = [
        ModularSolutionWithScore(
            solution=solution,
            score=score_modular_solution(product, solution),
        )
        for solution in batch.solutions
    ]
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

    target_counts = None
    if options.pallet_alignment_mode.value != "ignore":
        target_counts = calculate_target_pallet_counts(
            product,
            options.row_count,
        )

    result = solve_coursed_supertile(
        product=product,
        row_length_mm=options.row_length_mm,
        row_count=options.row_count,
        require_all_stones=options.require_all_stones,
        max_row_solutions=options.max_row_solutions,
        pallet_alignment_mode=options.pallet_alignment_mode,
        target_usage_counts=target_counts,
        pallet_alignment_tolerance=options.pallet_alignment_tolerance,
    )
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
