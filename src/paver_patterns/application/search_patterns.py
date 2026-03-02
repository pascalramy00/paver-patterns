from __future__ import annotations

from paver_patterns.application.suggest_dimensions import (
    suggest_coursed_dimensions,
    suggest_modular_dimensions,
)
from paver_patterns.application.types import (
    CoursedSearchHit,
    SearchCoursedPatternsOptions,
    SearchCoursedPatternsResponse,
    SearchModularPatternsOptions,
    SearchModularPatternsResponse,
    ModularSearchHit,
    SuggestCoursedDimensionsOptions,
    SuggestModularDimensionsOptions,
    ModularSolveResult,
    CoursedSupertileSolution
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.coursed.solver import solve_coursed_supertile
from paver_patterns.engines.modular.solver import solve_modular_rectangle
from paver_patterns.scoring.pattern_score import (
    score_coursed_supertile,
    score_modular_solution,
)

# TODO Improvements
# allow multiple solutions per suggested dimension
# then start shaping toward periodic/sheared search later


def _modular_result_signature(result: ModularSolveResult) -> tuple:
    return tuple(
        sorted(
            (
                placement.stone_key,
                placement.x_u,
                placement.y_u,
                placement.width_u,
                placement.height_u,
                placement.rotated,
            )
            for placement in result.placements
        )
    )


def _coursed_result_signature(result: CoursedSupertileSolution) -> tuple:
    return tuple(
        tuple(
            (placement.stone_key, placement.length_mm)
            for placement in super_row.row.placements
        )
        for super_row in result.rows
    )


def search_modular_patterns(
    options: SearchModularPatternsOptions,
) -> SearchModularPatternsResponse:
    product = load_product_set(options.product_path)

    suggested = suggest_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=options.product_path,
            max_suggestions=options.max_suggestions,
            require_all_stones=options.require_all_stones,
            min_width_u=options.min_width_u,
            min_height_u=options.min_height_u,
        )
    )

    raw_hits: list[ModularSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            result = solve_modular_rectangle(
                product=product,
                width_u=suggestion.width_u,
                height_u=suggestion.height_u,
                require_all_stones=options.require_all_stones,
            )
        except ValueError:
            continue

        score = score_modular_solution(product, result)
        raw_hits.append(
            ModularSearchHit(
                suggestion=suggestion,
                result=result,
                score=score,
            )
        )

    raw_hits.sort(
        key=lambda item: (
            -item.score.composite_score,
            -item.suggestion.score,
            item.result.board_width_u * item.result.board_height_u,
            abs(item.result.board_width_u - item.result.board_height_u),
        )
    )

    seen_signatures: set[tuple] = set()
    deduped_hits: list[ModularSearchHit] = []

    for item in raw_hits:
        signature = _modular_result_signature(item.result)
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)
        deduped_hits.append(item)

    duplicate_count = len(raw_hits) - len(deduped_hits)

    notes = list(suggested.notes)
    notes.append(
        "results are ranked across successfully solved suggested dimensions")
    if duplicate_count > 0:
        notes.append(f"{duplicate_count} duplicate modular result(s) removed")

    return SearchModularPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        module_mm=suggested.module_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=deduped_hits[: options.max_results],
        notes=notes,
    )


def search_coursed_patterns(
    options: SearchCoursedPatternsOptions,
) -> SearchCoursedPatternsResponse:
    product = load_product_set(options.product_path)

    suggested = suggest_coursed_dimensions(
        SuggestCoursedDimensionsOptions(
            product_path=options.product_path,
            max_suggestions=options.max_suggestions,
            require_all_stones=options.require_all_stones,
            min_row_count=options.min_row_count,
            max_row_count=options.max_row_count,
        )
    )

    raw_hits: list[CoursedSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            result = solve_coursed_supertile(
                product=product,
                row_length_mm=suggestion.row_length_mm,
                row_count=suggestion.row_count,
                require_all_stones=options.require_all_stones,
                max_row_solutions=options.max_row_solutions,
            )
        except ValueError:
            continue

        score = score_coursed_supertile(product, result)
        raw_hits.append(
            CoursedSearchHit(
                suggestion=suggestion,
                result=result,
                score=score,
            )
        )

    raw_hits.sort(
        key=lambda item: (
            -item.score.composite_score,
            -item.suggestion.score,
            item.result.row_length_mm * item.result.total_height_mm,
            item.result.row_length_mm,
            item.result.row_count,
        )
    )

    seen_signatures: set[tuple] = set()
    deduped_hits: list[CoursedSearchHit] = []

    for item in raw_hits:
        signature = _coursed_result_signature(item.result)
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)
        deduped_hits.append(item)

    duplicate_count = len(raw_hits) - len(deduped_hits)

    notes = list(suggested.notes)
    notes.append(
        "results are ranked across successfully solved suggested dimensions")
    if duplicate_count > 0:
        notes.append(f"{duplicate_count} duplicate coursed result(s) removed")

    return SearchCoursedPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        course_height_mm=suggested.course_height_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=deduped_hits[: options.max_results],
        notes=notes,
    )
