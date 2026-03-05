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
