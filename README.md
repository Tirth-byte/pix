<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/pix-banner.png" alt="Pix — Beautiful data. Simply visualized." width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-315F78?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/version-0.4.0-5C8F7B?style=flat-square" alt="Version 0.4.0">
  <img src="https://img.shields.io/badge/license-MIT-C96F55?style=flat-square" alt="MIT License">
  <img src="https://img.shields.io/badge/PyPI-pixcharts%20(pending)-687887?style=flat-square" alt="PyPI package pixcharts (release pending)">
</p>

**Pix** is a Python visualization library for publication-quality **Sankey flows**, **proportional treemaps and sunbursts**, and **offline India state/union-territory choropleths**. Built on Matplotlib with deterministic layouts, measured typography, and curated light and dark themes, Pix turns structured data into crisp static graphics without boilerplate styling.

- **One concise API** — `px.flow()`, `px.hierarchy()`, and `px.map()` all return a `Chart` with `show()` and `.png` / `.svg` / `.pdf` `save()`.
- **Exact, deterministic geometry** — conserved Sankey ribbon widths, zero-overhead squarified treemaps, proportional sunburst sectors, and equal-area Albers India projections.
- **Readable by default** — renderer-measured text fitting, WCAG-based ink contrast selection, collision-resolved labels, and bounded dynamic guide clearance.
- **Offline-ready** — bundled India ADM1 geometry means geographic charts require no network access or external tile servers.

> **Package & import name:** Pix is distributed as **`pixcharts`** and imported as **`import pix as px`** (because `pix` is already registered on PyPI as an empty `0.1` placeholder). All chart datasets shown below are explicitly labelled illustrative or synthetic.

---

## Gallery

<table>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_energy_flow_editorial.png" alt="Illustrative national energy balance Sankey flow in Editorial theme">
      <br><sub><b>Energy flow (Editorial)</b> — Multi-layer Sankey with conserved ribbon widths.</sub>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_revenue_flow_midnight.png" alt="Illustrative SaaS revenue allocation Sankey flow in Midnight theme">
      <br><sub><b>Revenue allocation (Midnight)</b> — Dark-theme financial flow.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_budget_treemap_editorial.png" alt="Company operating budget treemap in Editorial presentation">
      <br><sub><b>Operating budget treemap</b> — Exact-area overlay labels with percentages.</sub>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_portfolio_sunburst_midnight.png" alt="Product portfolio revenue sunburst in Midnight theme">
      <br><sub><b>Portfolio sunburst (Midnight)</b> — Center total with exterior callout fallback.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_india_numeric_editorial.png" alt="Numeric India choropleth map with aligned northeast callouts">
      <br><sub><b>Numeric India choropleth</b> — All 36 states/UTs with colorbar clearance.</sub>
    </td>
    <td width="50%">
      <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_india_categorical_editorial.png" alt="Categorical India choropleth map with 9 distinct classes">
      <br><sub><b>Categorical India choropleth</b> — 9 distinct classes with legend clearance.</sub>
    </td>
  </tr>
</table>

---

## Installation

Pix requires **Python 3.10+**.

```bash
pip install pixcharts
```

From a local checkout (editable install):

```bash
git clone https://github.com/Tirth-byte/pix.git
cd pix
python -m pip install -e .
```

With test dependencies:

```bash
python -m pip install -e '.[dev]'
```

Core dependencies (`numpy`, `matplotlib`, `pandas`, `geopandas`, `shapely`, `pyproj`) are installed automatically.

---

## Quick Start

```python
import pix as px

# 1. Sankey flow
px.flow(
    sources=["Income", "Income", "Savings"],
    targets=["Expenses", "Savings", "Investments"],
    values=[60_000, 40_000, 25_000],
    title="Personal Finance Flow",
).save("finance.png")

# 2. Hierarchical treemap
px.hierarchy(
    ids=["company", "platforms", "services"],
    labels=["Company", "Digital Platforms", "Business Services"],
    parents=[None, "company", "company"],
    values=[0, 120, 80],
    type="treemap",
    presentation="editorial",
    title="Company Revenue",
).save("revenue.svg")

# 3. Offline India choropleth
px.map(
    {"Gujarat": 85, "Maharashtra": 65, "Rajasthan": 40, "Kerala": 95},
    region="india",
    title="State-wise Comparison",
    unit="index",
).save("india.pdf")
```

