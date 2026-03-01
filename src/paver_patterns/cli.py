from __future__ import annotations

import typer

from paver_patterns.application.generate_patterns import (
    generate_coursed_rows,
    generate_coursed_supertile,
    generate_modular_patterns,
)
from paver_patterns.application.inspect_product import inspect_product
from paver_patterns.application.types import (
    SolveCoursedOptions,
    SolveCoursedRowOptions,
    SolveModularOptions,
)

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
