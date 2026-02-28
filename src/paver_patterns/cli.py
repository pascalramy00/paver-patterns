from __future__ import annotations

import json
from pathlib import Path

import typer

from paver_patterns.catalog.loader import load_product_set
from paver_patterns.domain.analysis import analyze_product
from paver_patterns.engines.modular.solver import (
    solve_modular_rectangle,
    solve_modular_rectangles,
)
from paver_patterns.engines.coursed.solver import (
    solve_coursed_row,
    solve_coursed_rows,
    solve_coursed_supertile,
)

from paver_patterns.render.svg import write_coursed_svg, write_modular_svg

from paver_patterns.scoring.pattern_score import (
    score_coursed_supertile,
    score_modular_solution,
)

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Paver pattern tools."""
    return None


@app.command("inspect")
def inspect_command(path: str) -> None:
    product = load_product_set(path)
    analysis = analyze_product(product)

    print(
        json.dumps(
            {
                "slug": product.slug,
                "name": product.name,
                "engine": analysis.engine.value,
                "common_course_mm": analysis.common_course_mm,
                "module_mm": analysis.module_mm,
                "notes": analysis.notes,
            },
            indent=2,
        )
    )


@app.command("solve-modular")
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
    product = load_product_set(path)

    if max_solutions == 1:
        solution = solve_modular_rectangle(
            product=product,
            width_u=width_u,
            height_u=height_u,
            require_all_stones=require_all_stones,
        )
        payload = solution.model_dump()
        payload["score"] = score_modular_solution(
            product, solution).model_dump()

        if svg_out is not None:
            written = write_modular_svg(
                solution,
                Path(svg_out),
                scale=scale,
                tiles_x=tiles_x,
                tiles_y=tiles_y,
                outline_stroke=outline_stroke,
            )
            payload["svg_out"] = str(written)

        print(json.dumps(payload, indent=2))
        return

    batch = solve_modular_rectangles(
        product=product,
        width_u=width_u,
        height_u=height_u,
        require_all_stones=require_all_stones,
        max_solutions=max_solutions,
    )

    ranked_pairs = [
        (solution, score_modular_solution(product, solution))
        for solution in batch.solutions
    ]
    ranked_pairs.sort(key=lambda pair: pair[1].composite_score, reverse=True)

    payload = batch.model_dump()
    payload["solutions"] = [
        {
            **solution.model_dump(),
            "score": score.model_dump(),
        }
        for solution, score in ranked_pairs
    ]

    if svg_out is not None:
        base = Path(svg_out)
        written_paths: list[str] = []

        for index, (solution, _) in enumerate(ranked_pairs, start=1):
            numbered = base.with_name(
                f"{base.stem}_{index:02d}{base.suffix or '.svg'}")
            written = write_modular_svg(
                solution,
                numbered,
                scale=scale,
                tiles_x=tiles_x,
                tiles_y=tiles_y,
                outline_stroke=outline_stroke,
            )
            written_paths.append(str(written))

        payload["svg_out"] = written_paths

    print(json.dumps(payload, indent=2))


@app.command("solve-coursed-row")
def solve_coursed_row_command(
    path: str,
    row_length_mm: int = typer.Option(..., "--row-length-mm", min=1),
    require_all_stones: bool = typer.Option(
        True, "--require-all-stones/--no-require-all-stones"
    ),
    max_solutions: int = typer.Option(1, "--max-solutions", min=1),
) -> None:
    product = load_product_set(path)

    if max_solutions == 1:
        solution = solve_coursed_row(
            product=product,
            row_length_mm=row_length_mm,
            require_all_stones=require_all_stones,
        )
        print(solution.model_dump_json(indent=2))
        return

    batch = solve_coursed_rows(
        product=product,
        row_length_mm=row_length_mm,
        require_all_stones=require_all_stones,
        max_solutions=max_solutions,
    )
    print(batch.model_dump_json(indent=2))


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
    product = load_product_set(path)
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=row_length_mm,
        row_count=row_count,
        require_all_stones=require_all_stones,
        max_row_solutions=max_row_solutions,
    )

    payload = solution.model_dump()
    payload["score"] = score_coursed_supertile(product, solution).model_dump()

    if svg_out is not None:
        written = write_coursed_svg(
            solution,
            Path(svg_out),
            scale=scale,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            outline_stroke=outline_stroke,
        )
        payload["svg_out"] = str(written)

    print(json.dumps(payload, indent=2))