Every engine returns a `Chart` exposing `chart.figure` (alias `chart.fig`), `chart.show()`, and `chart.save(filename, dpi=300)`.

---

## Flow Visualization

`px.flow()` renders proportional Sankey diagrams from `sources`, `targets`, and `values` sequences or from a DataFrame-like object. Inputs are validated as finite, nonnegative DAGs (cycles and self-loops raise explicit errors). Duplicate `(source, target)` edges are aggregated in first-seen order. Node heights reflect `max(inflow, outflow)` so sources, sinks, and imbalances stay visible.

```python
import pix as px

chart = px.flow(
    sources=[
        "Solar", "Wind", "Hydro", "Natural Gas", "Nuclear",
        "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid",
        "Natural Gas",
    ],
    targets=[
        "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid",
        "Industry", "Buildings", "Transport", "Grid Losses",
        "Direct Heat",
    ],
    values=[36, 30, 22, 42, 18, 54, 62, 24, 8, 28],
    title="Illustrative national energy balance",
    subtitle="Synthetic annual energy flow · terawatt-hours (TWh)",
    value_format=lambda v: f"{v:,.0f} TWh",
    theme="editorial",
    figsize=(11.6, 6.2),
)
chart.save("energy_flow.png")
```

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_energy_flow_editorial.png" alt="Illustrative national energy balance" width="94%">
</p>

DataFrame input uses `source`, `target`, and `value` column names by default:

```python
import pandas as pd
import pix as px

df = pd.DataFrame({
    "from": ["Annual Revenue", "Annual Revenue", "Gross Margin", "Gross Margin"],
    "to": ["Cost of Delivery", "Gross Margin", "Engineering", "Operating Profit"],
    "amount": [280, 640, 230, 125],
})
px.flow(df, source="from", target="to", value="amount", theme="midnight").save("revenue_df.png")
```

Inspect computed node and edge coordinates via `chart.layout`.

---

## Hierarchy Visualization

`px.hierarchy()` renders deterministic **treemaps** (`type="treemap"`) and **sunbursts** (`type="sunburst"`) from parent–child arrays or a DataFrame with `id`, `parent`, `label`, and `value` columns.

Two explicit value policies prevent silent double-counting:
- `value_mode="leaf"` (default): only leaves carry values; internal node inputs must be `0` and are computed from descendants.
- `value_mode="total"`: every internal node carries an explicit total that must equal the sum of its children.

### Treemap (Editorial presentation)

```python
import pix as px

chart = px.hierarchy(
    ids=[
        "budget",
        "eng", "gtm", "ops",
        "platform", "ai", "security",
        "sales", "marketing", "support",
        "people", "finance", "facilities",
    ],
    labels=[
        "Operating Budget",
        "Product & Engineering", "Commercial", "Operations",
        "Platform Systems", "Applied Research", "Security & Trust",
        "Enterprise Sales", "Brand & Demand", "Customer Support",
        "People & Talent", "Finance & Legal", "Facilities",
    ],
    parents=[
        None,
        "budget", "budget", "budget",
        "eng", "eng", "eng",
        "gtm", "gtm", "gtm",
        "ops", "ops", "ops",
    ],
    values=[0, 0, 0, 0, 38, 22, 14, 24, 15, 11, 9, 8, 6],
    type="treemap",
    presentation="editorial",
    value_format=lambda v: f"${v:,.0f}M",
    title="Company operating budget",
    subtitle="Illustrative FY2026 allocation · synthetic USD millions",
    source="Illustrative synthetic dataset",
    figsize=(11.4, 6.8),
)
chart.save("budget_treemap.png")
```

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_budget_treemap_editorial.png" alt="Company operating budget treemap" width="94%">
</p>

### Sunburst (Editorial presentation)

