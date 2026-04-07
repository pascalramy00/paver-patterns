# Roadmap

## Status legend
- [x] done
- [-] in progress / uncommitted work exists
- [ ] planned

---

## Engines

### Modular
- [x] Grid solver (backtracking, all-stone coverage)
- [x] Wrapped / toroidal solver (wrap-around placement)
- [x] Deduplication (translation-invariant canonical signature)

### Coursed
- [x] Row solver (fixed-length row composition)
- [x] Supertile solver (multi-row stacking)

---

## Scoring

- [x] Seam score (full cuts, run ratios, repeated seam patterns)
- [x] Balance score (Shannon entropy over stone usage)
- [x] Structure score (row/column pattern uniqueness)
- [x] Size score (proximity to preferred repeat dimensions)
- [x] Diversity score (fraction of stone types used)
- [x] Pallet alignment score (mixed-pallet inventory fit)
- [-] Wrapped-specific scoring (wrapped placement ratio, cyclic structure)
- [ ] Coursed parity: seam repeat penalty equivalent to modular

---

## Dimension suggestion

- [x] Modular dimension suggestion (aspect, size, inventory fit)
- [x] Wrapped modular dimension suggestion (torus balance, wrap-friendly scores)
- [x] Coursed dimension suggestion
- [ ] Wrapped coursed (if family is added)

---

## Application / search workflows

- [x] `search_modular_patterns` — suggest → solve → score → rank → export SVG
- [x] `search_wrapped_modular_patterns` — same pipeline for toroidal patterns
- [x] `search_coursed_patterns` — suggest → solve → score → rank
- [ ] Batch / catalog search — run all fixtures in one pass, produce ranked summary
- [ ] Cross-pattern comparison — rank modular vs. wrapped results for the same product

---

## Catalog

- [x] Fixture format (JSON product specs)
- [x] Demo fixtures (modular, coursed)
- [ ] More product fixtures
- [ ] Catalog index / loader utility

---

## Rendering

- [x] SVG export for modular (multi-tile repeat)
- [x] SVG export for wrapped modular
- [ ] SVG export for coursed supertiles
- [ ] HTML gallery output (multiple patterns side-by-side)

---

## CLI

- [x] `inspect` — detect engine type
- [x] `solve-modular`, `solve-coursed`, `solve-modular-wrapped`
- [x] `suggest-modular-dimensions`, `suggest-coursed-dimensions`
- [x] `search-modular`, `search-modular-wrapped`, `search-coursed`
- [ ] `search` — unified entry point that auto-selects engine
- [ ] `catalog search` — batch search across all fixtures

---

## Longer-term

- [ ] REST API / web interface
- [ ] New engine family: herringbone / diagonal layouts
- [ ] Constraint: respect directional laying patterns (stone orientation hints)
- [ ] Export: DXF / production-ready format
