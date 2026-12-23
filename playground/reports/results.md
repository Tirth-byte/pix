# Pix playground results

## Environment

- **Pix:** 0.4.0
- **Python:** 3.12.16
- **Matplotlib:** 3.11.2
- **Platform:** macOS-27.0-arm64-arm-64bit
- **Executable:** python

## Scenarios

| Scenario | Engine | Status | Render Time | Visual Issues | Notes |
|---|---|---:|---:|---|---|
| 01 — Business Revenue Flow | flow | passed | 0.2133 s | No material visual issue at normal viewing size. | 5 aggregated edges preserved; 6 nodes rendered |
| 02 — Energy Distribution | flow | passed | 0.1691 s | No clipping or collisions observed; internal node backplates remain readable on the midnight theme. | 10 aggregated edges preserved; 11 nodes rendered |
| 03 — Complex Website Traffic | flow | passed | 0.2309 s | Dense by design, but labels, values, and node boundaries remain readable at normal viewing size. | 18 aggregated edges preserved; 15 nodes rendered |
| 04 — Company Budget Treemap | hierarchy | passed | 0.6626 s | No material visual issue; parent summaries and leaf labels remain legible and inside the chart. | 9 leaf values preserved; root total 146 reconciles |
| 05 — Computer Storage Treemap | hierarchy | passed | 0.5657 s | Tiny skewed tiles correctly suppress text; no clipping or forced unreadable labels observed. | 12 leaf values preserved; root total 1888 reconciles |
| 06 — Organization Sunburst | hierarchy | passed | 0.688 s | No material visual issue; center hierarchy, rotated labels, and the external callout are readable. | 13 leaf values preserved; root total 260 reconciles |
| 07 — Product Portfolio Sunburst | hierarchy | passed | 0.7071 s | Long-name labels are selectively suppressed or called out without visible clipping. | 12 leaf values preserved; root total 560 reconciles |
| 08 — India State-wise Indicator | geographic | passed | 14.0393 s | Map labels, northeast callouts, legend, and source notes are readable without collisions. | 36 supplied values preserved; 36 valid geographic units rendered |
| 09 — India Regional Categories | geographic | passed | 36.311 s | No material visual issue; all 9 categories use distinct swatches and all 9 callouts and leader lines sit cleanly separated from the Category legend across PNG, SVG, and PDF on both Editorial and Midnight themes. | 36 supplied values preserved; 36 valid geographic units rendered |
| 10 — Geographic Edge Cases | geographic | passed | 17.6339 s | Zeros, missing regions, small values, and the outlier remain visually distinguishable; callouts are unclipped. | 11 supplied values preserved; 36 valid geographic units rendered |

Render time includes chart construction, bounds checks, and three exports. Repeat time is recorded separately in `results.json`.
