from __future__ import annotations

from paver_patterns.application.search_patterns import search_coursed_patterns
from paver_patterns.application.search_wrapped_patterns import (
    search_wrapped_modular_patterns,
)
from paver_patterns.application.types import (
    SearchCoursedPatternsOptions,
    SearchPatternsOptions,
    SearchPatternsResponse,
    SearchWrappedModularPatternsOptions,
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.analysis import analyze_product
from paver_patterns.domain.enums import EngineKind


def search_patterns(options: SearchPatternsOptions) -> SearchPatternsResponse:
    product = load_product_set(options.product_path)
    analysis = analyze_product(product)

    notes: list[str] = list(analysis.notes)

    if analysis.engine == EngineKind.MODULAR:
        notes.append("engine: modular — using wrapped (toroidal) solver for seamless infinite tiling")
        result = search_wrapped_modular_patterns(
            SearchWrappedModularPatternsOptions(
                product_path=options.product_path,
                max_suggestions=options.max_suggestions,
                max_results=options.max_results,
                require_all_stones=options.require_all_stones,
                max_solutions_per_suggestion=options.max_solutions_per_suggestion,
                svg_out_dir=options.svg_out_dir,
                tiles_x=options.tiles_x,
                tiles_y=options.tiles_y,
                scale=options.scale,
                outline_stroke=options.outline_stroke,
            )
        )
        return SearchPatternsResponse(
            slug=result.slug,
            name=result.name,
            engine="modular_wrapped",
            modular_wrapped=result,
            notes=notes,
        )

    if analysis.engine == EngineKind.COURSED:
        notes.append("engine: coursed — rows fill exact length, cross-tile boundary joints are penalised")
        # Coursed SVG uses mm-based scale; convert the module-pixel scale to a
        # reasonable mm-per-pixel ratio (1 mm ≈ 0.2px at default 60 scale)
        coursed_scale = round(options.scale * (0.2 / 60), 4)
        result = search_coursed_patterns(
            SearchCoursedPatternsOptions(
                product_path=options.product_path,
                max_suggestions=options.max_suggestions,
                max_results=options.max_results,
                require_all_stones=options.require_all_stones,
                max_row_solutions=options.max_row_solutions,
                svg_out_dir=options.svg_out_dir,
                tiles_x=options.tiles_x,
                tiles_y=options.tiles_y,
                scale=coursed_scale,
                outline_stroke=options.outline_stroke,
            )
        )
        return SearchPatternsResponse(
            slug=result.slug,
            name=result.name,
            engine="coursed",
            coursed=result,
            notes=notes,
        )

    # FALLBACK — no suitable engine found
    notes.append(
        "engine: fallback — no usable module (GCD < 25 mm) and no shared course dimension; "
        "cannot generate patterns automatically"
    )
    return SearchPatternsResponse(
        slug=product.slug,
        name=product.name,
        engine="fallback",
        notes=notes,
    )
