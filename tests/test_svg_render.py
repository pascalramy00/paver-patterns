from pathlib import Path

from paver_patterns.catalog.loader import load_product_set
from paver_patterns.engines.modular.solver import solve_modular_rectangle
from paver_patterns.engines.coursed.solver import solve_coursed_supertile
from paver_patterns.render.svg import write_modular_svg, write_coursed_svg


def test_write_modular_svg(tmp_path: Path) -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/modular_demo_01.json")
    solution = solve_modular_rectangle(
        product=product,
        width_u=6,
        height_u=2,
        require_all_stones=True,
    )

    out_path = tmp_path / "modular_demo.svg"
    written = write_modular_svg(solution, out_path)

    assert written.exists()
    text = written.read_text(encoding="utf-8")
    assert "<svg" in text
    assert 'width="360"' in text
    assert 'height="120"' in text
    assert "C" in text


def test_write_coursed_svg(tmp_path: Path) -> None:
    product = load_product_set(
        "src/paver_patterns/catalog/fixtures/coursed_demo_01.json")
    solution = solve_coursed_supertile(
        product=product,
        row_length_mm=1300,
        row_count=4,
        require_all_stones=True,
        max_row_solutions=12,
    )

    out_path = tmp_path / "coursed_demo.svg"
    written = write_coursed_svg(solution, out_path)

    assert written.exists()
    text = written.read_text(encoding="utf-8")
    assert "<svg" in text
    assert "A" in text or "B" in text or "C" in text or "D" in text
