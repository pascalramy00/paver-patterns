# Learning Guide: Understanding paver_patterns

This document is a self-study roadmap for taking over this project. It assumes you know almost no Python and very little maths. Start at Part 1 and work through in order — each part builds on the previous.

---

## Contents

1. [Python Basics You Need](#1-python-basics-you-need)
2. [How This Project is Organised](#2-how-this-project-is-organised)
3. [The Data Flow: End to End](#3-the-data-flow-end-to-end)
4. [Module by Module Walkthrough](#4-module-by-module-walkthrough)
5. [The Maths Behind It](#5-the-maths-behind-it)
6. [Suggested Study Plan](#6-suggested-study-plan)

---

## 1. Python Basics You Need

### Packages and imports

A Python **package** is just a folder with an `__init__.py` file inside. This project lives under `src/paver_patterns/`. Every subfolder (`domain/`, `engines/`, `scoring/`, etc.) is its own sub-package.

When a file says:
```python
from paver_patterns.domain.models import ProductSet
```
…it means: go to `src/paver_patterns/domain/models.py` and bring in the class named `ProductSet`. That's all an import is — fetching a name from another file.

### Type hints

You will see things like:
```python
def score_modular_solution(product: ProductSet, result: ModularSolveResult) -> PatternScore:
```
The `product: ProductSet` part says "this argument should be a `ProductSet`". The `-> PatternScore` says "this function returns a `PatternScore`". Python does not enforce these at runtime — they are documentation for humans and tools. You can ignore them while reading and focus on what the code actually does.

### Pydantic models

Most data in this project is stored in **Pydantic** models. They look like this:

```python
class StoneSpec(BaseModel):
    key: str
    width_mm: int
    height_mm: int
```

Think of a Pydantic model as a typed dictionary that validates itself. When you do `StoneSpec(key="A", width_mm=165, height_mm=330)` Python checks that `key` is a string, `width_mm` is an int, etc., and raises an error if not. You access fields like `stone.width_mm`. That's it.

### Dataclasses

You will also see `@dataclass`. These are simpler than Pydantic — just a plain container for data with no validation:

```python
@dataclass(frozen=True)
class _PlacementCandidate:
    stone_key: str
    x_u: int
    y_u: int
```

`frozen=True` means once created you cannot change its values — it is immutable.

### List comprehensions

This pattern appears everywhere:
```python
dims = [stone.width_mm for stone in product.stones]
```
This is shorthand for: make a new list by looping over `product.stones` and taking `width_mm` from each. It is equivalent to:
```python
dims = []
for stone in product.stones:
    dims.append(stone.width_mm)
```

### The `|` union type

`int | None` means "either an integer or nothing". A function that returns `int | None` might return a number or might return `None` (Python's version of null). You will see this a lot in optional fields.

### `from __future__ import annotations`

Every file starts with this. Ignore it — it is a technical Python compatibility detail that makes type hints work the same way across Python versions.

---

## 2. How This Project is Organised

The project is built in **layers**. Each layer only talks to the layers below it, never above. Think of it like a stack:

```
┌─────────────────────────────────────────┐
│  cli.py           (entry point)         │  ← you type commands here
├─────────────────────────────────────────┤
│  application/     (orchestration)       │  ← runs the pipeline
├─────────────────────────────────────────┤
│  render/          (SVG, HTML gallery)   │  ← makes visuals
│  scoring/         (quality scores)      │  ← rates patterns
├─────────────────────────────────────────┤
│  engines/         (solvers)             │  ← finds valid arrangements
├─────────────────────────────────────────┤
│  domain/          (data + analysis)     │  ← understands products
├─────────────────────────────────────────┤
│  catalog/         (fixture loader)      │  ← reads JSON files
└─────────────────────────────────────────┘
```

### What lives where

| Folder | What it does |
|--------|-------------|
| `catalog/fixtures/` | JSON files describing real stone products (dimensions, pallet ratios) |
| `catalog/loader.py` | Reads a JSON fixture file and returns a `ProductSet` |
| `domain/models.py` | Defines `ProductSet`, `StoneSpec`, `JointSpec`, `InventorySpec` — the core data types |
| `domain/enums.py` | Simple enumerations: `EngineKind`, `RotationPolicy`, `JointMode` |
| `domain/analysis.py` | Looks at a `ProductSet` and decides which engine to use (MODULAR or COURSED) |
| `domain/modular_analysis.py` | Deeper modular analysis — converts mm dimensions to grid units |
| `domain/coursed_analysis.py` | Deeper coursed analysis — finds course height and valid row lengths |
| `engines/modular/solver.py` | Backtracking solver for the modular (grid) case |
| `engines/modular/solver_wrapped.py` | Same but toroidal (wraps around like a torus) |
| `engines/coursed/solver.py` | Fills rows with stones, then stacks rows into a supertile |
| `scoring/pattern_score.py` | Rates a solved pattern on 6 dimensions: seam, balance, structure, diversity, size, pallet |
| `scoring/pallet_alignment.py` | Specialised scorer for pallet inventory fit |
| `render/svg.py` | Generates SVG image files from solutions |
| `render/html_gallery.py` | Generates an HTML gallery page from a list of search results |
| `application/types.py` | All the Options/Response Pydantic models for the application API |
| `application/search_patterns.py` | Full pipeline: suggest → solve → score → rank → export SVGs + gallery |
| `application/search_wrapped_patterns.py` | Same pipeline for the wrapped/toroidal solver |
| `application/search.py` | Auto-detects engine, then delegates to the right search function |
| `application/generate_patterns.py` | Single solve (not a full search) + SVG export |
| `application/suggest_dimensions.py` | Suggests candidate board/row dimensions before solving |
| `application/inspect_product.py` | Reads a product and reports what engine it would use |
| `cli.py` | Typer CLI — wires command-line arguments to application functions |
| `utils/math_utils.py` | Just one function: `gcd_many` (greatest common divisor across a list) |

---

## 3. The Data Flow: End to End

This section walks through exactly what happens when you run:
```
paver-patterns search my_product.json --svg-out-dir ./out
```

### Step 1 — CLI parses the command (`cli.py`)

Typer reads the arguments and creates a `SearchPatternsOptions` object with all the settings, then calls `search_patterns(options)`.

### Step 2 — Engine detection (`application/search.py` → `domain/analysis.py`)

`analyze_product(product)` looks at all the stone dimensions and computes the **GCD** (greatest common divisor) of every width and height. If the GCD is ≥ 25 mm, that becomes the **module** and the engine is `MODULAR`. Otherwise, if all stones share one common dimension (e.g. all are 121 mm tall), the engine is `COURSED`.

For `modular_demo_01.json` with stones 165×330, 330×330, 495×330:
- GCD of [165, 330, 330, 330, 495, 330] = **165**
- 165 ≥ 25, so → **MODULAR**, module = 165 mm

### Step 3 — Dimension suggestion (`application/suggest_dimensions.py`)

Before solving, we need to know what size board to try. The suggester generates candidate (width, height) pairs in grid units (where 1 unit = 165 mm in this example). It scores each candidate on aspect ratio, size relative to preferred max, and pallet fit, then returns the top N.

### Step 4 — Solving (`engines/modular/solver_wrapped.py`)

For each suggested dimension, the solver tries to fill a grid of that size with stones using **backtracking** (see Part 5 for the maths). It returns one or more valid arrangements where every cell is covered exactly once with no overlaps.

### Step 5 — Scoring (`scoring/pattern_score.py`)

Each solution is rated on 6 dimensions (0–100 each), then combined into a single composite score. The scores measure: how bad the seams are, how evenly the stone types are used, how varied the row/column structure is, how diverse the stone types are, how close the board is to the preferred size, and how well it fits the pallet ratio.

### Step 6 — Ranking and deduplication (`application/search_patterns.py`)

All scored solutions are sorted by composite score descending. Exact duplicates (same placement fingerprint) are removed. A **diversity-aware** selection then picks the top N, applying a penalty when two results are too similar to each other — so the gallery shows genuinely different options, not variations of the same layout.

### Step 7 — Render (`render/svg.py`, `render/html_gallery.py`)

Each selected solution is drawn as an SVG: a 3×3 tiled grid showing how the repeat unit tiles. Then an `index.html` gallery is written with all SVGs displayed as cards, scores shown with colour-coded bars.

### Step 8 — JSON response

The full result (suggestions considered, solutions found, scores, file paths) is printed as JSON to stdout.

---

## 4. Module by Module Walkthrough

Read each file in the order given. For each, the goal is stated, then the key things to look for.

### 4.1 `domain/models.py` — the core data types

**Goal:** understand what a "product" is.

A `ProductSet` is the root object. It contains:
- `stones: list[StoneSpec]` — each stone has a `key` (like "A"), `width_mm`, `height_mm`, and a `rotation_policy`
- `joint: JointSpec` — whether there are gaps between stones and how wide
- `hints` — preferred repeat size, flags to force a particular engine
- `inventory` — pallet data (how many of each stone per pallet delivery)

Everything else in the project either produces a `ProductSet` or consumes one.

**Key thing to understand:** the `@model_validator` blocks — these are Pydantic hooks that run extra validation after the object is created (e.g. checking that stone keys in the pallet actually exist in the stone list).

### 4.2 `domain/analysis.py` — engine detection

**Goal:** understand the MODULAR vs COURSED decision.

Read the `analyze_product` function. The logic is:
1. Compute `module = GCD(all widths and heights)`
2. If `module >= 25`, use MODULAR
3. Otherwise, check if all stones share a common width or height → COURSED
4. Otherwise → FALLBACK (can't generate patterns automatically)

The 25 mm threshold is a practical choice — a module smaller than 25 mm would produce grids with thousands of cells, making solving infeasible.

### 4.3 `domain/modular_analysis.py` — converting mm to grid units

**Goal:** understand the `_u` suffix that appears everywhere.

`_u` stands for **units** — positions on the abstract grid. One unit = `module_mm` millimetres.

So a stone that is 330×330 mm with a 165 mm module has `width_u = 2, height_u = 2`. The solver never works in millimetres — it only works in these integer grid units. This is what makes the backtracking solver tractable.

`ModularStone.variants` holds all the orientations a stone can take. If `rotation_policy = "allow"` and the stone is not square, a second variant is added with width and height swapped.

### 4.4 `engines/modular/solver.py` — the backtracking solver

**Goal:** understand how a valid arrangement is found.

Read `solve_modular_rectangle` and then `_backtrack` (the recursive inner function). The algorithm:

1. Build a `board` — a list of `total_cells` booleans, all starting as `False` (empty)
2. Find the first empty cell
3. Try every stone variant that fits at that position
4. Mark the cells that stone would cover as `True`
5. Recurse (repeat from step 2)
6. If a contradiction is reached (no stone fits), undo the last placement and try the next option

This is **backtracking** — a depth-first search over all possible placements. When a solution is found (all cells covered), it is recorded. The solver can return multiple solutions by continuing the search after finding each one.

The `by_cell` dictionary is a pre-computed index: for each cell, which stone variants can cover it (i.e. start at or extend over that cell). This avoids re-checking every possible stone at every step.

### 4.5 `engines/modular/solver_wrapped.py` — toroidal solver

**Goal:** understand why "wrapped" matters.

A plain board has edges. If a stone is placed near the right edge, it just stops there — when you tile the board, the seam at the edge may look bad or misalign.

The toroidal solver treats the board as if it wraps around: the right edge connects to the left edge, and the top edge connects to the bottom edge (like the surface of a donut, which mathematicians call a *torus*). A stone placed at the right edge can "wrap around" and have its right portion appear at the left edge of the next tile. This guarantees the repeat is seamless in all directions.

The wrapping is handled by using modular arithmetic when calculating which cells a stone covers: `x = (x_u + dx) % board_width_u`.

### 4.6 `engines/coursed/solver.py` — the row-based solver

**Goal:** understand the two-stage coursed approach.

Coursed patterns are brick-like: all stones in a row have the same height (the "course height"), and rows are stacked. The solver works in two stages:

**Stage 1 — `solve_coursed_rows`:** Find multiple ways to fill a single row of a given length using backtracking. Each solution is a list of stone placements from left to right, with no gaps.

**Stage 2 — `solve_coursed_supertile`:** Take the row solutions and greedily stack them. For each new row, pick the row arrangement that minimises the number of **shared joints** with the previous row. A shared joint is a vertical seam that lines up between adjacent rows — this is a visual defect in real stone work called "stacking joints".

`cross_tile_shared_joints` counts how many joints align between the *last* row of the tile and the *first* row of the next tile (the seam at the repeat boundary).

### 4.7 `scoring/pattern_score.py` — rating quality

**Goal:** understand what each score measures and how the composite is formed.

Read the six score functions and then the `_modular_composite_score` weights.

| Score | Measures | Higher = better |
|-------|----------|-----------------|
| `seam_score` | How scattered the vertical/horizontal cuts are. Penalises full-length straight cuts through the board and long unbroken runs of aligned joints | No long continuous straight lines |
| `balance_score` | Shannon entropy of stone usage. Are all stone types used roughly equally? | Even mix of stone types |
| `structure_score` | How different each row's seam pattern is from the other rows. Are the seam patterns varied? | Each row looks different |
| `diversity_score` | What fraction of available stone types are actually used | All stones in the set appear |
| `size_score` | How close the repeat unit area is to the preferred maximum. Smaller is better (less material per tile) | Compact repeat unit |
| `pallet_score` | How well the usage counts match the pallet delivery ratios (optional, only when inventory data is present) | Pattern uses exactly what ships on one pallet |

The composite score is a **weighted sum** of the individual scores. The weights differ between modular and coursed, and also shift when pallet data is available.

### 4.8 `render/svg.py` — drawing patterns

**Goal:** understand how an SVG is built.

SVG is a text-based image format — the file is just XML. The renderer builds a list of strings (`parts`) and joins them at the end. For each stone placement, it adds a `<rect>` element with position, size, fill colour, and stroke. Labels are `<text>` elements centred on each stone.

The renderer tiles the repeat unit N×M times (default 3×3) by offsetting each tile by `tx * super_w` and `ty * super_h`. Each tile gets a different colour from `_TILE_FILLS` so you can see the repeat boundary visually.

`write_modular_wrapped_svg` adds a `<clipPath>` so stones that wrap around the edge don't bleed outside the canvas.

### 4.9 `render/html_gallery.py` — the gallery page

**Goal:** understand how the gallery works.

The gallery is pure inline HTML with no external dependencies. `_card(rank, svg_filename, dims, score)` generates one card as an HTML string. `_render_gallery` wraps all cards in a flex-wrap container. The SVG files are referenced by filename only (relative link), so the HTML and SVGs must stay in the same directory.

Score bars are created with two nested `<div>` elements — an outer grey track and an inner coloured fill whose width is set as a CSS percentage.

### 4.10 `application/search_patterns.py` — the full pipeline

**Goal:** see how all the pieces connect.

Read `search_coursed_patterns` first (it's simpler). The function:
1. Calls `suggest_coursed_dimensions` to get candidate dimensions
2. Loops over suggestions, calling `solve_coursed_supertile` for each
3. Scores each result with `score_coursed_supertile`
4. Collects all `CoursedSearchHit` objects
5. Sorts by composite score, deduplicates, then runs diversity-aware selection
6. Optionally writes SVGs and the HTML gallery
7. Returns a `SearchCoursedPatternsResponse`

The **diversity-aware selection** (function `_select_diverse_coursed_hits`) is a greedy algorithm: it picks solutions one at a time, and for each candidate applies a penalty proportional to its similarity to already-selected solutions. This means the returned set is diverse, not just the top 6 variations of the same layout.

### 4.11 `cli.py` — the command-line interface

**Goal:** understand how commands are defined.

Typer is a library that turns Python functions into CLI commands. Each `@app.command(...)` decorated function becomes a subcommand. Arguments decorated with `typer.Option(...)` become `--flag-name` style CLI flags.

The CLI functions do almost nothing themselves — they just parse arguments, create an Options object, call the application function, and print the result as JSON.

---

## 5. The Maths Behind It

### 5.1 Greatest Common Divisor (GCD)

The **GCD** of two numbers is the largest number that divides both evenly.

Example: `GCD(165, 330) = 165` because 165 divides 165 once (165×1) and divides 330 twice (165×2).

The project uses `gcd_many` which extends this to a whole list using a technique called **reduce**: apply GCD pairwise, left to right:
```
GCD(165, 330, 495) = GCD(GCD(165, 330), 495) = GCD(165, 495) = 165
```

**Why it matters:** The GCD of all stone dimensions gives the smallest unit grid that all stones snap onto. This is what makes the backtracking solver finite and fast — instead of working in millimetres (potentially millions of cells), it works on a grid with a manageable number of cells.

### 5.2 Modular arithmetic (the `%` operator)

`x % n` gives the remainder when `x` is divided by `n`. Examples: `7 % 3 = 1`, `6 % 3 = 0`, `0 % 3 = 0`.

**Why it matters in the toroidal solver:** to make a board wrap around, every coordinate is taken modulo the board size:
```python
x = (x_u + dx) % board_width_u
```
If `x_u = 3`, `dx = 2`, and `board_width_u = 4`, then `x = 5 % 4 = 1` — the stone wraps to column 1 instead of going off the edge. This is the core of the toroidal trick.

### 5.3 Backtracking (constraint satisfaction)

Backtracking is a structured trial-and-error search. It works by:
1. Making a choice (place a stone somewhere)
2. Checking if the choice is still consistent (no overlaps, still possible to fill the rest)
3. If consistent, make the next choice (recursion)
4. If inconsistent, **undo** the last choice and try the next option

The key insight is **pruning**: when you can detect early that a partial solution cannot possibly be completed (e.g. a remaining gap is too small for any remaining stone), you don't need to explore that branch further. This is what makes backtracking much faster than brute-force enumeration.

In this code, the pruning is: if the remaining gap can't fit even the smallest stone, return early. The `require_all_stones` check is another pruner: if the remaining space is smaller than the minimum needed to include all unused stone types, abandon this branch.

### 5.4 Shannon Entropy (the balance score)

Shannon entropy is a measure of how "spread out" a distribution is. For a set of counts:

```
H = -Σ p_i * log(p_i)
```

where `p_i` is the fraction of total stones that are type `i`, and the sum is over all stone types.

- If all stones are the same type: H = 0 (minimum, worst balance)
- If all stone types are used equally: H = log(n) (maximum, best balance)

The score normalises this: `balance_score = 100 × (H / log(n))`. At 100, every stone type appears exactly as often as every other.

**Example with 3 stone types:**
- Usage [10, 10, 10]: H = -3 × (0.333 × log(0.333)) = log(3) → score 100
- Usage [28, 1, 1]:  H = much smaller → score near 0

### 5.5 Seam scoring

A "seam" is a straight line across the board where two stones meet edge-to-edge. Seams that run the full width or full height of the board are visually ugly (a continuous crack). The seam score penalises:

1. **Full cuts:** a line of joints that spans the entire board width or height without interruption
2. **Long runs:** how many consecutive cells in a row share an edge between different stones (a long unbroken line)
3. **Repeated seam patterns:** if multiple rows have identical joint positions, the eye sees a grid

Each of these is measured, penalised proportionally, and combined.

### 5.6 Scoring weights and the composite

The composite score is a weighted average:

**Without pallet data (modular):**
```
composite = 0.14×size + 0.08×diversity + 0.32×seam + 0.18×balance + 0.28×structure
```

**With pallet data (modular):**
```
composite = 0.12×size + 0.08×diversity + 0.26×seam + 0.14×balance + 0.20×structure + 0.20×pallet
```

The seam and structure scores get the highest weights because they are what makes a pattern visually interesting or bad. Pallet alignment gets a large weight when present because it directly affects material waste in real projects.

### 5.7 Similarity and diversity-aware selection

When you have many candidate patterns, simply picking the top 6 by score might give you 6 patterns that all look nearly identical. The diversity-aware selector avoids this using a **greedy penalty** approach:

1. Start with an empty "selected" list
2. For each remaining candidate, compute its maximum similarity to anything already selected
3. Subtract `18 × similarity` from its score (penalty)
4. Pick the candidate with the highest adjusted score
5. Add it to "selected", repeat

Similarity is measured using a **Jaccard-like index**: the intersection of two sets divided by their union. Sets used: usage counts, board dimensions, placement fingerprints.

---

## 6. Suggested Study Plan

Work through this in order. Each step has a goal and a concrete thing to do.

---

### Week 1 — Python foundations

**Goals:** be comfortable reading and running Python files, understand imports and Pydantic.

1. Read [The Python Tutorial chapters 3–5](https://docs.python.org/3/tutorial/): basic types, lists, dicts, loops, functions.
2. Read [chapter 9](https://docs.python.org/3/tutorial/classes.html) for classes.
3. Look up "Pydantic v2 models" — 15 minutes of reading the official docs.
4. **Exercise:** open `src/paver_patterns/domain/models.py`. For each class, write a sentence in plain English saying what it represents in the real world.
5. **Exercise:** open `src/paver_patterns/catalog/fixtures/modular_demo_01.json`. Map each JSON key to the corresponding Python class and field.

---

### Week 2 — Product → Engine detection

**Goals:** trace the path from a JSON file to an engine decision.

1. Read `catalog/loader.py` — how does a JSON file become a `ProductSet`?
2. Read `domain/analysis.py` — understand `analyze_product`. Trace it manually for both demo fixtures.
3. Read `utils/math_utils.py` and look up GCD if unfamiliar.
4. **Exercise:** compute GCD by hand for `coursed_demo_01.json`'s stone dimensions. What engine does it select and why?
5. **Exercise:** run `paver-patterns inspect src/paver_patterns/catalog/fixtures/modular_demo_01.json` and read the output. Then run it for the coursed fixture. Confirm the results match your manual calculations.

---

### Week 3 — The modular solver

**Goals:** understand backtracking and the grid unit system.

1. Read `domain/modular_analysis.py`. Make sure you understand what `width_u` / `height_u` are and why we convert from mm.
2. Read `engines/modular/solver.py`. Focus on the `_backtrack` inner function. Draw a small 2×2 grid on paper and trace the algorithm by hand with one stone type (a 1×1 unit stone). How many solutions are there?
3. Read `engines/modular/solver_wrapped.py`. Compare `_backtrack_wrapped` to `_backtrack`. What is different?
4. **Exercise:** run `paver-patterns solve-modular src/paver_patterns/catalog/fixtures/modular_demo_01.json --width-u 2 --height-u 2 --svg-out /tmp/test.svg` and open the SVG. Does the result match what you expected?
5. **Exercise:** read the modular arithmetic section in Part 5. Then explain to yourself (or to someone else) in one paragraph why `% board_width_u` is all you need to make a board wrap around.

---

### Week 4 — The coursed solver

**Goals:** understand row-filling and the joint minimisation strategy.

1. Read `domain/coursed_analysis.py`.
2. Read `engines/coursed/solver.py`. Read `solve_coursed_rows` first, then `solve_coursed_supertile`.
3. **Exercise:** run `paver-patterns solve-coursed-row src/paver_patterns/catalog/fixtures/coursed_demo_01.json --row-length-mm 990 --max-solutions 4` and read the output. How many distinct row solutions are there? List the joint positions for each.
4. **Exercise:** run `paver-patterns solve-coursed ... --row-count 4` and look at `shared_joints_with_previous` for each row. Can you see the greedy strategy working — later rows have fewer shared joints?

---

### Week 5 — Scoring

**Goals:** understand every score and be able to predict which patterns should score higher.

1. Read `scoring/pattern_score.py` top to bottom.
2. Read the maths section in Part 5 covering Shannon entropy and seam scoring.
3. **Exercise:** given two patterns — one where stone A is used 28 times and stone B once, and another where each is used 15 times — compute the `balance_score` by hand using the entropy formula.
4. **Exercise:** run a search and look at the JSON output. For the top-ranked result, read all the individual scores. Do they make sense given what the SVG looks like?
5. **Exercise:** find a result where the seam score is low (bad). Open the SVG. Can you see the long straight cut lines that caused it?

---

### Week 6 — Rendering and the full pipeline

**Goals:** understand the visualisation layer and be able to trace a full search end to end.

1. Read `render/svg.py`. The three functions are: flat modular, coursed, wrapped modular. Compare them — what's different about each?
2. Read `render/html_gallery.py`. How does a card get built? What is the `_bar` function doing visually?
3. Read `application/search_patterns.py` and `application/search.py`.
4. **Exercise:** run `paver-patterns search src/paver_patterns/catalog/fixtures/modular_demo_01.json --svg-out-dir /tmp/gallery && open /tmp/gallery/index.html`. You now have a working gallery from the demo fixture. Read through the JSON output in the terminal alongside the gallery page.
5. **Exercise:** modify `_TILE_FILLS` in `render/svg.py` to use your own colour palette and re-run. See the results.

---

### Week 7 — Adding a real product fixture

**Goals:** own the whole pipeline by adding a new fixture from scratch.

1. Look up a real stone product from a manufacturer website. Find three stone sizes in the same product family (they should share a common module).
2. Copy `modular_demo_01.json` and fill in real dimensions, a realistic pallet ratio, and a `preferred_repeat_max_width_mm` of around 1000–1200 mm.
3. Run `paver-patterns inspect` to confirm the engine detects it correctly.
4. Run `paver-patterns search` with SVG output and open the gallery.
5. If no patterns are found, read the error — does the solver say no solution exists? Try a larger max width. If the module is wrong, recalculate GCD of your dimensions.

---

### Maths deeper dives (optional, any order)

These are not required to work on the project, but will help you make good decisions about scoring weights, solver behaviour, and pattern quality.

- **GCD and number theory basics** — Khan Academy "Factors and multiples" section
- **Constraint satisfaction problems (CSP)** — search "N-Queens backtracking explained" on YouTube, it's the same algorithm structure as this solver
- **Information theory / Shannon entropy** — 3Blue1Brown "Information entropy" video on YouTube (excellent visual explanation)
- **Tile theory** — search "Wang tiles" and "periodic tiling" if you want to understand why the toroidal model is the correct one for infinite tiling
- **SVG format** — read the [MDN SVG tutorial](https://developer.mozilla.org/en-US/docs/Web/SVG/Tutorial). Understanding `<rect>`, `<text>`, `<clipPath>` is all you need

---

## Quick reference: key files to know cold

| File | Why it matters |
|------|---------------|
| `domain/models.py` | Every piece of data in the system starts here |
| `domain/analysis.py` | The engine selection decision |
| `engines/modular/solver_wrapped.py` | The core algorithm for the primary use case |
| `engines/coursed/solver.py` | The core algorithm for the brick-like case |
| `scoring/pattern_score.py` | Defines what "good" means — the most business-critical file |
| `application/search_patterns.py` | The full pipeline in one place |
| `application/types.py` | The public API surface |
| `cli.py` | How users actually interact with everything |

---

## Glossary

| Term | Meaning |
|------|---------|
| Module (`module_mm`) | The GCD of all stone dimensions — the grid unit size in millimetres |
| Unit (`_u` suffix) | A position or size expressed in grid units (not mm) |
| Supertile | The complete repeat unit — the pattern that tiles infinitely |
| Toroidal / wrapped | A board that wraps around at its edges like a donut surface |
| Course | A single horizontal row of stones in a coursed pattern |
| Joint | The gap between two adjacent stones (also used for the line/seam itself) |
| Seam | A straight line of aligned joints running across the board |
| Full cut | A seam that spans the entire width or height of the supertile |
| Pallet ratio | The proportion of each stone type delivered together in one pallet |
| Backtracking | A depth-first search algorithm that undoes choices when it reaches a dead end |
| Shannon entropy | A mathematical measure of how evenly distributed a set of counts is |
| Jaccard similarity | A way to measure overlap between two sets: `|A ∩ B| / |A ∪ B|` |
| Composite score | The weighted sum of all individual dimension scores, scaled 0–100 |
