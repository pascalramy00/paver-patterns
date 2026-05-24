from __future__ import annotations

from pathlib import Path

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
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.coursed.solver import (
    CoursedSupertileSolution,
    solve_coursed_supertile,
)
from paver_patterns.engines.modular.solver import (
    ModularSolveResult,
    solve_modular_rectangles,
)
from paver_patterns.engines.modular.solver_cpsat import solve_modular_rectangles_cpsat
from paver_patterns.scoring.pattern_score import (
    score_coursed_supertile,
    score_modular_solution,
)
from paver_patterns.scoring.pallet_alignment import usage_counts_match_pallet_ratio
from paver_patterns.render.svg import write_coursed_svg, write_modular_svg
from paver_patterns.render.html_gallery import write_modular_gallery, write_coursed_gallery

# TODO Improvements
# allow multiple solutions per suggested dimension
# maybe expose search flows via CLI later if useful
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


def _modular_similarity(a: ModularSearchHit, b: ModularSearchHit) -> float:
    score = 0.0

    if (
        a.result.board_width_u == b.result.board_width_u
        and a.result.board_height_u == b.result.board_height_u
    ):
        score += 0.35

    a_usage = set((k, v) for k, v in a.result.usage_counts.items() if v > 0)
    b_usage = set((k, v) for k, v in b.result.usage_counts.items() if v > 0)
    usage_union = len(a_usage | b_usage)
    if usage_union > 0:
        score += 0.25 * (len(a_usage & b_usage) / usage_union)

    a_sig = set(_modular_result_signature(a.result))
    b_sig = set(_modular_result_signature(b.result))
    placement_union = len(a_sig | b_sig)
    if placement_union > 0:
        score += 0.40 * (len(a_sig & b_sig) / placement_union)

    return min(1.0, score)


def _coursed_similarity(a: CoursedSearchHit, b: CoursedSearchHit) -> float:
    score = 0.0

    if a.result.row_count == b.result.row_count:
        score += 0.20

    if a.result.row_length_mm == b.result.row_length_mm:
        score += 0.20

    a_row_sig = _coursed_result_signature(a.result)
    b_row_sig = _coursed_result_signature(b.result)
    row_union = len(set(a_row_sig) | set(b_row_sig))
    if row_union > 0:
        score += 0.35 * (len(set(a_row_sig) & set(b_row_sig)) / row_union)

    a_joint_sig = {
        tuple(row.internal_joint_positions_mm) for row in a.result.rows
    }
    b_joint_sig = {
        tuple(row.internal_joint_positions_mm) for row in b.result.rows
    }
    joint_union = len(a_joint_sig | b_joint_sig)
    if joint_union > 0:
        score += 0.25 * (len(a_joint_sig & b_joint_sig) / joint_union)

    return min(1.0, score)


def _select_diverse_modular_hits(
    hits: list[ModularSearchHit],
    max_results: int,
) -> tuple[list[ModularSearchHit], int]:
    if max_results <= 0 or not hits:
        return [], 0

    remaining = list(hits)
    selected: list[ModularSearchHit] = []
    penalty_count = 0

    while remaining and len(selected) < max_results:
        best_index = 0
        best_adjusted_score: float | None = None

        for index, candidate in enumerate(remaining):
            base_score = candidate.score.composite_score
            if not selected:
                adjusted_score = base_score
            else:
                max_similarity = max(
                    _modular_similarity(candidate, chosen)
                    for chosen in selected
                )
                penalty = 18.0 * max_similarity
                adjusted_score = base_score - penalty
                if penalty >= 1.0:
                    penalty_count += 1

            if best_adjusted_score is None or adjusted_score > best_adjusted_score:
                best_adjusted_score = adjusted_score
                best_index = index

        selected.append(remaining.pop(best_index))

    return selected, penalty_count


