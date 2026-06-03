"""
Paver Patterns — Streamlit UI
Run: streamlit run ui.py
"""
from __future__ import annotations

import base64
import tempfile
from pathlib import Path

import streamlit as st

from paver_patterns.application.search_sheared_patterns import search_sheared_patterns
from paver_patterns.application.search_patterns import search_modular_patterns, search_coursed_patterns
from paver_patterns.application.types import (
    SearchShearedPatternsOptions,
    SearchModularPatternsOptions,
    SearchCoursedPatternsOptions,
)
from paver_patterns.application.inspect_product import inspect_product


def _svg(path: Path) -> None:
    data = base64.b64encode(path.read_bytes()).decode()
    st.markdown(
        f'<img src="data:image/svg+xml;base64,{data}" style="width:100%;border-radius:6px"/>',
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Paver Patterns", layout="wide")
st.title("Paver Patterns")

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("Product")

    input_mode = st.radio("Input", ["Fixture", "Upload JSON"], horizontal=True)

    product_path: str | None = None

    if input_mode == "Upload JSON":
        uploaded = st.file_uploader("Product JSON", type="json")
        if uploaded is not None:
            tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
            tmp.write(uploaded.read())
            tmp.flush()
            product_path = tmp.name
    else:
        fixtures = sorted(Path("src/paver_patterns/catalog/fixtures").glob("*.json"))
        names = [f.name for f in fixtures]
        choice = st.selectbox("Fixture", names, index=0)
        if choice:
            product_path = str(next(f for f in fixtures if f.name == choice))

    if product_path:
        try:
            info = inspect_product(product_path)
            with st.expander("Product info"):
                st.write(f"**Engine:** {info.engine}")
                if info.module_mm:
                    st.write(f"**Module:** {info.module_mm} mm")
                if info.common_course_mm:
                    st.write(f"**Course:** {info.common_course_mm} mm")
                for note in info.notes:
                    st.caption(note)
        except Exception as e:
            st.error(f"Could not load: {e}")
            product_path = None

    st.divider()
    st.header("Engine")
    engine = st.radio(
        "Engine",
        ["Sheared (interlocking)", "Flat (rectangular)", "Coursed"],
        index=0,
    )

    st.divider()
    st.header("Parameters")

    if engine == "Sheared (interlocking)":
        require_shear = st.checkbox("Require S > 0", value=True,
                                    help="Force non-zero shear — guarantees interlocking")
        k_max = st.slider("k max", 1, 16, 6,
                          help="How many pallet multiples to try")
        max_results = st.slider("Max results", 1, 8, 4)
        per_lattice = st.slider("Per-lattice budget (s)", 1, 15, 3)
        time_limit = st.slider("Total time limit (s)", 5, 120, 30)
        max_w_mm = st.number_input("Max repeat width (mm)", value=2400, step=100)
        max_h_mm = st.number_input("Max repeat height (mm)", value=2400, step=100)
        pallet_waste_col1, pallet_waste_col2 = st.columns(2)
        with pallet_waste_col1:
            enforce_pallet = st.checkbox("Enforce pallet ratio", value=False, key="sheared_enforce")
        with pallet_waste_col2:
            if enforce_pallet:
                pallet_waste_tolerance = st.slider("Waste tolerance (%)", 0, 20, 5, key="sheared_waste")
            else:
                pallet_waste_tolerance = None
    elif engine == "Flat (rectangular)":
        max_results = st.slider("Max results", 1, 8, 4)
        max_suggestions = st.slider("Dimension suggestions", 4, 24, 12)
        prioritize_ratio = st.checkbox("Prioritize pallet ratio", value=False)
        pallet_waste_col1, pallet_waste_col2 = st.columns(2)
        with pallet_waste_col1:
            enforce_pallet = st.checkbox("Enforce pallet ratio", value=False, key="modular_enforce")
        with pallet_waste_col2:
            if enforce_pallet:
                pallet_waste_tolerance = st.slider("Waste tolerance (%)", 0, 20, 5, key="modular_waste")
            else:
                pallet_waste_tolerance = None
    else:  # Coursed
        max_results = st.slider("Max results", 1, 8, 4)
        max_suggestions = st.slider("Dimension suggestions", 4, 24, 12)
        min_row_count = st.slider("Min rows", 1, 8, 1)
        max_row_count = st.slider("Max rows", 1, 16, 8)
        pallet_waste_col1, pallet_waste_col2 = st.columns(2)
        with pallet_waste_col1:
            enforce_pallet = st.checkbox("Enforce pallet ratio", value=False, key="coursed_enforce")
        with pallet_waste_col2:
            if enforce_pallet:
                pallet_waste_tolerance = st.slider("Waste tolerance (%)", 0, 20, 5, key="coursed_waste")
            else:
                pallet_waste_tolerance = None

    st.divider()
    st.header("Rendering")
    tiles_x = st.slider("Tiles X", 2, 6, 4)
    tiles_y = st.slider("Tiles Y", 2, 6, 4)
    scale = st.slider("Scale (px/unit)", 20, 120, 50)
    outline_stroke = st.slider("Outline stroke", 0, 12, 5)

    run = st.button("Search", type="primary", use_container_width=True,
                    disabled=product_path is None)

# ── Main ──────────────────────────────────────────────────────────────────────

if not product_path:
    st.info("Select a fixture or upload a product JSON.")
    st.stop()

if not run:
    st.info("Configure parameters in the sidebar and click **Search**.")
    st.stop()

svg_dir = tempfile.mkdtemp()

with st.spinner("Solving — this may take a few seconds…"):
    try:
        if engine == "Sheared (interlocking)":
            response = search_sheared_patterns(
                SearchShearedPatternsOptions(
                    product_path=product_path,
                    max_results=max_results,
                    k_max=k_max,
                    max_repeat_width_mm=int(max_w_mm),
                    max_repeat_height_mm=int(max_h_mm),
                    time_limit_sec=float(time_limit),
                    per_lattice_sec=float(per_lattice),
                    require_shear=require_shear,
                    pallet_waste_tolerance=pallet_waste_tolerance,
                    svg_out_dir=svg_dir,
                    tiles_x=tiles_x,
                    tiles_y=tiles_y,
                    scale=scale,
                    outline_stroke=outline_stroke,
                )
            )

            st.subheader(f"{response.name} — {response.solved_count} pattern(s) found")
            for note in response.notes:
                st.caption(note)

            if response.solved_count == 0:
                st.warning(
                    "No interlocking patterns found within the given constraints. "
                    "Try increasing k max, time limit, or disabling 'Require S > 0'."
                )
                st.stop()

            for i, result in enumerate(response.results, start=1):
                label = (
                    f"Pattern {i} — "
                    f"{result.lattice_W}×{result.lattice_H} u  "
                    f"S={result.lattice_S}  k={result.k}  "
                    f"({result.lattice_W * response.module_mm}×"
                    f"{result.lattice_H * response.module_mm} mm)"
                )
                with st.expander(label, expanded=True):
                    svg_path = Path(svg_dir) / (
                        f"{i:02d}_{result.lattice_W}x{result.lattice_H}"
                        f"_S{result.lattice_S}_k{result.k}.svg"
                    )
                    col_svg, col_meta = st.columns([3, 1])
                    with col_svg:
                        if svg_path.exists():
                            _svg(svg_path)
                        else:
                            st.error("SVG not found")
                    with col_meta:
                        st.metric("Stones", len(result.placements))
                        st.metric("Lattice", f"{result.lattice_W}×{result.lattice_H}")
                        st.metric("Shear S", result.lattice_S)
                        st.metric("k", result.k)
                        st.write("**Stone counts**")
                        for stone, count in sorted(result.counts.items()):
                            st.write(f"  **{stone}**: {count}")
                    with st.expander("Raw JSON"):
                        st.json(result.model_dump())

        elif engine == "Flat (rectangular)":
            response = search_modular_patterns(
                SearchModularPatternsOptions(
                    product_path=product_path,
                    max_results=max_results,
                    max_suggestions=max_suggestions,
                    pallet_waste_tolerance=pallet_waste_tolerance,
                    svg_out_dir=svg_dir,
                    tiles_x=tiles_x,
                    tiles_y=tiles_y,
                    scale=scale,
                    outline_stroke=outline_stroke,
                    prioritize_pallet_ratio=prioritize_ratio,
                )
            )

            st.subheader(f"{response.name} — {response.solved_count} pattern(s) found")
            for note in response.notes:
                st.caption(note)

            if response.solved_count == 0:
                st.warning("No patterns found.")
                st.stop()

            svgs = sorted(Path(svg_dir).glob("*.svg"))

            for i, hit in enumerate(response.results, start=1):
                r = hit.result
                label = (
                    f"Pattern {i} — "
                    f"{r.board_width_u}×{r.board_height_u} u  "
                    f"({r.board_width_mm}×{r.board_height_mm} mm)  "
                    f"score {hit.score.composite_score:.1f}"
                )
                with st.expander(label, expanded=True):
                    col_svg, col_meta = st.columns([3, 1])
                    with col_svg:
                        if i - 1 < len(svgs):
                            _svg(svgs[i - 1])
                        else:
                            st.error("SVG not found")
                    with col_meta:
                        st.metric("Stones", len(r.placements))
                        st.metric("Score", f"{hit.score.composite_score:.1f}")
                        st.write("**Usage**")
                        for stone, count in sorted(r.usage_counts.items()):
                            st.write(f"  **{stone}**: {count}")
                    with st.expander("Raw JSON"):
                        st.json(r.model_dump())

        else:  # Coursed
            response = search_coursed_patterns(
                SearchCoursedPatternsOptions(
                    product_path=product_path,
                    max_results=max_results,
                    max_suggestions=max_suggestions,
                    min_row_count=min_row_count,
                    max_row_count=max_row_count,
                    pallet_waste_tolerance=pallet_waste_tolerance,
                    svg_out_dir=svg_dir,
                    tiles_x=tiles_x,
                    tiles_y=tiles_y,
                    scale=scale / 100,  # coursed scale is px/mm; slider is px/unit
                    outline_stroke=outline_stroke,
                )
            )

            st.subheader(f"{response.name} — {response.solved_count} pattern(s) found")
            for note in response.notes:
                st.caption(note)

            if response.solved_count == 0:
                st.warning("No coursed patterns found.")
                st.stop()

            svgs = sorted(Path(svg_dir).glob("*.svg"))

            for i, hit in enumerate(response.results, start=1):
                r = hit.result
                label = (
                    f"Pattern {i} — "
                    f"{r.row_length_mm}×{r.total_height_mm} mm  "
                    f"{r.row_count} row(s)  "
                    f"score {hit.score.composite_score:.1f}"
                )
                with st.expander(label, expanded=True):
                    col_svg, col_meta = st.columns([3, 1])
                    with col_svg:
                        if i - 1 < len(svgs):
                            _svg(svgs[i - 1])
                        else:
                            st.error("SVG not found")
                    with col_meta:
                        st.metric("Rows", r.row_count)
                        st.metric("Width", f"{r.row_length_mm} mm")
                        st.metric("Height", f"{r.total_height_mm} mm")
                        st.metric("Score", f"{hit.score.composite_score:.1f}")
                        st.write("**Usage**")
                        for stone, count in sorted(r.usage_counts.items()):
                            st.write(f"  **{stone}**: {count}")
                    with st.expander("Raw JSON"):
                        st.json(r.model_dump())

    except Exception as e:
        st.exception(e)