```python
import pix as px

chart = px.hierarchy(
    ids=[
        "uni",
        "eng", "sci", "hum", "bus",
        "cs", "mech", "elec",
        "bio", "phys",
        "econ", "hist",
        "fin", "mgmt",
    ],
    labels=[
        "University",
        "Engineering", "Sciences", "Humanities", "Business",
        "Computer Science", "Mechanical", "Electrical",
        "Biology", "Physics",
        "Economics", "History",
        "Finance", "Management",
    ],
    parents=[
        None,
        "uni", "uni", "uni", "uni",
        "eng", "eng", "eng",
        "sci", "sci",
        "hum", "hum",
        "bus", "bus",
    ],
    values=[0, 0, 0, 0, 0, 1420, 780, 640, 690, 410, 480, 320, 510, 390],
    type="sunburst",
    presentation="editorial",
    value_format=lambda v: f"{v:,.0f}",
    center_text="Students",
    title="Enrollment across academic divisions",
    subtitle="Illustrative undergraduate headcount · synthetic data",
    source="Illustrative synthetic dataset",
    figsize=(9.6, 8.2),
)
chart.save("university_sunburst.png")
```

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_university_sunburst_editorial.png" alt="University enrollment sunburst" width="76%">
</p>

Labels are measured against the active Matplotlib backend and intentionally suppressed where readable text cannot fit; adjust density with `detail="minimal" | "balanced" | "detailed"` or `label_mode="smart" | "all" | "none"`.

---

## Geographic Visualization

`px.map()` renders offline choropleths for **India's 36 states and union territories** using an Albers equal-area projection and bundled geoBoundaries geometry (`src/pix/data/india_adm1.geojson`).

- Accepts a `dict` (mapping), `pandas.DataFrame` (default columns `state`, `value`), or CSV file path.
- Auto-detects `kind="numeric"` vs `kind="categorical"` (override explicitly with `kind=`).
- Normalizes names case-, punctuation-, and Unicode-insensitively, including common aliases (`Orissa` → `Odisha`, `Pondicherry` → `Puducherry`, `Uttaranchal` → `Uttarakhand`, ISO codes like `IN-DL`).
- Rejects duplicate normalized regions, unknown names (pass `unknown="warn"` to skip with a warning), and booleans (`TypeError`).
- Keeps numeric `0` on the color scale while missing regions render with a distinct neutral fill.
- Dynamically reserves measured space for legends, full colorbar footprints (ticks, scientific offset text, and unit titles), and aligned callout columns with leader-line collision checks.

### Categorical map (9 classes with curated overflow)

```python
import pix as px

regions = {
    "Andhra Pradesh": "Coastal network", "Assam": "Eastern network",
    "Bihar": "Eastern network", "Chhattisgarh": "Central network",
    "Delhi": "Metro network", "Goa": "Coastal network",
    "Gujarat": "Coastal network", "Haryana": "Northern network",
    "Himachal Pradesh": "Mountain network", "Karnataka": "Southern network",
    "Kerala": "Southern network", "Ladakh": "Mountain network",
    "Lakshadweep": "Island network", "Madhya Pradesh": "Central network",
    "Maharashtra": "Western network", "Manipur": "Eastern network",
    "Meghalaya": "Eastern network", "Mizoram": "Eastern network",
    "Nagaland": "Eastern network", "Odisha": "Coastal network",
    "Punjab": "Northern network", "Rajasthan": "Northern network",
    "Sikkim": "Mountain network", "Tamil Nadu": "Southern network",
    "Telangana": "Southern network", "Tripura": "Eastern network",
    "Uttar Pradesh": "Northern network", "West Bengal": "Eastern network",
}

chart = px.map(
    regions,
    region="india",
    kind="categorical",
    title="Regional operating models",
    subtitle="Illustrative synthetic classifications",
    source="Illustrative synthetic data · categories are fictional",
    figsize=(10.0, 9.0),
)
chart.save("india_categories.png")
```

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_india_categorical_editorial.png" alt="Categorical India choropleth map" width="76%">
</p>

### Sparse numeric map (Midnight theme: zero vs. missing)

