# Pix Known Issues & Deferred Limitations

> Persistent release-readiness tracker. Unlike `issues.md` (which `playground/run.py` regenerates on every run), this file is maintained manually so future playground runs cannot erase resolved defect history or deferred limitations.

## Resolved Defects

### 09 — India Regional Categories (Category colour collision)
- **Status:** Resolved in `src/pix/maps.py`.
- **Summary:** Replaced modulo palette wrapping with a private map-scoped hybrid palette helper preserving `theme.palette[:8]`, adding 4 curated overflow colors per built-in theme (12 curated total), validating/deduplicating custom palettes, and generating deterministic CIELAB max-min-distance overflow colors with `UserWarning` when overflow generation is required.

### GEO-1 — Northeast callout / categorical legend collision
- **Status:** Resolved in `src/pix/geo_render.py` and `src/pix/geo_labels.py`.
- **Summary:** Measure and right-anchor the categorical legend inside `right_margin = 0.97` before placing labels, check both callout bounding boxes and leader `LineString` intersections against the padded legend box, and run at most 2 bounded closed-form reflow iterations only when overlap is measured.

### GEO-2 — Geographic label text-contrast threshold
- **Status:** Resolved in `src/pix/geo_labels.py` and `src/pix/geo_render.py`.
- **Summary:** Replaced the fixed `luminance < 0.40` threshold with WCAG 2.x relative-luminance contrast-ratio selection against sRGB source-over composited fills over `theme.background`, passing the composited opaque RGB to the `0.9 pt` `withStroke` halo.
- **Residual note (not a WCAG AA claim):** Three `EDITORIAL` base fills remain below `4.5:1` with either `#FFFFFF` or `#18222B` (all `> 3.0:1`): `#5C8F7B` (`4.35:1`), `#B85F70` (`4.28:1`), and `#4D898C` (`4.05:1`). All 12 `MIDNIGHT` fills + `MISSING_DARK` achieve `≥ 4.70:1`.

### GEO-3 — Numeric map colorbar and callout clearance
- **Status:** Resolved in `src/pix/geo_render.py`.
- **Summary:** Reused `GEO-1`'s obstacle detection and bounded 2-pass reflow for numeric colorbars, measuring the complete `cax.get_tightbbox` footprint (bar, ticks, tick labels, scientific offset text such as `1e7`, and unit title).

### Pre-release cleanup (2026-12-23)
- Fixed Matplotlib figure leaks on numeric map validation errors (`vmin > vmax`, invalid `center`, unknown `cmap`).
- Rejected boolean map values consistently with `flow()` and `hierarchy()` (`TypeError`).
- Removed internal `"Phase 3"` terminology from `src/pix/maps.py`, `README.md`, and `examples/geographic_refined.py`.
- Moved historical snapshot-dependent comparison scripts (`hierarchy_contact_sheet.py`, `editorial_hierarchy_comparison.py`) to `internal/comparisons/`.
- Added explicit `UserWarning` when classic sunburst legends truncate top-level categories beyond 8 entries.
- Removed redundant `[project.optional-dependencies] pandas` entry from `pyproject.toml`.

## Deferred / Open Limitations for Initial Release

### GEO-4 — Extreme legend overflow layout (wrapping / multi-column)
- **Severity:** low (deferred)
- **Status:** Open for a future release. Legends exceeding horizontal figure width or vertical figure bounds emit informative `UserWarning`s but do not automatically wrap labels or split into multiple columns.

### Flow & Hierarchy modulo palette reuse (>8 nodes / >8 top-level branches)
- **Severity:** low (deferred)
- **Locations:** `src/pix/flow.py:148`, `src/pix/hierarchy_render.py:191`
- **Status:** Documented for future enhancement. Flow nodes carry direct labels; classic sunburst legends now emit a `UserWarning` when omitting branches beyond 8.

### Minor sunburst curved-wedge label overhang (`H-01`)
- **Severity:** resolved in v0.4.0
- **Status:** Resolved in `src/pix/hierarchy_render.py` via `_text_inside_wedge()` (dense-sampled rotated-edge containment against true curved `Wedge` bounds) plus deterministic radial probing and metric wrapping for Ring 0 parent values.

### Treemap divider interference (`H-02`) & classic treemap text overlap (`H-03`)
- **Severity:** resolved in v0.4.0
- **Status:** Resolved in `src/pix/hierarchy_render.py` via subtle fill-matched parent label shields (`_pix_label_shield`) and renderer-measured classic treemap spacing/collision prevention.

### Stage 1 geographic accuracy, labeling, contrast & island clearance (`G-01`–`G-06`)
- **Severity:** resolved in v0.4.0
- **Status:** Resolved in `src/pix/geo_labels.py`, `src/pix/geo_render.py`, `src/pix/geo_data.py`, `src/pix/maps.py`, and `src/pix/data/INDIA_ADM1_METADATA.md`. All 24 built-in Editorial/Midnight colors achieve `>= 4.54:1` contrast with `#FFFFFF` / `#0B0E13`.

### Pre-publication status
1. **Distribution name:** Resolved — PyPI distribution is `pixcharts` (import namespace remains `import pix as px`).
2. **Package `LICENSE` file:** Resolved — MIT `LICENSE` added (Copyright (c) 2026 Tirth Kavar) with separate CC BY 2.5 IN notice for `src/pix/data/india_adm1.geojson`.
3. **Final distribution build:** Pending `v0.4.0` build and verification (`v0.3.0` tag remains untouched on GitHub).
