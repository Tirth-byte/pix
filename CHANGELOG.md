# Changelog

All notable changes to Pix (`pixcharts`) are documented in this file.

## v0.4.0 — 2026-12-23

Visual quality, cartographic labeling, and hierarchy containment release (existing `v0.3.0` tag unchanged).

### Geographic engine improvements (Stage 1)
- **Complete-label mode (`label_mode="all"`)**: Added validated `label_mode` (`"smart"`, `"all"`, `"none"`) to `px.map()` identifying all 36 India states and union territories with strict polygon containment, balanced wrapping, consistent `name + value/category` display, locator dots for tiny regions/callouts, and actionable `UserWarning`s naming omitted regions and recommended figure sizes when space is insufficient.
- **Proximity & cost-based crossing-free routing**: Replaced equal-count lane rebalancing with general ray-cast routing prioritizing coastal exposure, foreign-land traversal length, leader length, and detached-island clearance (preventing mainland leaders such as Andhra Pradesh from crossing Andaman and Nicobar Islands). Eliminated leader-to-leader crossings (`0`) and leader-to-internal-text intersections (`0`) across all verified layouts via asymmetric vertical packing, 2-opt Euclidean uncrossing, and bounded internal-label relocation/promotion.
- **Header/footer clearance & composition**: Pre-measured title, subtitle, missing legend, source, and boundary note obstacles; reduced complete-mode horizontal margins so India renders larger; tucked colorbar/legend snug beside the right callout lane; improved secondary callout contrast and added subtle stone/slate hairline borders for pale regions.
- **WCAG AA contrast across all built-in map colors**: Updated `DARK_INK` from `#18222B` to `#0B0E13` without altering any palette color — all 12 Editorial and 12 Midnight categorical fills now achieve `>= 4.54:1` contrast (Editorial min `#687887` `4.54:1`; `#5C8F7B` `5.31:1`, `#4D898C` `4.94:1`, `#B85F70` `4.60:1`; Midnight min `5.04:1`).
- **Corrected upstream boundary provenance**: Updated `src/pix/data/INDIA_ADM1_METADATA.md`, `BOUNDARY_VERSION`, and footer metadata to `IND-ADM1-1811400` (`source updated 2023-01-19; build 2023-12-12`), documenting the upstream `boundaryYear: 2011` mismatch and coastal/island area differences relative to GoI official figures.

### Hierarchy engine improvements (Stage 2)
- **Sunburst curved-wedge containment (`H-01`)**: Replaced axis-aligned bounding-box checks with dense-sampled rotated-edge containment inside actual rendered `Wedge` geometry (both inner/outer radii and angular bounds). Added clean 2-line wrap/tangential fallbacks for wide side sectors and deterministic radial probing plus metric wrapping for Ring 0 parent values (`Analytics`, `Corporate Functions`, `Cloud Platforms`, `Core Platform`).
- **Treemap divider clearance (`H-02`)**: Added subtle fill-matched protective label shields behind editorial treemap primary parent label blocks so child separator lines do not cut through parent names or values, preserving exact proportional rectangle geometry.
- **Classic treemap measured spacing (`H-03`)**: Measured headings/notes before adjusting `top_edge`, replaced fixed `figsize[1] * 72` offsets and character guesses with real renderer metrics, anchored values cleanly below measured `name_bounds.y0`, and prevented parent/child and name/value overlaps.

### Regenerated gallery & regression coverage
- **Performance optimization**: Eliminated expensive `shapely.buffer()` calls via union-find distance connectivity and exact detached-island distance checks, plus bounded artist-free text-measurement and geometry caches — cutting `NUM36 ALL` warm render time from `11.05s → 0.74s` (`1.08s` cold) and `CAT36 ALL` from `11.32s → 0.83s` (`0.84s` cold) with identical placement metrics.
- **Automatic rendering feedback**: Added zero-dependency, opt-out (`progress=False`) stage-based progress reporting with elapsed time across `px.flow()`, `px.hierarchy()`, `px.map()`, and `Chart.save()` (silent in non-interactive environments, in-place updates in terminals/Jupyter notebooks, nested-suppression and write-failure safe).
- Regenerated README gallery assets (`assets/`) using the updated engines (`label_mode="all"` on India maps).
- Added 28 new regression tests across `tests/test_maps.py`, `tests/test_hierarchy.py`, and `tests/test_progress.py` (201 total).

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
