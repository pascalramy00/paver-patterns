from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult, WrappedModularPlacement
from paver_patterns.application.search_wrapped_patterns import _wrapped_result_signature
from pathlib import Path

from paver_patterns.application.search_wrapped_patterns import (
    search_wrapped_modular_patterns,
)
from paver_patterns.application.types import SearchWrappedModularPatternsOptions

FIXTURES = Path("src/paver_patterns/catalog/fixtures")
MODULAR_FIXTURE = FIXTURES / "modular_demo_01.json"


def test_search_wrapped_modular_patterns_returns_results() -> None:
    response = search_wrapped_modular_patterns(
        SearchWrappedModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=8,
            max_results=5,
            max_solutions_per_suggestion=3,
        )
    )

    assert response.slug == "modular-demo-01"
    assert response.module_mm == 165
    assert response.suggestions_considered > 0
    assert response.solved_count > 0
    assert len(response.results) > 0


def test_search_wrapped_modular_patterns_can_export_svgs(tmp_path: Path) -> None:
    out_dir = tmp_path / "wrapped_search"

    response = search_wrapped_modular_patterns(
        SearchWrappedModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=6,
            max_results=3,
            max_solutions_per_suggestion=2,
            svg_out_dir=str(out_dir),
        )
    )

    assert len(response.results) > 0
    assert all(item.svg_out is not None for item in response.results)
    assert all(item.svg_out is not None for item in response.results)
    assert all(Path(item.svg_out).exists()
               for item in response.results if item.svg_out is not None)


def test_wrapped_result_signature_is_translation_invariant() -> None:
    a = WrappedModularSolveResult(
        slug="x",
        name="x",
        module_mm=100,
        board_width_u=4,
        board_height_u=4,
        board_width_mm=400,
        board_height_mm=400,
        usage_counts={"a": 1, "b": 1},
        placements=[
            WrappedModularPlacement(
                stone_key="a",
                x_u=0,
                y_u=0,
                width_u=2,
                height_u=2,
                rotated=False,
                wraps_x=False,
                wraps_y=False,
            ),
            WrappedModularPlacement(
                stone_key="b",
                x_u=2,
                y_u=0,
                width_u=2,
                height_u=4,
                rotated=False,
                wraps_x=False,
                wraps_y=False,
            ),
        ],
    )

    b = WrappedModularSolveResult(
        slug="x",
        name="x",
        module_mm=100,
        board_width_u=4,
        board_height_u=4,
        board_width_mm=400,
        board_height_mm=400,
        usage_counts={"a": 1, "b": 1},
        placements=[
            WrappedModularPlacement(
                stone_key="a",
                x_u=1,
                y_u=1,
                width_u=2,
                height_u=2,
                rotated=False,
                wraps_x=False,
                wraps_y=False,
            ),
            WrappedModularPlacement(
                stone_key="b",
                x_u=3,
                y_u=1,
                width_u=2,
                height_u=4,
                rotated=False,
                wraps_x=True,
                wraps_y=True,
            ),
        ],
    )

    assert _wrapped_result_signature(a) == _wrapped_result_signature(b)
