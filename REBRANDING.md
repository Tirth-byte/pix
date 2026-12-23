# Pix rebranding verification

## Migration

- Source package moved from `src/vizcraft/` to `src/pix/`.
- Distribution and import name changed to `pix`.
- Public usage is `import pix as px`.
- Project description is **Beautiful data. Simply visualized.**
- Active source, tests, examples, metadata, documentation, resource lookup,
  error text, docstrings, and internal renderer inspection attributes use Pix.
- No compatibility package is required for the former import name.

## Verification

- Before migration: 109 tests passed.
- After editable installation: 109 tests passed.
- After obsolete editable metadata cleanup: 109 tests passed.
- Built `dist/pix-0.3.0.tar.gz` and `dist/pix-0.3.0-py3-none-any.whl`.
- Installed the wheel into a clean virtual environment under `/private/tmp`.
- Confirmed `pix.__file__` resolved inside that environment's `site-packages`.
- Confirmed the former import name had no import specification.
- Loaded all 36 valid India ADM1 geometries from wheel-bundled package data.
- Rendered flow, hierarchy, sunburst, and geographic charts from the wheel.
- Verified PNG, SVG, and PDF exports for flow, hierarchy, and geographic charts.

## Intentional former-name occurrences

The former project name remains only in preserved pre-rename evidence:

- `outputs/hierarchy_final/CRAFTSMANSHIP.md`, explicitly marked historical.
- Pre-rename SVG files under `outputs/editorial_precision_3_1/`,
  `outputs/hierarchy_final/`, and `outputs/geographic_phase_3/` where the old
  name is embedded in rendered source text or SVG metadata.

These artifacts are retained to satisfy the requirement not to delete final or
historical visualization evidence. They are not imported, packaged, or used by
the active Pix implementation.

## Publishing conflict

The `pix` distribution name is already registered on PyPI. This local
university project does not claim that existing distribution and was not
published or uploaded by this migration.

