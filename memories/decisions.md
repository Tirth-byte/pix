# Starter Decisions

- Record only decisions that materially affect future implementation or maintenance.
- Include the date, the decision, and a brief rationale in each new entry.
- Prefer updating an existing decision entry when replacing prior guidance instead of duplicating it.

## 2026-12-23 — Map-scoped hybrid categorical palette extension

- Kept `EDITORIAL.palette` and `MIDNIGHT.palette` unchanged (8 entries) in `src/pix/themes.py` so Flow and Hierarchy outputs remain untouched during release readiness.
- Replaced modulo palette wrapping in `src/pix/maps.py` with a private helper (`_assign_category_colors`) that preserves `theme.palette[:8]`, adds 4 curated overflow colors per built-in theme (12 curated total), validates/deduplicates custom palettes, and generates deterministic CIELAB max-min-distance overflow colors with a `UserWarning` when overflow generation is required.
- Note: `src/pix/flow.py:148` and `src/pix/hierarchy_render.py:191` still wrap modulo `len(style.palette)` and are recorded in `playground/reports/issues.md` for separate investigation.

## 2026-12-23 — Measured two-pass categorical legend layout (GEO-1)

- Categorical maps measure and right-anchor `fig.legend` inside `right_margin = 0.97` before placing labels (`src/pix/geo_render.py`), then check both callout text bounds and leader `LineString`s against the padded legend bbox (`src/pix/geo_labels.py`).
- Reflow runs at most 2 bounded closed-form iterations only when a collision or legend overlap is measured, preserving non-colliding categorical layouts (`4:3`, `16:9`) and all numeric maps unchanged (`GEO-3` tracks the `0.0002` `S08 (9.5, 9.5)` numeric colorbar touch separately).

## 2026-12-23 — WCAG contrast selection and composited halos (GEO-2)

- Replaced the fixed `luminance < 0.40` threshold in `src/pix/geo_labels.py` with WCAG 2.x relative-luminance contrast-ratio selection between existing `#FFFFFF` and `#18222B` inks against sRGB source-over composited fills over `theme.background`.
- Kept `0.9 pt` fill-colored stroke halos (now using the composited opaque RGB) to protect labels crossing boundary lines without adding visible noise inside solid polygons.
- Known limit: `#5C8F7B` (`4.35:1`), `#B85F70` (`4.28:1`), and `#4D898C` (`4.05:1`) on `EDITORIAL` remain below `4.5:1` with either existing ink because theme colors were preserved unchanged.

## 2026-12-23 — Unified numeric colorbar obstacle reflow (GEO-3)

- Reused `GEO-1`'s `obstacle_px` + bounded 2-pass `_measure_reflow_width_px()` mechanism for numeric colorbars in `src/pix/geo_render.py`, measuring the full `cax.get_tightbbox` footprint (bar, ticks, tick labels, scientific offset text, and unit title).
- Kept `guide_bounds = cax.get_position().bounds` for API/test continuity while clearing callouts and leaders against the full tight footprint.