```python
import pix as px

chart = px.map(
    {
        "Delhi": 0, "Goa": 12, "Sikkim": 24, "Kerala": 38, "Gujarat": 56,
        "Rajasthan": 72, "Maharashtra": 84, "Karnataka": 91, "Tamil Nadu": 64,
        "Uttar Pradesh": 47, "West Bengal": 78,
    },
    region="india",
    kind="numeric",
    title="Sparse regional coverage (zeros vs. missing)",
    subtitle="Midnight theme · zero values stay on the color scale while missing regions remain neutral",
    source="Illustrative synthetic data · not observed statistics",
    unit="score",
    theme="midnight",
    figsize=(9.6, 8.8),
)
chart.save("india_sparse_midnight.png")
```

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_india_sparse_midnight.png" alt="Sparse numeric India choropleth in Midnight theme" width="76%">
</p>

---

## Themes and Presentation Styles

Every engine supports two built-in themes (`theme="editorial"` default and `theme="midnight"`) as well as custom `Theme` objects (`from pix import Theme`):

- **Editorial:** warm paper ground, restrained mineral hues, serif display headings paired with sans-serif labels.
- **Midnight:** deep slate ground, calibrated luminous tones, WCAG-selected dark or light label inks.

Hierarchy charts additionally accept `presentation=` (`"classic"` default for backward compatibility, plus `"minimal"`, `"editorial"`, `"detailed"`, and legacy `"story"`). Overlay presentations (`minimal`, `editorial`, `detailed`) draw separators and labels directly over exact-area geometry without subtracting decorative headers or gutters. Pass `summary=True` to add aligned category totals and percentages:

<p align="center">
  <img src="https://raw.githubusercontent.com/Tirth-byte/pix/main/assets/gallery_presentation_modes.png" alt="Comparison of classic, editorial, and editorial with summary treemap presentations" width="100%">
</p>

---

## PNG, SVG and PDF Export

Every chart exports directly to raster or vector formats via `chart.save()`:

```python
chart.save("figure.png", dpi=300)  # High-resolution raster
chart.save("figure.svg")           # Crisp editable vector
chart.save("figure.pdf")           # Print-ready PDF
```

Parent directories are created automatically. Passing an unsupported extension raises an explicit `ValueError`. When generating many charts in a loop, close the underlying Matplotlib figure with `matplotlib.pyplot.close(chart.figure)`.

---

## API Overview

| Symbol | Purpose | Key Parameters |
|---|---|---|
| `px.flow(data=None, *, ...)` | Proportional Sankey diagram | `sources`, `targets`, `values`, `source`, `target`, `value`, `title`, `subtitle`, `theme`, `color_by`, `value_format`, `show_values`, `node_gap`, `node_width`, `layer_padding`, `curvature`, `figsize` |
| `px.hierarchy(data=None, *, ...)` | Treemap or sunburst chart | `ids`, `labels`, `parents`, `values`, `type`, `value_mode`, `presentation`, `detail`, `label_mode`, `summary`, `show_percentages`, `legend`, `inner_radius`, `start_angle`, `direction`, `exterior_labels`, `center_text`, `theme`, `title`, `subtitle`, `source`, `footer`, `figsize` |
| `px.map(data, *, ...)` | Offline India ADM1 choropleth | `region`, `name`, `value`, `kind`, `theme`, `cmap`, `vmin`, `vmax`, `center`, `unit`, `show_labels`, `unknown`, `title`, `subtitle`, `source`, `figsize` |
| `Chart` | Shared return base class | `.figure` / `.fig`, `.show()`, `.save(filename, dpi=300)` |
| `Theme` | Immutable theme dataclass | `name`, `background`, `foreground`, `muted`, `node_edge`, `palette`, `ribbon_alpha`, `node_alpha`, `label_box_alpha` |

---

## Additional Examples