def _select_diverse_coursed_hits(
    hits: list[CoursedSearchHit],
    max_results: int,
) -> tuple[list[CoursedSearchHit], int]:
    if max_results <= 0 or not hits:
        return [], 0

    remaining = list(hits)
    selected: list[CoursedSearchHit] = []
    penalty_count = 0

    while remaining and len(selected) < max_results:
        best_index = 0
        best_adjusted_score: float | None = None

        for index, candidate in enumerate(remaining):
            base_score = candidate.score.composite_score
            if not selected:
                adjusted_score = base_score
            else:
                max_similarity = max(
                    _coursed_similarity(candidate, chosen)
                    for chosen in selected
                )
                penalty = 18.0 * max_similarity
                adjusted_score = base_score - penalty
                if penalty >= 1.0:
                    penalty_count += 1

            if best_adjusted_score is None or adjusted_score > best_adjusted_score:
                best_adjusted_score = adjusted_score
                best_index = index

        selected.append(remaining.pop(best_index))

    return selected, penalty_count


def _safe_score_text(score: float) -> str:
    return f"{score:.3f}".replace(".", "-")


def _write_coursed_search_svgs(
    hits: list[CoursedSearchHit],
    *,
    svg_out_dir: str,
    tiles_x: int,
    tiles_y: int,
    scale: float,
    outline_stroke: int,
) -> None:
    out_dir = Path(svg_out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for index, hit in enumerate(hits, start=1):
        filename = (
            f"{index:02d}"
            f"_{hit.result.row_length_mm}x{hit.result.total_height_mm}mm"
            f"_{hit.result.row_count}rows"
            f"_score-{_safe_score_text(hit.score.composite_score)}.svg"
        )
        out_path = out_dir / filename
        written = write_coursed_svg(
            hit.result,
            out_path,
            scale=scale,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            outline_stroke=outline_stroke,
        )
        hit.svg_out = str(written)


def _write_modular_search_svgs(
    hits: list[ModularSearchHit],
    *,
    svg_out_dir: str,
    tiles_x: int,
    tiles_y: int,
    scale: int,
    outline_stroke: int,
) -> None:
    out_dir = Path(svg_out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for index, hit in enumerate(hits, start=1):
        filename = (
            f"{index:02d}"
            f"_{hit.result.board_width_u}x{hit.result.board_height_u}"
            f"_score-{_safe_score_text(hit.score.composite_score)}.svg"
        )
        out_path = out_dir / filename
        written = write_modular_svg(
            hit.result,
            out_path,
            scale=scale,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            outline_stroke=outline_stroke,
        )
        hit.svg_out = str(written)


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
            prioritize_pallet_ratio=options.prioritize_pallet_ratio,
        )
    )

    raw_hits: list[ModularSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            batch = solve_modular_rectangles(
                product=product,
                width_u=suggestion.width_u,
                height_u=suggestion.height_u,
                require_all_stones=options.require_all_stones,
                max_solutions=options.max_solutions_per_suggestion,
            )
        except ValueError:
            continue

        for result in batch.solutions:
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

    pallet_mismatch_count = 0
    if options.prioritize_pallet_ratio:
        filtered_hits: list[ModularSearchHit] = []
        for item in deduped_hits:
            if usage_counts_match_pallet_ratio(product, item.result.usage_counts):
                filtered_hits.append(item)
            else:
                pallet_mismatch_count += 1
        deduped_hits = filtered_hits

    duplicate_count = len(raw_hits) - len(deduped_hits)
    diverse_hits, diversity_penalty_count = _select_diverse_modular_hits(
        deduped_hits,
        options.max_results,
    )

    gallery_out: str | None = None
    if options.svg_out_dir is not None:
        _write_modular_search_svgs(
            diverse_hits,
            svg_out_dir=options.svg_out_dir,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            scale=options.scale,
            outline_stroke=options.outline_stroke,
        )
        gallery_path = write_modular_gallery(
            diverse_hits,
            Path(options.svg_out_dir) / "index.html",
            title=suggested.name,
        )
        gallery_out = str(gallery_path)

    notes = list(suggested.notes)
    notes.append(
        "results are ranked across successfully solved suggested dimensions and multiple solution candidates")
    if duplicate_count > 0:
        notes.append(f"{duplicate_count} duplicate modular result(s) removed")
    if options.prioritize_pallet_ratio and pallet_mismatch_count > 0:
        notes.append(
            f"pallet ratio matching enabled: {pallet_mismatch_count} pattern(s) rejected for not matching pallet ratio")
    if diversity_penalty_count > 0:
        notes.append(
            "diversity-aware selection applied to avoid overly similar modular results")
    if options.svg_out_dir is not None:
        notes.append(
            "svg previews were exported for returned modular search results")

    return SearchModularPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        module_mm=suggested.module_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=diverse_hits,
        gallery_out=gallery_out,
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
    diverse_hits, diversity_penalty_count = _select_diverse_coursed_hits(
        deduped_hits,
        options.max_results,
    )

    gallery_out: str | None = None
    if options.svg_out_dir is not None:
        _write_coursed_search_svgs(
            diverse_hits,
            svg_out_dir=options.svg_out_dir,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            scale=options.scale,
            outline_stroke=options.outline_stroke,
        )
        gallery_path = write_coursed_gallery(
            diverse_hits,
            Path(options.svg_out_dir) / "index.html",
            title=suggested.name,
        )
        gallery_out = str(gallery_path)

    notes = list(suggested.notes)
    notes.append(
        "results are ranked across successfully solved suggested dimensions")
    if duplicate_count > 0:
        notes.append(f"{duplicate_count} duplicate coursed result(s) removed")
    if diversity_penalty_count > 0:
        notes.append(
            "diversity-aware selection applied to avoid overly similar coursed results")
    if options.svg_out_dir is not None:
        notes.append(
            "svg previews were exported for returned coursed search results")

    return SearchCoursedPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        course_height_mm=suggested.course_height_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=diverse_hits,
        gallery_out=gallery_out,
        notes=notes,
    )


