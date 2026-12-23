# Changelog

All notable changes to Pix (`pixcharts`) are documented in this file.

## v0.3.0 — 2026-12-23

Initial public release candidate of **Pix** — *Beautiful data. Simply visualized.*  
Distributed on PyPI as `pixcharts`; imported as `import pix as px`.

### Included engines
- **Flow (`px.flow`)**: Deterministic DAG Sankey diagrams with automatic longest-path layering, weighted barycentric crossing reduction, conserved node/ribbon geometry, duplicate edge aggregation, and collision-resolved labels.
- **Hierarchy (`px.hierarchy`)**: Squarified treemaps and proportional radial sunbursts supporting `leaf` and `total` value modes, multiple presentation styles (`classic`, `story`, `minimal`, `editorial`, `detailed`), measured typography, optional summaries, and exterior callouts.
- **Geographic (`px.map`)**: Offline India ADM1 state/union-territory choropleths (36 features, Albers equal-area projection, automatic numeric/categorical detection, alias normalization, distinct missing-region styling, and measured internal/callout labels).
- **Shared export & themes**: `show()` and `.png`/`.svg`/`.pdf` `save()` support with built-in `editorial` and `midnight` themes.

### Release-readiness fixes included in v0.3.0
- **Categorical map palettes**: Replaced modulo wrapping in `src/pix/maps.py` with a private map-scoped hybrid palette extension preserving `theme.palette[:8]`, adding 4 curated overflow colors per built-in theme (12 curated total), validating/deduplicating custom palettes, and generating deterministic CIELAB max-min-distance overflow colors with `UserWarning` when overflow generation is required.
- **Geographic callout & guide clearance (`GEO-1`, `GEO-3`)**: Measured and right-anchored categorical legends and full numeric colorbar footprints (`get_tightbbox`, including ticks, tick labels, scientific offset text, and unit titles) before label placement, clearing both callout bounding boxes and leader `LineString`s with a bounded 2-pass closed-form reflow while preserving non-colliding layouts.
- **WCAG contrast selection (`GEO-2`)**: Replaced the fixed `luminance < 0.40` threshold in `src/pix/geo_labels.py` with WCAG 2.x relative-luminance contrast-ratio selection against sRGB source-over composited fills, using the composited opaque RGB for the `0.9 pt` border-protecting stroke halo.
- **Pre-release cleanup**:
  - Fixed Matplotlib figure leaks on numeric map validation errors (`vmin > vmax`, invalid `center`, unknown `cmap`).
  - Rejected boolean map values (`bool`, `np.bool_`) consistently with Flow and Hierarchy (`TypeError`).
  - Removed internal phase terminology from public error messages, docs, and examples.
  - Added an explicit `UserWarning` when classic sunburst legends omit top-level categories beyond 8 entries.
  - Moved snapshot-dependent historical comparison scripts to `internal/comparisons/` so all 19 scripts in `examples/` execute independently.
  - Removed redundant `[project.optional-dependencies] pandas` entry from `pyproject.toml`.

### Packaging & licensing
- Renamed PyPI distribution to `pixcharts` while keeping `import pix as px`.
- Added MIT `LICENSE` (Copyright (c) 2026 Tirth Kavar) for original Pix software.
- Preserved separate **CC BY 2.5 IN** attribution and non-authoritative boundary notice for `src/pix/data/india_adm1.geojson` via `src/pix/data/INDIA_ADM1_METADATA.md` (included in package `license-files`).

### Known limitations
- **Distribution / import namespace**: `pix` is already registered on PyPI (empty `0.1` placeholder with no files). Installing another package that claims `site-packages/pix/` alongside `pixcharts` will conflict.
- **Accessibility**: Distinct colors improve readability but do not guarantee universal color-only separability across all forms of color-vision deficiency. Three Editorial base fills (`#5C8F7B` `4.35:1`, `#B85F70` `4.28:1`, `#4D898C` `4.05:1`) fall below `4.5:1` WCAG AA normal text with either `#FFFFFF` or `#18222B` (all exceed `3.0:1`).
- **Extreme legend overflow (`GEO-4`, deferred)**: Legends exceeding figure width or height emit `UserWarning`s rather than wrapping or splitting into multiple columns.
- **Flow & Hierarchy palette reuse**: Diagrams with >8 nodes or >8 top-level branches cycle through the 8-color theme palette; classic sunburst legends cap at 8 entries with a `UserWarning`.
- **Geographic boundaries**: India ADM1 only; bundled geoBoundaries `gbOpen` geometry (2011 boundary / 2023-12-12 build) is not an official or legally authoritative Survey of India boundary product.
- **Namespace note**: `from pix import map` shadows Python's built-in `map()`; prefer `import pix as px`.
