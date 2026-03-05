from __future__ import annotations

from pathlib import Path

from paver_patterns.engines.modular.solver import ModularSolveResult
from paver_patterns.engines.coursed.solver import CoursedSupertileSolution
from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult

_TILE_FILLS = [
    "#dbeafe",
    "#dcfce7",
    "#fef3c7",
    "#fce7f3",
    "#e9d5ff",
    "#cffafe",
]


def _tile_fill(ix: int, iy: int) -> str:
    return _TILE_FILLS[(ix + 2 * iy) % len(_TILE_FILLS)]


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
            tile_fill = _tile_fill(tx, ty)

            # tint the whole supertile
            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="{tile_fill}" fill-opacity="0.35" stroke="none"/>'
            )

            # draw stones inside that supertile, all using the same tile color
            for placement in solution.placements:
                x = off_x + placement.x_u * scale
                y = off_y + placement.y_u * scale
                w = placement.width_u * scale
                h = placement.height_u * scale

                parts.append(
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                    f'fill="{tile_fill}" fill-opacity="0.7" '
                    f'stroke="#222" stroke-width="{stroke_width}"/>'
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

            # outline the repeating supertile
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
            tile_fill = _tile_fill(tx, ty)

            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="{tile_fill}" fill-opacity="0.35" stroke="none"/>'
            )

            for super_row in solution.rows:
                row_y = off_y + round(super_row.y_mm * scale)

                for placement in super_row.row.placements:
                    x = off_x + round(placement.x_mm * scale)
                    y = row_y
                    w = round(placement.length_mm * scale)
                    h = round(placement.course_height_mm * scale)

                    parts.append(
                        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                        f'fill="{tile_fill}" fill-opacity="0.7" '
                        f'stroke="#222" stroke-width="{stroke_width}"/>'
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
    ]

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            tile_fill = _tile_fill(tx, ty)

            parts.append(
                f'<rect x="{off_x}" y="{off_y}" width="{super_w}" height="{super_h}" '
                f'fill="{tile_fill}" fill-opacity="0.35" stroke="none"/>'
            )

            for placement in solution.placements:
                x_segments = _wrapped_axis_segments(
                    placement.x_u,
                    placement.width_u,
                    solution.board_width_u,
                )
                y_segments = _wrapped_axis_segments(
                    placement.y_u,
                    placement.height_u,
                    solution.board_height_u,
                )

                for seg_x_u, seg_w_u in x_segments:
                    for seg_y_u, seg_h_u in y_segments:
                        x = off_x + seg_x_u * scale
                        y = off_y + seg_y_u * scale
                        w = seg_w_u * scale
                        h = seg_h_u * scale

                        parts.append(
                            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                            f'fill="{tile_fill}" fill-opacity="0.7" '
                            f'stroke="#222" stroke-width="{stroke_width}"/>'
                        )

                if show_labels:
                    cx_u = (placement.x_u + placement.width_u /
                            2) % solution.board_width_u
                    cy_u = (placement.y_u + placement.height_u /
                            2) % solution.board_height_u
                    cx = off_x + cx_u * scale
                    cy = off_y + cy_u * scale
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
