from __future__ import annotations

from pathlib import Path

from paver_patterns.engines.modular.solver import ModularSolveResult
from paver_patterns.engines.coursed.solver import CoursedSupertileSolution
from paver_patterns.engines.modular.solver_wrapped import WrappedModularSolveResult
from paver_patterns.engines.modular.solver_sheared import ShearedSolveResult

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
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" '
        f'viewBox="0 0 {canvas_w} {canvas_h}">',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="white"/>',
    ]

    row_w_mm = solution.row_length_mm

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            off_x = tx * super_w
            off_y = ty * super_h
            fill = _tile_fill(tx, ty)
            # Wrapping stone left-piece belongs visually to the previous tile's repeat
            prev_fill = _tile_fill((tx - 1) % tiles_x, ty)

            for super_row in solution.rows:
                row_y = off_y + round(super_row.y_mm * scale)
                h = round(super_row.row.course_height_mm * scale)

                for placement in super_row.row.placements:
                    # Normalise to [0, row_w_mm) so wrapping stone starts at far right
                    eff_x = (placement.x_mm + super_row.x_offset_mm) % row_w_mm

                    if eff_x + placement.length_mm <= row_w_mm:
                        pieces: list[tuple[int, int, str]] = [(eff_x, placement.length_mm, fill)]
                    else:
                        # Right piece: end of this tile's stone (this tile's color)
                        # Left piece: continues from previous tile, so uses prev tile's color
                        right_w = row_w_mm - eff_x
                        left_w = placement.length_mm - right_w
                        pieces = [(eff_x, right_w, fill), (0, left_w, prev_fill)]

                    for px_mm, pw_mm, piece_fill in pieces:
                        x = off_x + round(px_mm * scale)
                        w = round(pw_mm * scale)
                        parts.append(
                            f'<rect x="{x}" y="{row_y}" width="{w}" height="{h}" '
                            f'fill="{piece_fill}" stroke="#333" stroke-width="{stroke_width}"/>'
                        )
                        if show_labels and pw_mm * scale >= 14:
                            cx = x + w / 2
                            cy = row_y + h / 2
                            font_size = max(10, min(16, h // 2 if h > 0 else 10))
                            parts.append(
                                f'<text x="{cx}" y="{cy}" text-anchor="middle" '
                                f'dominant-baseline="middle" '
                                f'font-family="Arial, sans-serif" font-size="{font_size}" '
                                f'fill="#111">{placement.stone_key}</text>'
                            )

    # Tile outlines on top so repeat boundaries are always visible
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


def write_sheared_svg(
    result: "ShearedSolveResult",
    path: "str | Path",
    *,
    scale: int = 60,
    stroke_width: int = 2,
    outline_stroke: int = 6,
    tiles_x: int = 4,
    tiles_y: int = 4,
    show_labels: bool = True,
) -> Path:
    """
    Render a plane patch of tiles_x × tiles_y repeats of the sheared lattice.
    Each repeating unit (parallelogram spanned by v1=(W,0) and v2=(S,H)) is
    outlined in thick black. Copy (i,j) is offset by (i*W+j*S, j*H).
    """
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    W, H, S = result.lattice_W, result.lattice_H, result.lattice_S

    world_w = tiles_x * W + (tiles_y - 1) * S
    world_h = tiles_y * H
    canvas_w = world_w * scale
    canvas_h = world_h * scale

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" '
        f'viewBox="0 0 {canvas_w} {canvas_h}">',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="white"/>',
        f'<defs><clipPath id="cv"><rect x="0" y="0" width="{canvas_w}" height="{canvas_h}"/></clipPath></defs>',
        '<g clip-path="url(#cv)">',
    ]

    for j in range(tiles_y):
        for i in range(tiles_x):
            off_x = i * W + j * S
            off_y = j * H
            fill = _tile_fill(i, j)

            for p in result.placements:
                rx = (off_x + p.origin_x) * scale
                ry = (off_y + p.origin_y) * scale
                rw = p.width_u * scale
                rh = p.height_u * scale
                parts.append(
                    f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
                    f'fill="{fill}" stroke="#333" stroke-width="{stroke_width}"/>'
                )
                if show_labels:
                    lx = rx + rw / 2
                    ly = ry + rh / 2
                    parts.append(
                        f'<text x="{lx}" y="{ly}" text-anchor="middle" '
                        f'dominant-baseline="middle" font-family="Arial, sans-serif" '
                        f'font-size="{max(10, scale // 3)}" fill="#111">'
                        f'{p.stone_key}</text>'
                    )

    parts.append('</g>')

    if outline_stroke > 0:
        for j in range(tiles_y):
            for i in range(tiles_x):
                off_x = i * W + j * S
                off_y = j * H
                ax, ay = off_x * scale, off_y * scale
                bx, by = (off_x + W) * scale, off_y * scale
                cx, cy = (off_x + W + S) * scale, (off_y + H) * scale
                dx, dy = (off_x + S) * scale, (off_y + H) * scale
                pts = f"{ax},{ay} {bx},{by} {cx},{cy} {dx},{dy}"
                parts.append(
                    f'<polygon points="{pts}" fill="none" stroke="#000" '
                    f'stroke-width="{outline_stroke}"/>'
                )

    parts.append("</svg>")
    out_path.write_text("\n".join(parts), encoding="utf-8")
    return out_path
