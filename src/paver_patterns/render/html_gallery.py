from __future__ import annotations

from pathlib import Path

from paver_patterns.application.types import (
    CoursedSearchHit,
    ModularSearchHit,
    WrappedModularSearchHit,
)
from paver_patterns.scoring.pattern_score import PatternScore


def _score_color(value: float) -> str:
    if value >= 70:
        return "#16a34a"
    if value >= 40:
        return "#d97706"
    return "#dc2626"


def _bar(value: float) -> str:
    pct = min(100, max(0, value))
    color = _score_color(value)
    return (
        f'<div style="background:#e5e7eb;border-radius:3px;height:5px;flex:1">'
        f'<div style="background:{color};border-radius:3px;height:5px;width:{pct:.0f}%"></div>'
        f'</div>'
    )


def _score_row(label: str, value: float) -> str:
    return (
        f'<tr>'
        f'<td style="color:#6b7280;font-size:11px;padding:2px 8px 2px 0;white-space:nowrap">{label}</td>'
        f'<td style="font-size:11px;font-weight:600;color:{_score_color(value)};text-align:right;padding:2px 6px 2px 0;width:32px">{value:.1f}</td>'
        f'<td style="padding:2px 0;width:60px"><div style="display:flex;align-items:center">{_bar(value)}</div></td>'
        f'</tr>'
    )


def _card(rank: int, svg_filename: str | None, dims: str, score: PatternScore) -> str:
    if svg_filename:
        preview = (
            f'<img src="{svg_filename}" alt="Pattern {rank}" '
            f'style="width:100%;height:auto;display:block;margin-bottom:10px;border-radius:4px"/>'
        )
    else:
        preview = (
            '<div style="height:100px;background:#f3f4f6;display:flex;align-items:center;'
            'justify-content:center;color:#9ca3af;font-size:12px;margin-bottom:10px;border-radius:4px">'
            'no preview</div>'
        )

    rows = _score_row("Seam", score.seam_score)
    if score.balance_score is not None:
        rows += _score_row("Balance", score.balance_score)
    if score.structure_score is not None:
        rows += _score_row("Structure", score.structure_score)
    rows += _score_row("Diversity", score.diversity_score)
    rows += _score_row("Size", score.size_score)
    if score.pallet_score is not None:
        rows += _score_row("Pallet", score.pallet_score)

    return (
        f'<div style="background:#fff;border-radius:10px;padding:16px;'
        f'box-shadow:0 1px 3px rgba(0,0,0,.12);width:300px">'
        f'<div style="display:flex;align-items:baseline;gap:8px;margin-bottom:8px">'
        f'<span style="font-size:12px;color:#9ca3af;font-weight:500">#{rank}</span>'
        f'<span style="font-size:22px;font-weight:700;color:#1d4ed8;line-height:1">'
        f'{score.composite_score:.1f}</span>'
        f'<span style="font-size:11px;color:#6b7280">{dims}</span>'
        f'</div>'
        f'{preview}'
        f'<table style="width:100%;border-collapse:collapse">{rows}</table>'
        f'</div>'
    )


def _render_gallery(
    cards: list[tuple[int, str | None, str, PatternScore]],
    title: str,
    path: Path,
) -> Path:
    body = "\n".join(
        _card(rank, svg_file, dims, score)
        for rank, svg_file, dims, score in cards
    )
    html = (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head><meta charset="utf-8">'
        f'<title>{title}</title>'
        '</head>\n'
        '<body style="font-family:system-ui,Arial,sans-serif;background:#f1f5f9;'
        'padding:24px;margin:0;min-height:100vh">\n'
        f'<h1 style="font-size:18px;font-weight:700;color:#0f172a;margin:0 0 20px">'
        f'{title}</h1>\n'
        f'<div style="display:flex;flex-wrap:wrap;gap:20px;align-items:flex-start">'
        f'{body}</div>\n'
        '</body>\n'
        '</html>'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


def write_modular_gallery(
    hits: list[ModularSearchHit],
    path: str | Path,
    *,
    title: str = "Modular Patterns",
) -> Path:
    cards = [
        (
            i,
            Path(hit.svg_out).name if hit.svg_out else None,
            f"{hit.suggestion.board_width_mm}×{hit.suggestion.board_height_mm} mm",
            hit.score,
        )
        for i, hit in enumerate(hits, 1)
    ]
    return _render_gallery(cards, title, Path(path))


def write_wrapped_modular_gallery(
    hits: list[WrappedModularSearchHit],
    path: str | Path,
    *,
    title: str = "Wrapped Modular Patterns",
) -> Path:
    cards = [
        (
            i,
            Path(hit.svg_out).name if hit.svg_out else None,
            f"{hit.suggestion.board_width_mm}×{hit.suggestion.board_height_mm} mm",
            hit.score,
        )
        for i, hit in enumerate(hits, 1)
    ]
    return _render_gallery(cards, title, Path(path))


def write_coursed_gallery(
    hits: list[CoursedSearchHit],
    path: str | Path,
    *,
    title: str = "Coursed Patterns",
) -> Path:
    cards = [
        (
            i,
            Path(hit.svg_out).name if hit.svg_out else None,
            f"{hit.result.row_length_mm}×{hit.result.total_height_mm} mm · {hit.result.row_count} rows",
            hit.score,
        )
        for i, hit in enumerate(hits, 1)
    ]
    return _render_gallery(cards, title, Path(path))
