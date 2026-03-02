from __future__ import annotations

from paver_patterns.application.suggest_dimensions import (
    suggest_coursed_dimensions,
    suggest_modular_dimensions,
)
from paver_patterns.application.types import (
    SuggestCoursedDimensionsOptions,
    SuggestCoursedDimensionsResponse,
    SuggestModularDimensionsOptions,
    SuggestModularDimensionsResponse,
)
from paver_patterns.domain.coursed_analysis import analyze_coursed_product
from paver_patterns.domain.modular_analysis import analyze_modular_product
from paver_patterns.catalog.loader import load_product_set
from tests.helpers import (
    MODULAR_FIXTURE,
    COURSED_FIXTURE,
    MODULAR_SLUG,
    COURSED_SLUG,
)


def test_suggest_modular_dimensions_returns_typed_response() -> None:
    response = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=5,
        )
    )

    assert isinstance(response, SuggestModularDimensionsResponse)
    assert response.slug == MODULAR_SLUG
    assert response.name
    assert response.module_mm > 0
    assert len(response.suggestions) > 0
    assert len(response.suggestions) <= 5
    assert isinstance(response.notes, list)


def test_suggest_modular_dimensions_respects_analysis_bounds() -> None:
    product = load_product_set(str(MODULAR_FIXTURE))
    analysis = analyze_modular_product(product)

    response = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=10,
        )
    )

    for suggestion in response.suggestions:
        assert suggestion.width_u >= 1
        assert suggestion.height_u >= 1
        assert suggestion.width_u <= analysis.preferred_repeat_max_width_u
        assert suggestion.height_u <= analysis.preferred_repeat_max_height_u
        assert suggestion.board_width_mm == suggestion.width_u * analysis.module_mm
        assert suggestion.board_height_mm == suggestion.height_u * analysis.module_mm
        assert suggestion.area_u2 == suggestion.width_u * suggestion.height_u
        assert 0.0 <= suggestion.score <= 100.0


def test_suggest_modular_dimensions_sorted_by_score_desc() -> None:
    response = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=8,
        )
    )

    scores = [suggestion.score for suggestion in response.suggestions]
    assert scores == sorted(scores, reverse=True)


def test_suggest_modular_dimensions_respects_min_filters() -> None:
    response = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=str(MODULAR_FIXTURE),
            max_suggestions=8,
            min_width_u=6,
            min_height_u=2,
        )
    )

    assert len(response.suggestions) > 0
    for suggestion in response.suggestions:
        assert suggestion.width_u >= 6
        assert suggestion.height_u >= 2


def test_suggest_coursed_dimensions_returns_typed_response() -> None:
    response = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=6,
        )
    )

    assert isinstance(response, SuggestCoursedDimensionsResponse)
    assert response.slug == COURSED_SLUG
    assert response.name
    assert response.course_height_mm > 0
    assert len(response.suggestions) > 0
    assert len(response.suggestions) <= 6
    assert isinstance(response.notes, list)


def test_suggest_coursed_dimensions_respects_analysis_bounds() -> None:
    product = load_product_set(str(COURSED_FIXTURE))
    analysis = analyze_coursed_product(product)

    response = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=10,
        )
    )

    for suggestion in response.suggestions:
        assert suggestion.row_length_mm >= 1
        assert suggestion.row_length_mm <= analysis.preferred_repeat_max_width_mm
        assert suggestion.row_count >= 1
        assert suggestion.row_count <= analysis.preferred_repeat_max_rows
        assert suggestion.total_height_mm == (
            suggestion.row_count * analysis.course_height_mm
        )
        assert suggestion.area_mm2 == (
            suggestion.row_length_mm * suggestion.total_height_mm
        )
        assert 0.0 <= suggestion.score <= 100.0


def test_suggest_coursed_dimensions_sorted_by_score_desc() -> None:
    response = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=8,
        )
    )

    scores = [suggestion.score for suggestion in response.suggestions]
    assert scores == sorted(scores, reverse=True)


def test_suggest_coursed_dimensions_respects_row_count_filters() -> None:
    response = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=str(COURSED_FIXTURE),
            max_suggestions=8,
            min_row_count=3,
            max_row_count=4,
        )
    )

    assert len(response.suggestions) > 0
    for suggestion in response.suggestions:
        assert 3 <= suggestion.row_count <= 4
