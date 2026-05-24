from __future__ import annotations

import typer

from paver_patterns.application.generate_patterns import (
    generate_coursed_rows,
    generate_coursed_supertile,
    generate_modular_patterns,
)
from paver_patterns.application.generate_wrapped_patterns import (
    generate_modular_wrapped_patterns,
)
from paver_patterns.application.inspect_product import inspect_product

from paver_patterns.application.search_patterns import (
    search_coursed_patterns,
    search_modular_patterns,
    search_modular_patterns_cpsat,
)
from paver_patterns.application.search_wrapped_patterns import (
    search_wrapped_modular_patterns_cpsat,
)
from paver_patterns.application.suggest_dimensions import (
    suggest_coursed_dimensions,
    suggest_modular_dimensions,
)
from paver_patterns.application.types import (
    SearchCoursedPatternsOptions,
    SearchModularPatternsOptions,
    SearchPatternsOptions,
    SolveCoursedOptions,
    SolveCoursedRowOptions,
    SolveModularOptions,
    SuggestCoursedDimensionsOptions,
    SuggestModularDimensionsOptions,
    SearchWrappedModularPatternsOptions,
    SolveModularWrappedOptions,
)

from paver_patterns.application.search_wrapped_patterns import (
    search_wrapped_modular_patterns,
)
from paver_patterns.application.search import search_patterns

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Paver pattern tools."""
    return None


@app.command("inspect")
def inspect_command(path: str) -> None:
    result = inspect_product(path)
    print(result.model_dump_json(indent=2))


@app.command("solve-modular")
def solve_modular_command(
    path: str,
    width_u: int = typer.Option(..., "--width-u", min=1),
    height_u: int = typer.Option(..., "--height-u", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    svg_out: str | None = typer.Option(None, "--svg-out"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    max_solutions: int = typer.Option(1, "--max-solutions", min=1),
) -> None:
    result = generate_modular_patterns(
        SolveModularOptions(
            product_path=path,
            width_u=width_u,
            height_u=height_u,
            require_all_stones=require_all_stones,
            svg_out=svg_out,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            max_solutions=max_solutions,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("solve-coursed-row")
def solve_coursed_row_command(
    path: str,
    row_length_mm: int = typer.Option(..., "--row-length-mm", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    max_solutions: int = typer.Option(1, "--max-solutions", min=1),
) -> None:
    result = generate_coursed_rows(
        SolveCoursedRowOptions(
            product_path=path,
            row_length_mm=row_length_mm,
            require_all_stones=require_all_stones,
            max_solutions=max_solutions,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("solve-coursed")
def solve_coursed_command(
    path: str,
    row_length_mm: int = typer.Option(..., "--row-length-mm", min=1),
    row_count: int = typer.Option(..., "--row-count", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    max_row_solutions: int = typer.Option(24, "--max-row-solutions", min=1),
    svg_out: str | None = typer.Option(None, "--svg-out"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: float = typer.Option(0.2, "--scale", min=0.01),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
) -> None:
    result = generate_coursed_supertile(
        SolveCoursedOptions(
            product_path=path,
            row_length_mm=row_length_mm,
            row_count=row_count,
            require_all_stones=require_all_stones,
            max_row_solutions=max_row_solutions,
            svg_out=svg_out,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("suggest-modular-dimensions")
def suggest_modular_dimensions_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_width_u: int | None = typer.Option(None, "--min-width-u", min=1),
    min_height_u: int | None = typer.Option(None, "--min-height-u", min=1),
) -> None:
    result = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            require_all_stones=require_all_stones,
            min_width_u=min_width_u,
            min_height_u=min_height_u,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("suggest-coursed-dimensions")
def suggest_coursed_dimensions_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_row_count: int = typer.Option(1, "--min-row-count", min=1),
    max_row_count: int | None = typer.Option(None, "--max-row-count", min=1),
) -> None:
    result = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            require_all_stones=require_all_stones,
            min_row_count=min_row_count,
            max_row_count=max_row_count,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search-modular")
def search_modular_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_width_u: int | None = typer.Option(None, "--min-width-u", min=1),
    min_height_u: int | None = typer.Option(None, "--min-height-u", min=1),
    max_solutions_per_suggestion: int = typer.Option(
        4, "--max-solutions-per-suggestion", min=1
    ),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    prioritize_pallet_ratio: bool = typer.Option(
        False, "--prioritize-pallet-ratio/--no-prioritize-pallet-ratio"
    ),
) -> None:
    result = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            min_width_u=min_width_u,
            min_height_u=min_height_u,
            max_solutions_per_suggestion=max_solutions_per_suggestion,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            prioritize_pallet_ratio=prioritize_pallet_ratio,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search-coursed")
def search_coursed_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_row_count: int = typer.Option(1, "--min-row-count", min=1),
    max_row_count: int | None = typer.Option(None, "--max-row-count", min=1),
    max_row_solutions: int = typer.Option(24, "--max-row-solutions", min=1),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: float = typer.Option(0.2, "--scale", min=0.01),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
) -> None:
    result = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            min_row_count=min_row_count,
            max_row_count=max_row_count,
            max_row_solutions=max_row_solutions,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search")
def search_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    max_solutions_per_suggestion: int = typer.Option(
        4, "--max-solutions-per-suggestion", min=1
    ),
    max_row_solutions: int = typer.Option(24, "--max-row-solutions", min=1),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
) -> None:
    """Auto-detect engine and search for the best patterns."""
    result = search_patterns(
        SearchPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            max_solutions_per_suggestion=max_solutions_per_suggestion,
            max_row_solutions=max_row_solutions,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("solve-modular-wrapped")
def solve_modular_wrapped_command(
    path: str,
    width_u: int = typer.Option(..., "--width-u", min=1),
    height_u: int = typer.Option(..., "--height-u", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    svg_out: str | None = typer.Option(None, "--svg-out"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    max_solutions: int = typer.Option(1, "--max-solutions", min=1),
) -> None:
    result = generate_modular_wrapped_patterns(
        SolveModularWrappedOptions(
            product_path=path,
            width_u=width_u,
            height_u=height_u,
            require_all_stones=require_all_stones,
            svg_out=svg_out,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            max_solutions=max_solutions,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search-modular-wrapped")
def search_modular_wrapped_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_width_u: int | None = typer.Option(None, "--min-width-u", min=1),
    min_height_u: int | None = typer.Option(None, "--min-height-u", min=1),
    max_solutions_per_suggestion: int = typer.Option(
        4, "--max-solutions-per-suggestion", min=1
    ),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    prioritize_pallet_ratio: bool = typer.Option(
        False, "--prioritize-pallet-ratio/--no-prioritize-pallet-ratio"
    ),
) -> None:
    result = search_wrapped_modular_patterns(
        SearchWrappedModularPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            min_width_u=min_width_u,
            min_height_u=min_height_u,
            max_solutions_per_suggestion=max_solutions_per_suggestion,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            prioritize_pallet_ratio=prioritize_pallet_ratio,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search-modular-cpsat")
def search_modular_cpsat_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_width_u: int | None = typer.Option(None, "--min-width-u", min=1),
    min_height_u: int | None = typer.Option(None, "--min-height-u", min=1),
    max_solutions_per_suggestion: int = typer.Option(
        4, "--max-solutions-per-suggestion", min=1
    ),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    prioritize_pallet_ratio: bool = typer.Option(
        False, "--prioritize-pallet-ratio/--no-prioritize-pallet-ratio"
    ),
) -> None:
    result = search_modular_patterns_cpsat(
        SearchModularPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            min_width_u=min_width_u,
            min_height_u=min_height_u,
            max_solutions_per_suggestion=max_solutions_per_suggestion,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            prioritize_pallet_ratio=prioritize_pallet_ratio,
        )
    )
    print(result.model_dump_json(indent=2))


@app.command("search-modular-wrapped-cpsat")
def search_modular_wrapped_cpsat_command(
    path: str,
    max_suggestions: int = typer.Option(12, "--max-suggestions", min=1),
    max_results: int = typer.Option(6, "--max-results", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    min_width_u: int | None = typer.Option(None, "--min-width-u", min=1),
    min_height_u: int | None = typer.Option(None, "--min-height-u", min=1),
    max_solutions_per_suggestion: int = typer.Option(
        4, "--max-solutions-per-suggestion", min=1
    ),
    svg_out_dir: str | None = typer.Option(None, "--svg-out-dir"),
    tiles_x: int = typer.Option(3, "--tiles-x", min=1),
    tiles_y: int = typer.Option(3, "--tiles-y", min=1),
    scale: int = typer.Option(60, "--scale", min=10),
    outline_stroke: int = typer.Option(5, "--outline-stroke", min=1),
    prioritize_pallet_ratio: bool = typer.Option(
        False, "--prioritize-pallet-ratio/--no-prioritize-pallet-ratio"
    ),
) -> None:
    result = search_wrapped_modular_patterns_cpsat(
        SearchWrappedModularPatternsOptions(
            product_path=path,
            max_suggestions=max_suggestions,
            max_results=max_results,
            require_all_stones=require_all_stones,
            min_width_u=min_width_u,
            min_height_u=min_height_u,
            max_solutions_per_suggestion=max_solutions_per_suggestion,
            svg_out_dir=svg_out_dir,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            scale=scale,
            outline_stroke=outline_stroke,
            prioritize_pallet_ratio=prioritize_pallet_ratio,
        )
    )
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    app()
