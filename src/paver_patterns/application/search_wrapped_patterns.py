from __future__ import annotations

from pathlib import Path

from paver_patterns.application.suggest_dimensions import (
    suggest_wrapped_modular_dimensions,
)
from paver_patterns.application.types import (
    SearchWrappedModularPatternsOptions,
    SearchWrappedModularPatternsResponse,
    SuggestModularDimensionsOptions,
    WrappedModularSearchHit,
)
from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver_wrapped import (
    WrappedModularSolveResult,
    solve_modular_tori,
)
from paver_patterns.render.svg import write_modular_wrapped_svg
from paver_patterns.render.html_gallery import write_wrapped_modular_gallery
from paver_patterns.scoring.pattern_score import score_wrapped_modular_solution
from paver_patterns.scoring.pallet_alignment import usage_counts_match_pallet_ratio
from paver_patterns.engines.modular.solver_wrapped_cpsat import solve_modular_tori_cpsat


def _shifted_wrapped_signature(
    result: WrappedModularSolveResult,
    shift_x: int,
    shift_y: int,
) -> tuple:
    return tuple(
        sorted(
            (
                placement.stone_key,
                (placement.x_u - shift_x) % result.board_width_u,
                (placement.y_u - shift_y) % result.board_height_u,
                placement.width_u,
                placement.height_u,
                placement.rotated,
            )
            for placement in result.placements
        )
    )


def _wrapped_result_signature(result: WrappedModularSolveResult) -> tuple:
    best: tuple | None = None

    for shift_y in range(result.board_height_u):
        for shift_x in range(result.board_width_u):
            candidate = _shifted_wrapped_signature(result, shift_x, shift_y)
            if best is None or candidate < best:
                best = candidate

    return best if best is not None else ()


def _wrapped_similarity(
    a: WrappedModularSearchHit,
    b: WrappedModularSearchHit,
) -> float:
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

    a_sig = set(_wrapped_result_signature(a.result))
    b_sig = set(_wrapped_result_signature(b.result))
    placement_union = len(a_sig | b_sig)
    if placement_union > 0:
        score += 0.40 * (len(a_sig & b_sig) / placement_union)

    return min(1.0, score)


def _select_diverse_wrapped_hits(
    hits: list[WrappedModularSearchHit],
    max_results: int,
) -> tuple[list[WrappedModularSearchHit], int]:
    if max_results <= 0 or not hits:
        return [], 0

    remaining = list(hits)
    selected: list[WrappedModularSearchHit] = []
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
                    _wrapped_similarity(candidate, chosen)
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


