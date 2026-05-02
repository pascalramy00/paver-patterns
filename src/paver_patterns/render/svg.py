from __future__ import annotations

from pathlib import Path

from paver_patterns.engines.modular.solver import ModularSolveResult
from paver_patterns.engines.coursed.solver import CoursedSupertileSolution
from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult

_TILE_FILLS = [
    "#93c5fd",  # blue
    "#86efac",  # green
    "#fcd34d",  # amber
    "#f9a8d4",  # pink
    "#c4b5fd",  # violet
    "#67e8f9",  # cyan
]


def _tile_fill(tx: int, ty: int) -> str:
    return _TILE_FILLS[(tx + 2 * ty) % len(_TILE_FILLS)]


def _wrapped_axis_segments(start: int, length: int, period: int) -> list[tuple[int, int]]:
    end = start + length
    if end <= period:
        return [(start, length)]
    return [
        (start, period - start),
        (0, end - period),
    ]


def write_modular_svg(
    solution: ModularSolveResult,
    path: str | Path,
    *,
    scale: int = 60,
    stroke_width: int = 2,
    outline_stroke: int = 5,
    tiles_x: int = 3,
    tiles_y: int = 3,
    show_labels: bool = True,
) -> Path:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    super_w = solution.board_width_u * scale
    super_h = solution.board_height_u * scale
    canvas_w = super_w * tiles_x
    canvas_h = super_h * tiles_y

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="white"/>',
    ]

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            fill = _tile_fill(tx, ty)

            for placement in solution.placements:
                x = off_x + placement.x_u * scale
                y = off_y + placement.y_u * scale
                w = placement.width_u * scale
                h = placement.height_u * scale

                parts.append(
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                    f'fill="{fill}" stroke="#333" stroke-width="{stroke_width}"/>'
                )

                if show_labels:
                    cx = x + w / 2
                    cy = y + h / 2
                    parts.append(
                        f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
                        f'font-family="Arial, sans-serif" font-size="{max(12, scale // 3)}" fill="#111">'
                        f"{placement.stone_key}"
                        f"</text>"
                    )

            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="none" stroke="#000" stroke-width="{outline_stroke}"/>'
            )

    parts.append("</svg>")
    out_path.write_text("\n".join(parts), encoding="utf-8")
    return out_path


def write_coursed_svg(
    solution: CoursedSupertileSolution,
    path: str | Path,
    *,
    scale: float = 0.2,
    stroke_width: int = 2,
    outline_stroke: int = 5,
    tiles_x: int = 3,
    tiles_y: int = 3,
    show_labels: bool = True,
) -> Path:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    super_w = round(solution.row_length_mm * scale)
    super_h = round(solution.total_height_mm * scale)
    canvas_w = super_w * tiles_x
    canvas_h = super_h * tiles_y

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="white"/>',
    ]

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            fill = _tile_fill(tx, ty)

            for super_row in solution.rows:
                row_y = off_y + round(super_row.y_mm * scale)

                for placement in super_row.row.placements:
                    x = off_x + round(placement.x_mm * scale)
                    y = row_y
                    w = round(placement.length_mm * scale)
                    h = round(placement.course_height_mm * scale)

                    parts.append(
                        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                        f'fill="{fill}" stroke="#333" stroke-width="{stroke_width}"/>'
                    )

                    if show_labels:
                        cx = x + w / 2
                        cy = y + h / 2
                        font_size = max(10, min(16, h // 2 if h > 0 else 10))
                        parts.append(
                            f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
                            f'font-family="Arial, sans-serif" font-size="{font_size}" fill="#111">'
                            f"{placement.stone_key}"
                            f"</text>"
                        )

            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="none" stroke="#000" stroke-width="{outline_stroke}"/>'
            )

    parts.append("</svg>")
    out_path.write_text("\n".join(parts), encoding="utf-8")
    return out_path


def write_modular_wrapped_svg(
    solution: WrappedModularSolveResult,
    path: str | Path,
    *,
    scale: int = 60,
    stroke_width: int = 2,
    outline_stroke: int = 5,
    tiles_x: int = 3,
    tiles_y: int = 3,
    show_labels: bool = True,
) -> Path:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    super_w = solution.board_width_u * scale
    super_h = solution.board_height_u * scale
    canvas_w = super_w * tiles_x
    canvas_h = super_h * tiles_y

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="white"/>',
        # clip so cross-boundary fragments don't bleed outside the canvas
        f'<defs><clipPath id="cv"><rect x="0" y="0" width="{canvas_w}" height="{canvas_h}"/></clipPath></defs>',
        '<g clip-path="url(#cv)">',
    ]

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            fill = _tile_fill(tx, ty)

            for placement in solution.placements:
                # Draw at world position — no splitting.
                # Fragments that cross into adjacent tiles keep this tile's color.
                x = off_x + placement.x_u * scale
                y = off_y + placement.y_u * scale
                w = placement.width_u * scale
                h = placement.height_u * scale

                parts.append(
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                    f'fill="{fill}" stroke="#333" stroke-width="{stroke_width}"/>'
                )

                if show_labels:
                    cx = x + w / 2
                    cy = y + h / 2
                    parts.append(
                        f'<text x="{cx}" y="{cy}" text-anchor="middle" dominant-baseline="middle" '
                        f'font-family="Arial, sans-serif" font-size="{max(12, scale // 3)}" fill="#111">'
                        f"{placement.stone_key}"
                        f"</text>"
                    )

    parts.append('</g>')

    # tile outlines on top so they're always visible
    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="none" stroke="#000" stroke-width="{outline_stroke}"/>'
            )

    parts.append("</svg>")
    out_path.write_text("\n".join(parts), encoding="utf-8")
    return out_path