Nineteen standalone scripts live in [`examples/`](https://github.com/Tirth-byte/pix/tree/main/examples):

```bash
python examples/finance_flow.py
python examples/energy_flow.py
python examples/dense_flow.py
python examples/company_treemap.py
python examples/small_hierarchy.py
python examples/university_sunburst.py
python examples/dense_hierarchy.py
python examples/hierarchy_presentation_modes.py
python examples/editorial_hierarchy_2_review.py
python examples/editorial_hierarchy_story.py
python examples/editorial_hierarchy_validation.py
python examples/editorial_precision_3.py
python examples/editorial_precision_3_1.py
python examples/hierarchy_final.py
python examples/india_numeric.py
python examples/india_categorical.py
python examples/india_sparse.py
python examples/geographic_final.py
python examples/geographic_refined.py
```

A consumer-style verification harness with 10 reproducible synthetic scenarios lives in [`playground/`](https://github.com/Tirth-byte/pix/tree/main/playground) (`python playground/run.py`). Historical before/after review scripts live under `internal/comparisons/`.

### Automatic Rendering Feedback

`px.flow()`, `px.hierarchy()`, `px.map()`, and `chart.save()` automatically display lightweight, stage-based progress feedback with elapsed time in interactive terminals and Jupyter notebooks, while staying completely silent in non-interactive scripts and CI:

```python
chart = px.map(values, label_mode="all", progress=False)   # disable feedback
chart.save("india.png", progress=True)                      # force feedback
```

Progress reporting uses only the Python standard library and never interrupts rendering if the output stream is unavailable.

---

## Known Limitations

- **Flow constraints:** Flows must be finite, nonnegative, and acyclic (cycles and self-loops are rejected). Links span longest-path layers without manual intermediate waypoints.
- **Hierarchy constraints:** Thin tiles and narrow sectors are intentionally unlabeled when measured text cannot fit inside true curved-wedge geometry (with deterministic radial probing and metric wrapping for Ring 0 parent values). Classic sunburst legends display up to 8 top-level categories and emit a `UserWarning` when additional branches are omitted. Hierarchy presentation is feature-frozen for v0.4.0.
- **Geographic scope & boundaries:** Currently India ADM1 only (36 states/UTs). Use `label_mode="all"` with a large figure (recommended `(14.0, 9.8)` numeric / `(14.8, 10.0)` categorical) to identify all 36 regions; compact figures emit an actionable `UserWarning` naming omitted regions. Bundled geometry is **not** a Survey of India official or legally authoritative political boundary product.
- **Palette cardinality & accessibility:** Built-in map themes provide 8 base colors plus 4 curated overflow colors (12 total); higher cardinalities and short custom palettes emit a `UserWarning` and generate deterministic overflow colors. All 24 built-in Editorial and Midnight categorical fills achieve `>= 4.54:1` WCAG AA contrast using `#FFFFFF` vs. `#0B0E13`, though color alone cannot guarantee universal separability under all forms of color-vision deficiency.
- **Extreme legend overflow (`GEO-4`):** Legends wider or taller than the figure emit warnings rather than automatically wrapping or splitting into multiple columns.
- **Flow & Hierarchy palette reuse:** Diagrams with >8 nodes or >8 top-level branches cycle through the 8-color theme palette.
- **Import namespace note:** `from pix import map` shadows Python's built-in `map()`; prefer `import pix as px`. Because the `pix` name is already taken on PyPI (empty `0.1` placeholder), installing another package that claims `site-packages/pix/` alongside `pixcharts` will conflict.

---

## Contributing

Bug reports, documentation fixes, and focused regression tests are welcome via [GitHub Issues](https://github.com/Tirth-byte/pix/issues) and pull requests.

```bash
git clone https://github.com/Tirth-byte/pix.git
cd pix
python -m pip install -e '.[dev]'
pytest
python playground/run.py
```

Please keep fixes scoped to the root cause, preserve existing public APIs, and add regression tests for behavior changes. Note that flow, hierarchy, and India geographic presentations are feature-frozen for v0.4.0; contributions should focus on reproducible correctness, accessibility, export, or usability defects.

---

## License and Data Attribution

- **Original Pix software** (source code, tests, examples, and documentation) is licensed under the **[MIT License](LICENSE)** — Copyright (c) 2026 Tirth Kavar.
- **Bundled geographic dataset** (`src/pix/data/india_adm1.geojson`) is **not** covered by the MIT License. It is pinned geoBoundaries `gbOpen` India ADM1 (`IND-ADM1-1811400`, source updated `2023-01-19`, build `2023-12-12`; listed sources: DataMeet India and the Election Commission of India), redistributed under **[CC BY 2.5 IN](src/pix/data/INDIA_ADM1_METADATA.md)**. Attribution must be retained when redistributing the package or derived boundary assets. This dataset must not be represented as an official or legally authoritative Survey of India political boundary.
