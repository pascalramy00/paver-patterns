from __future__ import annotations

from pathlib import Path

from paver_patterns.application.generate_patterns import (
    generate_coursed_rows,
    generate_coursed_supertile,
    generate_modular_patterns,
)
from paver_patterns.application.types import (
    CoursedRowBatchResponse,
    CoursedRowResponse,
    CoursedSupertileResponse,
    ModularSolveBatchResponse,
    ModularSolveResponse,
    SolveCoursedOptions,
    SolveCoursedRowOptions,
    SolveModularOptions,
)
from tests.helpers import (
    MODULAR_FIXTURE,
    COURSED_FIXTURE,
    MODULAR_SLUG,
    COURSED_SLUG,
)


def test_generate_modular_patterns_single_solution_without_svg() -> None:
    response = generate_modular_patterns(
        SolveModularOptions(
            product_path=str(MODULAR_FIXTURE),
            width_u=6,
            height_u=2,
            max_solutions=1,
        )
    )

    assert isinstance(response, ModularSolveResponse)
    assert response.result.slug == MODULAR_SLUG
    assert response.result.board_width_u == 6
    assert response.result.board_height_u == 2
    assert len(response.result.placements) > 0
    assert response.result.usage_counts
    assert response.score.kind == "modular"
    assert response.svg_out is None


def test_generate_modular_patterns_multi_solution_ranked_with_svg(tmp_path: Path) -> None:
    svg_base = tmp_path / "modular.svg"

    response = generate_modular_patterns(
        SolveModularOptions(
            product_path=str(MODULAR_FIXTURE),
            width_u=6,
            height_u=2,
            max_solutions=3,
            svg_out=str(svg_base),
        )
    )

    assert isinstance(response, ModularSolveBatchResponse)
    assert response.batch.slug == MODULAR_SLUG
    assert response.batch.solution_count >= 1
    assert len(response.ranked_solutions) >= 1

    scores = [item.score.composite_score for item in response.ranked_solutions]
    assert scores == sorted(scores, reverse=True)

    assert response.svg_out is not None
    assert len(response.svg_out) == len(response.ranked_solutions)

    for path_str in response.svg_out:
        assert Path(path_str).exists()


def test_generate_coursed_rows_single_solution() -> None:
    response = generate_coursed_rows(
        SolveCoursedRowOptions(
            product_path=str(COURSED_FIXTURE),
            row_length_mm=892,
            max_solutions=1,
        )
    )

    assert isinstance(response, CoursedRowResponse)
    assert response.result.slug == COURSED_SLUG
    assert response.result.row_length_mm == 892
    assert len(response.result.placements) > 0
    assert response.result.usage_counts


def test_generate_coursed_rows_multi_solution() -> None:
    response = generate_coursed_rows(
        SolveCoursedRowOptions(
            product_path=str(COURSED_FIXTURE),
            row_length_mm=892,
            max_solutions=4,
        )
    )

    assert isinstance(response, CoursedRowBatchResponse)
    assert response.batch.slug == COURSED_SLUG
    assert response.batch.row_length_mm == 892
    assert response.batch.solution_count >= 1
    assert len(response.batch.solutions) >= 1


def test_generate_coursed_supertile_with_svg(tmp_path: Path) -> None:
    svg_path = tmp_path / "coursed.svg"

    response = generate_coursed_supertile(
        SolveCoursedOptions(
            product_path=str(COURSED_FIXTURE),
            row_length_mm=892,
            row_count=3,
            svg_out=str(svg_path),
        )
    )

    assert isinstance(response, CoursedSupertileResponse)
    assert response.result.slug == COURSED_SLUG
    assert response.result.row_length_mm == 892
    assert response.result.row_count == 3
    assert len(response.result.rows) == 3
    assert response.result.usage_counts
    assert response.score.kind == "coursed"
    assert response.svg_out == str(svg_path)
    assert svg_path.exists()
