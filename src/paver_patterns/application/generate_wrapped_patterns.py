from __future__ import annotations

from pathlib import Path

from paver_patterns.application.types import (
    ModularWrappedSolveResponse,
    SolveModularWrappedOptions,
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver_wrapped import solve_modular_tori
from paver_patterns.render.svg import write_modular_wrapped_svg
from paver_patterns.scoring.pattern_score import score_wrapped_modular_solution


def generate_modular_wrapped_patterns(
    options: SolveModularWrappedOptions,
) -> ModularWrappedSolveResponse:
    product = load_product_set(options.product_path)

    batch = solve_modular_tori(
        product=product,
        width_u=options.width_u,
        height_u=options.height_u,
        require_all_stones=options.require_all_stones,
        max_solutions=options.max_solutions,
    )

    result = batch.solutions[0]
    score = score_wrapped_modular_solution(product, result)

    svg_out: str | None = None
    if options.svg_out is not None:
        written = write_modular_wrapped_svg(
            result,
            Path(options.svg_out),
            scale=options.scale,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            outline_stroke=options.outline_stroke,
        )
        svg_out = str(written)

    return ModularWrappedSolveResponse(
        result=result,
        score=score,
        svg_out=svg_out,
    )
