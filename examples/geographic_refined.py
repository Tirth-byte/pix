"""Render the Phase 3 geographic visual-refinement evidence set."""

from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt

import pix as px
from pix.geo_data import ISO_NAMES


OUT = Path("outputs/geographic_refined")
OUT.mkdir(parents=True, exist_ok=True)
REGIONS = list(ISO_NAMES.values())
NUMERIC = {name: 18 + (index * 17) % 83 for index, name in enumerate(REGIONS)}
CATEGORIES = ("Northern network", "Coastal network", "Central network", "Eastern network")
CATEGORICAL = {name: CATEGORIES[index % 4] for index, name in enumerate(REGIONS)}
SPARSE = {"Gujarat": 85, "Maharashtra": 65, "Rajasthan": 40, "Kerala": 95, "Delhi": 0}


def save_all(chart, stem: str):
    for extension in ("png", "svg", "pdf"):
        chart.save(OUT / f"{stem}.{extension}", dpi=220)


save_all(px.map(
    NUMERIC, title="India state-wise index",
    subtitle="Synthetic values for renderer verification — not observed data",
    source="Synthetic demonstration data", unit="index", figsize=(9.5, 9.5),
), "refined_numeric")

save_all(px.map(
    CATEGORICAL, kind="categorical", title="Regional classification",
    subtitle="Synthetic categories for renderer verification — not observed data",
    source="Synthetic demonstration data", figsize=(9.5, 9.5),
), "refined_categorical")

save_all(px.map(
    SPARSE, title="Sparse state comparison",
    subtitle="Five supplied values; every other region is explicitly missing",
    source="Synthetic demonstration data · Zero is retained as observed data",
    unit="index", figsize=(9.5, 9.5),
), "refined_sparse")

save_all(px.map(
    NUMERIC,
    title="State-level composite development and infrastructure readiness index",
    subtitle="Long-name stress test · labels are measured, placed externally, or suppressed",
    source="Synthetic demonstration data", unit="composite score", figsize=(12.8, 7.2),
), "refined_long_labels")

save_all(px.map(
    NUMERIC, title="India index — compact",
    subtitle="Compact-canvas stress test", source="Synthetic demonstration data",
    unit="index", figsize=(5.4, 5.4),
), "refined_compact")


before_path = Path("outputs/geographic_phase_3/india_numeric.png")
after_path = OUT / "refined_numeric.png"
if before_path.exists():
    comparison, axes = plt.subplots(1, 2, figsize=(16, 8), facecolor="#F7F5F0")
    for axis, path, heading in zip(axes, (before_path, after_path), ("Before · initial", "After · refined")):
        axis.imshow(mpimg.imread(path))
        axis.set_title(heading, fontsize=14, fontweight="bold", pad=12)
        axis.set_axis_off()
    comparison.subplots_adjust(left=.015, right=.985, top=.93, bottom=.015, wspace=.025)
    for extension in ("png", "svg", "pdf"):
        comparison.savefig(OUT / f"before_after_numeric.{extension}", dpi=180,
                           facecolor=comparison.get_facecolor())
    plt.close(comparison)