def search_modular_patterns_cpsat(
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
            prioritize_pallet_ratio=options.prioritize_pallet_ratio,
        )
    )

    raw_hits: list[ModularSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            batch = solve_modular_rectangles_cpsat(
                product=product,
                width_u=suggestion.width_u,
                height_u=suggestion.height_u,
                require_all_stones=options.require_all_stones,
                max_solutions=options.max_solutions_per_suggestion,
            )
        except ValueError:
            continue

        for result in batch.solutions:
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

    pallet_mismatch_count = 0
    if options.prioritize_pallet_ratio:
        filtered_hits: list[ModularSearchHit] = []
        for item in deduped_hits:
            if usage_counts_match_pallet_ratio(product, item.result.usage_counts):
                filtered_hits.append(item)
            else:
                pallet_mismatch_count += 1
        deduped_hits = filtered_hits

    duplicate_count = len(raw_hits) - len(deduped_hits)
    diverse_hits, diversity_penalty_count = _select_diverse_modular_hits(
        deduped_hits,
        options.max_results,
    )

    gallery_out: str | None = None
    if options.svg_out_dir is not None:
        _write_modular_search_svgs(
            diverse_hits,
            svg_out_dir=options.svg_out_dir,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            scale=options.scale,
            outline_stroke=options.outline_stroke,
        )
        gallery_path = write_modular_gallery(
            diverse_hits,
            Path(options.svg_out_dir) / "index.html",
            title=suggested.name,
        )
        gallery_out = str(gallery_path)

    notes = list(suggested.notes)
    notes.append(
        "results are ranked across successfully solved suggested dimensions and multiple solution candidates (cpsat solver)")
    if duplicate_count > 0:
        notes.append(f"{duplicate_count} duplicate modular result(s) removed")
    if options.prioritize_pallet_ratio and pallet_mismatch_count > 0:
        notes.append(
            f"pallet ratio matching enabled: {pallet_mismatch_count} pattern(s) rejected for not matching pallet ratio")
    if diversity_penalty_count > 0:
        notes.append(
            "diversity-aware selection applied to avoid overly similar modular results")
    if options.svg_out_dir is not None:
        notes.append(
            "svg previews were exported for returned modular search results")

    return SearchModularPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        module_mm=suggested.module_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=diverse_hits,
        gallery_out=gallery_out,
        notes=notes,
    )
