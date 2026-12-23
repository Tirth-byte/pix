# Pix playground

This is a separate, reproducible consumer-style test project for Pix v0.3.0.
It imports the installed `pix` package and does not modify `sys.path` or reach
into production source files.

All ten datasets are local JSON files. They are deterministic and explicitly
labelled synthetic; the runner never downloads data.

## Run

From the repository root:

```bash
python playground/run.py
python playground/run.py --list
python playground/run.py --scenario 01
python playground/run.py --engine flow
python playground/run.py --engine hierarchy
python playground/run.py --engine geographic
python playground/run.py --help
```

Each successful scenario writes an unmodified 300-DPI PNG plus SVG and PDF to
`playground/outputs/<engine>/`. Reports are written to:

- `playground/reports/results.md`
- `playground/reports/results.json`
- `playground/reports/issues.md` (auto-generated per run; overwritten on each run)
- `playground/reports/known_issues.md` (persistent log of resolved defects, deferred limitations, and tracked audit items — never overwritten by `run.py`)
- `playground/gallery.html`

The latest execution reports include only the scenarios selected for that run.
Per-scenario history is stored in `playground/reports/scenarios/`, allowing the
gallery to retain valid prior results after a filtered run. Cards identify
whether an artifact was produced by the current run or retained from an earlier
successful run.

Render time includes chart creation, programmatic text-bound inspection, and
all three exports. The runner builds each chart a second time and compares its
layout/data signature to check deterministic behavior.

## Scenario inventory

| ID | Engine | Scenario |
|---|---|---|
| 01 | Flow | Business Revenue Flow |
| 02 | Flow | Energy Distribution |
| 03 | Flow | Complex Website Traffic |
| 04 | Hierarchy | Company Budget Treemap |
| 05 | Hierarchy | Computer Storage Treemap |
| 06 | Hierarchy | Organization Sunburst |
| 07 | Hierarchy | Product Portfolio Sunburst |
| 08 | Geographic | India State-wise Indicator |
| 09 | Geographic | India Regional Categories |
| 10 | Geographic | Geographic Edge Cases |

