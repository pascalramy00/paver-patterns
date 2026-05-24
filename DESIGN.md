# Paver Patterns — Engine Redesign

## Context

The current wrapped/torus solver uses a rectangular torus model: wrapping is
`(x % W, y % H)`. This cannot produce interlocking (sheared) patterns because
the vertical periodicity has no horizontal offset. A valid 2:2:1 pattern
exists for the demo product on a sheared lattice but not on any rectangular
torus — this is why `search-modular-wrapped --prioritize-pallet-ratio` returns
zero results even though a solution clearly exists (see the screenshot in the
repo).

The solver in `examples/solvers/solver_module_v3.py` demonstrates the correct
model and was the reference for this redesign.

---

## Architecture after the redesign

### Entry point

```
search (product file)
  ├── coursed product  → coursed engine  (unchanged)
  └── modular product  → sheared lattice engine   [new, replaces wrapped]
                         OR flat engine            [unchanged, non-repeating layouts]
```

The `search` CLI command auto-detects product type.  Within the modular branch,
the customer chooses:
- **interlocking** (default for repeating patterns) → sheared lattice engine
- **flat** → flat rectangular engine (no wrap, for single-board layouts)

---

## Engine: sheared lattice

### Lattice model

```
Lattice(W, H, S)
  v1 = (W, 0)    horizontal repeat
  v2 = (S, H)    vertical repeat with horizontal shear

canonical_xy(x, y):
  k  = floor(y / H)
  y0 = y - k * H
  x0 = x - k * S
  return (x0 % W, y0)
```

`S = 0` is the rectangular torus (current behaviour).
`S > 0` shifts each row that wraps vertically by S units — this produces
interlocking patterns.

### Lattice enumeration

Given the pallet area `A = k × min_ratio_area`:

```
for each (W, H) where W × H == A:
    for S in [0, W-1]:            # S=0 → rectangular, S>0 → interlocking
        yield Lattice(W, H, S)
```

Lattices are ranked by compactness (smaller perimeter first), then by
non-zero shear (sheared before rectangular for the same perimeter).

### Solver

CPSAT exact-cover with:

| Constraint | Description |
|---|---|
| Exact cover | Each cell covered by exactly one placement |
| Exact counts | `sum(x[i] for stone k) == count_k`  (hard, not scored) |
| Wrap minimums | At least 1 placement wraps y (enforces genuine interlocking) |
| Seam rejection | No full seam across v1 or v2 boundary; no internal full cuts |

The backtracking solvers (`solver.py`, `solver_wrapped.py`) are kept for
reference but not wired into the search path.

### Pallet alignment — hard constraint, not a score

The pallet ratio is enforced at the solver level via exact counts.
Board area is derived directly from the ratio:

```
min_ratio_area = sum(count_i × area_i for each stone in normalised ratio)
board_area     = k × min_ratio_area       (k = 1, 2, 3, ...)
```

There is no post-solve pallet alignment score.  A result either matches the
ratio exactly (waste = 0%) or does not appear in the output.

For complex ratios (e.g. 93:104:101 where GCD=1):

- `min_ratio_area` can be very large → no compact lattice found
- The tool reports: "No pattern found within repeat limits (≤ X mm × Y mm)
  for this exact pallet ratio."
- It then suggests the nearest simple ratio (smallest integers within a
  configurable tolerance) and offers to re-search with that.

The waste-factor threshold is configurable (default 0% for exact enforcement,
relaxable to ~5% for complex ratios).

---

## User-facing inputs

| Input | Who sets it | Notes |
|---|---|---|
| Product file | Customer | Defines stones, pallet ratio, max repeat size |
| Interlocking | Customer toggle | yes = sheared (S ≥ 1), no = flat or S = 0 |
| Max repeat size mm | Customer / default from product | Already exists |
| k_max | Internal default (≈ 10–15) | How many pallet multiples to try |
| Waste threshold | Internal default (0%, configurable) | Hard gate, not a score |

Everything else (seam rejection, wrap minimums, lattice ordering, per-lattice
time budget) is internal engine policy — not exposed as CLI knobs.

---

## Rendering

Adopt v3's plane-patch approach:

- Render **N × M repeats** of the fundamental domain (e.g. 4 × 4)
- Draw each repeating unit as a **parallelogram outline** (thick stroke)
  so the customer can see the actual repeat shape
- Individual stones drawn inside each copy with thin stroke
- Canvas is the axis-aligned bounding box of the patch

For a sheared lattice `(W, H, S)`, the parallelogram corners are:
```
A = (0,   0)
B = (W,   0)
C = (W+S, H)
D = (S,   H)
```

Each copy `(i, j)` is offset by `i × v1 + j × v2`.

This replaces the current single-board SVG for the wrapped/sheared engine.
The flat engine keeps its current SVG renderer.

---

## Files affected

### New

| File | Description |
|---|---|
| `engines/modular/solver_sheared.py` | Sheared lattice CPSAT solver |
| `application/search_sheared_patterns.py` | Search orchestration for sheared engine |
| `render/svg_sheared.py` | Plane-patch parallelogram SVG renderer |

### Removed / replaced

| File | Reason |
|---|---|
| `engines/modular/solver_wrapped.py` | Rectangular torus BT — superseded |
| `engines/modular/solver_wrapped_cpsat.py` | Rectangular torus CPSAT — superseded |
| `engines/modular/solver_cpsat.py` | Flat CPSAT — absorbed into flat solver or kept as-is |
| `application/search_wrapped_patterns.py` | Replaced by search_sheared_patterns.py |
| `scoring/pallet_alignment.py` | Scoring logic removed; ratio enforcement moves into solver |

### Unchanged

| File | Reason |
|---|---|
| `engines/modular/solver.py` | Flat BT solver — kept for reference |
| `engines/coursed/solver.py` | Coursed engine — untouched |
| `application/search_patterns.py` | Flat modular search — unchanged |
| `application/suggest_dimensions.py` | Used by flat engine only |
| `domain/` | All domain models unchanged |
| `catalog/` | Unchanged |

---

## Verification

1. `pytest tests/ -q` — all existing flat and coursed tests pass
2. `search demo product --interlocking` returns ≥ 1 result with 2:2:1 exact ratio
3. SVG renders a parallelogram plane patch (not a rectangle)
4. Complex ratio (93:104:101) returns 0 results with clear message
5. `search demo product` (flat, no interlocking) unchanged from current behaviour
