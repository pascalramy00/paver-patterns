# Paver Patterns: Input → Output Flow

## High-Level Overview

```
product.json
    ↓
[LOAD] → ProductSet (models.py)
    ↓
[DECIDE ENGINE] → ProductAnalysis (analysis.py)
    ├─ MODULAR ─────────────────┐
    ├─ COURSED ─────────────────┤
    └─ FALLBACK ────────────────┘
         ↓
    [SEARCH PATTERNS] → ModularProductAnalysis / CoursedProductAnalysis
         ↓
    [SOLVE] → ModularSolveResult / CoursedSolveResult
         ↓
    [SCORE] → PatternScore (pallet alignment, seam quality, etc)
         ↓
    [RENDER] → SVG + HTML output
```

## Detailed Flow by File

### 1. INPUT & LOADING
```
res.json or catalog/*.json
    ↓
catalog/loader.py → load_product_set()
    ↓
ProductSet (domain/models.py)
  - stones: list[StoneSpec]
  - inventory: MixedPalletSpec | PerStonePalletSpec
  - hints: ProductHints
```

### 2. ENGINE DETECTION
```
ProductSet
    ↓
domain/analysis.py → analyze_product()
    ↓
ProductAnalysis
  - engine: EngineKind (MODULAR | COURSED | FALLBACK)
  - module_mm or common_course_mm (from GCD logic)
  - notes: list[str]

Decision tree:
  If force_common_course → COURSED
  Else if force_modular → MODULAR
  Else if GCD(all dims) >= 25 mm → MODULAR
  Else if all stones share width OR height → COURSED
  Else → FALLBACK
```

### 3. ROUTER (application/search.py)
```
search_patterns(options)
    ↓
analyze_product(product) ← engine decision here
    ↓
    ├─ If MODULAR:
    │   └─ search_wrapped_modular_patterns()
    │
    ├─ If COURSED:
    │   └─ search_coursed_patterns()
    │
    └─ If FALLBACK:
        └─ return error message
```

### 4A. MODULAR PATH
```
search_wrapped_modular_patterns() [application/search_wrapped_patterns.py]
    ↓
suggest_dimensions() [application/suggest_dimensions.py]
    ├─ Tries different board sizes
    ├─ For each size: solve_modular_tori()
    │
    └─ Returns ranked list of (width, height) suggestions
    
    ↓
For each suggestion:
    ├─ solve_modular_tori() [engines/modular/solver_wrapped.py]
    │   ↓
    │   analyze_modular_product() [domain/modular_analysis.py]
    │   │ - GCD → module_mm (e.g., 165 mm)
    │   │ - Convert stones: 330×165 mm → 2×1 units
    │   │ - Generate variants (rotations)
    │   └─ ModularProductAnalysis
    │
    │   ↓
    │   solve_modular_rectangles() [engines/modular/solver.py]
    │   │ - Pre-generate all possible placements
    │   │ - Backtracking recursion to fill board
    │   │ - Find multiple solutions (up to max_solutions)
    │   └─ ModularSolveBatch (list of solutions)
    │
    │   ↓
    │   For each solution:
    │   └─ evaluate_pallet_alignment() [scoring/pallet_alignment.py]
    │       ├─ Count stones used per type
    │       ├─ Check how many repeats to use pallets evenly
    │       └─ Score (0-112 points, bonus for exact fit)
    │
    └─ Return top solutions ranked by score

    ↓
render_svg() [render/svg.py] + render_html() [render/html.py]
    ↓
Output: SVG tile previews + HTML gallery
```

### 4B. COURSED PATH
```
search_coursed_patterns() [application/search_coursed_patterns.py]
    ↓
For each suggested row length:
    ├─ solve_coursed_rows() [engines/coursed/solver.py]
    │   ↓
    │   analyze_coursed_product() [domain/coursed_analysis.py]
    │   │ - common_course_mm (shared dimension)
    │   │ - Convert stones to units
    │   └─ CoursedProductAnalysis
    │
    │   ↓
    │   For each row: find all combos that fill exactly
    │   Build up solutions row by row
    │   └─ CoursedSolveResult
    │
    │   ↓
    │   evaluate_pallet_alignment()
    │   └─ Score solutions
    │
    └─ Return ranked solutions

    ↓
render_svg() + render_html()
    ↓
Output: SVG + HTML gallery
```

## Key Data Structures

**ProductSet** (input, from JSON)
```python
ProductSet(
  slug, name,
  stones=[StoneSpec(key, width_mm, height_mm, ...)],
  inventory=MixedPalletSpec([
    {stone_key: "A", units: 32},
    {stone_key: "B", units: 32},
    ...
  ]),
  hints=ProductHints(preferred_repeat_max_width_mm, ...)
)
```

**ProductAnalysis** (engine decision)
```python
ProductAnalysis(
  engine=EngineKind.MODULAR,
  module_mm=165,
  notes=[...]
)
```

**ModularProductAnalysis** (detailed analysis for MODULAR)
```python
ModularProductAnalysis(
  module_mm=165,
  stones=[
    ModularStone(
      key="A",
      width_u=1, height_u=2,
      variants=[
        ModularVariant(width_u=1, height_u=2, rotated=False),
        ModularVariant(width_u=2, height_u=1, rotated=True),
      ]
    ),
    ...
  ]
)
```

**ModularSolveResult** (one solution)
```python
ModularSolveResult(
  board_width_u=6, board_height_u=4,
  placements=[
    ModularPlacement(stone_key="A", x_u=0, y_u=0, width_u=2, height_u=1, rotated=True),
    ModularPlacement(stone_key="B", x_u=2, y_u=0, width_u=2, height_u=2, rotated=False),
    ...
  ],
  usage_counts={"A": 4, "B": 2, "C": 1},
  notes=[...]
)
```

## Scoring

After solving, each pattern is scored on:

1. **Pallet Alignment** (scoring/pallet_alignment.py)
   - How many times to repeat pattern to use pallets evenly?
   - Penalty for leftover waste
   - Bonus for exact fit (zero waste)

2. **Seam Quality** (scoring/seam_scoring.py)
   - Joints between stones
   - T-joints (cross-pattern cracks) penalized
   - Random joints preferred

3. **Balance** (scoring/balance_scoring.py)
   - Stone type distribution
   - Penalty for clustering

Final score combines all factors, patterns ranked by score.

## CLI Entry Point

```
cli.py (typer)
    ↓
search command
    ↓
search_patterns() [application/search.py]
    ↓
(follows modular or coursed path above)
```

## Summary

**Key insight:** The system is **engine-agnostic at the top level**. 

1. Detect which engine applies (MODULAR or COURSED)
2. Route to appropriate analyzer + solver
3. Both produce solutions
4. Both get scored the same way
5. Both render the same way

The branching happens early, but the overall pipeline (analyze → solve → score → render) is the same.