def _write_wrapped_search_svgs(
    hits: list[WrappedModularSearchHit],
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
        written = write_modular_wrapped_svg(
            hit.result,
            out_path,
            scale=scale,
            tiles_x=tiles_x,
            tiles_y=tiles_y,
            outline_stroke=outline_stroke,
        )
        hit.svg_out = str(written)


def search_wrapped_modular_patterns(
    options: SearchWrappedModularPatternsOptions,
) -> SearchWrappedModularPatternsResponse:
    product = load_product_set(options.product_path)

    suggested = suggest_wrapped_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=options.product_path,
            max_suggestions=options.max_suggestions,
            require_all_stones=options.require_all_stones,
            min_width_u=options.min_width_u,
            min_height_u=options.min_height_u,
            prioritize_pallet_ratio=options.prioritize_pallet_ratio,
        )
    )

    raw_hits: list[WrappedModularSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            batch = solve_modular_tori(
                product=product,
                width_u=suggestion.width_u,
                height_u=suggestion.height_u,
                require_all_stones=options.require_all_stones,
                max_solutions=options.max_solutions_per_suggestion,
            )
        except ValueError:
            continue

        for result in batch.solutions:
            score = score_wrapped_modular_solution(product, result)
            raw_hits.append(
                WrappedModularSearchHit(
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
    deduped_hits: list[WrappedModularSearchHit] = []

    for item in raw_hits:
        signature = _wrapped_result_signature(item.result)
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)
        deduped_hits.append(item)

    duplicate_count = len(raw_hits) - len(deduped_hits)

    pallet_mismatch_count = 0
    if options.prioritize_pallet_ratio:
        filtered_hits: list[WrappedModularSearchHit] = []
        for item in deduped_hits:
            if usage_counts_match_pallet_ratio(product, item.result.usage_counts):
                filtered_hits.append(item)
            else:
                pallet_mismatch_count += 1
        deduped_hits = filtered_hits

    diverse_hits, diversity_penalty_count = _select_diverse_wrapped_hits(
        deduped_hits,
        options.max_results,
    )

    gallery_out: str | None = None
    if options.svg_out_dir is not None:
        _write_wrapped_search_svgs(
            diverse_hits,
            svg_out_dir=options.svg_out_dir,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            scale=options.scale,
            outline_stroke=options.outline_stroke,
        )
        gallery_path = write_wrapped_modular_gallery(
            diverse_hits,
            Path(options.svg_out_dir) / "index.html",
            title=suggested.name,
        )
        gallery_out = str(gallery_path)

    notes = list(suggested.notes)
    notes.append(
        "wrapped results are ranked across successfully solved suggested dimensions and multiple solution candidates"
    )
    if duplicate_count > 0:
        notes.append(
            f"{duplicate_count} duplicate wrapped modular result(s) removed")
    if options.prioritize_pallet_ratio and pallet_mismatch_count > 0:
        notes.append(
            f"pallet ratio matching enabled: {pallet_mismatch_count} pattern(s) rejected for not matching pallet ratio")
    if diversity_penalty_count > 0:
        notes.append(
            "diversity-aware selection applied to avoid overly similar wrapped modular results"
        )
    if options.svg_out_dir is not None:
        notes.append(
            "svg previews were exported for returned wrapped modular results")

    return SearchWrappedModularPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        module_mm=suggested.module_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=diverse_hits,
        gallery_out=gallery_out,
        notes=notes,
    )


def search_wrapped_modular_patterns_cpsat(
    options: SearchWrappedModularPatternsOptions,
) -> SearchWrappedModularPatternsResponse:
    product = load_product_set(options.product_path)

    suggested = suggest_wrapped_modular_dimensions(
        SuggestModularDimensionsOptions(
            product_path=options.product_path,
            max_suggestions=options.max_suggestions,
            require_all_stones=options.require_all_stones,
            min_width_u=options.min_width_u,
            min_height_u=options.min_height_u,
            prioritize_pallet_ratio=options.prioritize_pallet_ratio,
        )
    )

    raw_hits: list[WrappedModularSearchHit] = []

    for suggestion in suggested.suggestions:
        try:
            batch = solve_modular_tori_cpsat(
                product=product,
                width_u=suggestion.width_u,
                height_u=suggestion.height_u,
                require_all_stones=options.require_all_stones,
                max_solutions=options.max_solutions_per_suggestion,
            )
        except ValueError:
            continue

        for result in batch.solutions:
            score = score_wrapped_modular_solution(product, result)
            raw_hits.append(
                WrappedModularSearchHit(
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
    deduped_hits: list[WrappedModularSearchHit] = []

    for item in raw_hits:
        signature = _wrapped_result_signature(item.result)
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)
        deduped_hits.append(item)

    pallet_mismatch_count = 0
    if options.prioritize_pallet_ratio:
        filtered_hits: list[WrappedModularSearchHit] = []
        for item in deduped_hits:
            if usage_counts_match_pallet_ratio(product, item.result.usage_counts):
                filtered_hits.append(item)
            else:
                pallet_mismatch_count += 1
        deduped_hits = filtered_hits

    duplicate_count = len(raw_hits) - len(deduped_hits)
    diverse_hits, diversity_penalty_count = _select_diverse_wrapped_hits(
        deduped_hits,
        options.max_results,
    )

    gallery_out: str | None = None
    if options.svg_out_dir is not None:
        _write_wrapped_search_svgs(
            diverse_hits,
            svg_out_dir=options.svg_out_dir,
            tiles_x=options.tiles_x,
            tiles_y=options.tiles_y,
            scale=options.scale,
            outline_stroke=options.outline_stroke,
        )
        gallery_path = write_wrapped_modular_gallery(
            diverse_hits,
            Path(options.svg_out_dir) / "index.html",
            title=suggested.name,
        )
        gallery_out = str(gallery_path)

    notes = list(suggested.notes)
    notes.append(
        "wrapped results are ranked across successfully solved suggested dimensions and multiple solution candidates (cpsat solver)"
    )
    if duplicate_count > 0:
        notes.append(
            f"{duplicate_count} duplicate wrapped modular result(s) removed")
    if options.prioritize_pallet_ratio and pallet_mismatch_count > 0:
        notes.append(
            f"pallet ratio matching enabled: {pallet_mismatch_count} pattern(s) rejected for not matching pallet ratio")
    if diversity_penalty_count > 0:
        notes.append(
            "diversity-aware selection applied to avoid overly similar wrapped modular results"
        )
    if options.svg_out_dir is not None:
        notes.append(
            "svg previews were exported for returned wrapped modular results")

    return SearchWrappedModularPatternsResponse(
        slug=suggested.slug,
        name=suggested.name,
        module_mm=suggested.module_mm,
        suggestions_considered=len(suggested.suggestions),
        solved_count=len(deduped_hits),
        results=diverse_hits,
        gallery_out=gallery_out,
        notes=notes,
    )
