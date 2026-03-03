from __future__ import annotations

from paver_patterns.application.search_patterns import (
    search_coursed_patterns,
    search_modular_patterns,
)
from paver_patterns.application.types import (
    SearchCoursedPatternsOptions,
    SearchCoursedPatternsResponse,
    SearchModularPatternsOptions,
    SearchModularPatternsResponse,
)
from tests.helpers import (
    COURSED_FIXTURE,
    COURSED_SLUG,
    MODULAR_FIXTURE,
    MODULAR_SLUG,
)


def test_search_modular_patterns_returns_typed_response() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=6,
            max_results=3,
        )
    )

    assert isinstance(response, SearchModularPatternsResponse)
    assert response.slug == MODULAR_SLUG
    assert response.name
    assert response.module_mm > 0
    assert response.suggestions_considered >= 1
    assert response.solved_count >= 1
    assert len(response.results) >= 1
    assert len(response.results) <= 3


def test_search_modular_patterns_may_note_diversity_aware_selection() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=10,
            max_results=5,
        )
    )

    assert any(
        "results are ranked across successfully solved suggested dimensions" in note
        for note in response.notes
    )


def test_search_modular_patterns_result_matches_suggestion() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=6,
            max_results=3,
        )
    )

    for item in response.results:
        assert item.result.slug == MODULAR_SLUG
        assert item.result.board_width_u == item.suggestion.width_u
        assert item.result.board_height_u == item.suggestion.height_u
        assert item.score.kind == "modular"


def test_search_coursed_patterns_returns_typed_response() -> None:
    response = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=6,
            max_results=3,
        )
    )

    assert isinstance(response, SearchCoursedPatternsResponse)
    assert response.slug == COURSED_SLUG
    assert response.name
    assert response.course_height_mm > 0
    assert response.suggestions_considered >= 1
    assert response.solved_count >= 1
    assert len(response.results) >= 1
    assert len(response.results) <= 3


def test_search_coursed_patterns_may_note_diversity_aware_selection() -> None:
    response = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=10,
            max_results=5,
        )
    )

    assert any(
        "results are ranked across successfully solved suggested dimensions" in note
        for note in response.notes
    )


def test_search_coursed_patterns_result_matches_suggestion() -> None:
    response = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=6,
            max_results=3,
        )
    )

    for item in response.results:
        assert item.result.slug == COURSED_SLUG
        assert item.result.row_length_mm == item.suggestion.row_length_mm
        assert item.result.row_count == item.suggestion.row_count
        assert item.score.kind == "coursed"


def test_search_modular_patterns_results_are_unique_by_signature() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=10,
            max_results=10,
        )
    )

    signatures = [
        tuple(
            sorted(
                (
                    placement.stone_key,
                    placement.x_u,
                    placement.y_u,
                    placement.width_u,
                    placement.height_u,
                    placement.rotated,
                )
                for placement in item.result.placements
            )
        )
        for item in response.results
    ]

    assert len(signatures) == len(set(signatures))


def test_search_coursed_patterns_results_are_unique_by_signature() -> None:
    response = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=10,
            max_results=10,
        )
    )

    signatures = [
        tuple(
            tuple(
                (placement.stone_key, placement.length_mm)
                for placement in super_row.row.placements
            )
            for super_row in item.result.rows
        )
        for item in response.results
    ]

    assert len(signatures) == len(set(signatures))


def test_search_modular_patterns_respects_max_results_after_diverse_selection() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=10,
            max_results=2,
        )
    )

    assert len(response.results) <= 2


def test_search_coursed_patterns_respects_max_results_after_diverse_selection() -> None:
    response = search_coursed_patterns(
        SearchCoursedPatternsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=10,
            max_results=2,
        )
    )

    assert len(response.results) <= 2


def test_search_modular_patterns_can_use_multiple_solutions_per_suggestion() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=4,
            max_results=10,
            max_solutions_per_suggestion=4,
        )
    )

    assert response.suggestions_considered >= 1
    assert response.solved_count >= 1
    assert len(response.results) >= 1


def test_search_modular_patterns_respects_max_results_with_multi_solution_search() -> None:
    response = search_modular_patterns(
        SearchModularPatternsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=6,
            max_results=3,
            max_solutions_per_suggestion=4,
        )
    )

    assert len(response.results) <= 3
