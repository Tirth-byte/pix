"""Render the final, feature-frozen geographic craftsmanship evidence."""

from pathlib import Path

import pix as px
from pix.geo_data import ISO_NAMES


OUT = Path("outputs/geographic_final")
OUT.mkdir(parents=True, exist_ok=True)
REGIONS = list(ISO_NAMES.values())
NUMERIC = {name: 18 + (index * 17) % 83 for index, name in enumerate(REGIONS)}
GROUPS = ("Northern network", "Coastal network", "Central network", "Eastern network")
CATEGORICAL = {name: GROUPS[index % len(GROUPS)] for index, name in enumerate(REGIONS)}
SPARSE = {"Gujarat": 85, "Maharashtra": 65, "Rajasthan": 40, "Kerala": 95, "Delhi": 0}


def save(chart, stem):
    for extension in ("png", "svg", "pdf"):
        chart.save(OUT / f"{stem}.{extension}", dpi=240)


save(px.map(
    NUMERIC, title="India state-wise index",
    subtitle="Complete synthetic dataset · renderer verification only",
    source="Synthetic demonstration data", unit="index", figsize=(10, 7.5),
), "01_numeric_complete")

save(px.map(
    CATEGORICAL, kind="categorical", title="Regional classification",
    subtitle="Complete synthetic categories · renderer verification only",
    source="Synthetic demonstration data", figsize=(10, 7.5),
), "02_categorical_complete")

save(px.map(
    SPARSE, title="Sparse state comparison",
    subtitle="Five supplied values; every other region is explicitly missing",
    source="Synthetic demonstration data · zero remains observed data",
    unit="index", figsize=(9.5, 9.5),
), "03_sparse_five_state")

save(px.map(
    NUMERIC,
    title="State-level composite development and infrastructure readiness index",
    subtitle="Long-title and long-label stress test · measured fitting and suppression",
    source="Synthetic demonstration data", unit="composite score", figsize=(12, 9),
), "04_long_title_labels")

save(px.map(
    NUMERIC, title="India index — compact", subtitle="Compact-canvas stress test",
    source="Synthetic demonstration data", unit="index", figsize=(5.4, 5.4),
), "05_compact")

save(px.map(
    NUMERIC, title="India index — square infographic",
    subtitle="Square composition verification", source="Synthetic demonstration data",
    unit="index", figsize=(9, 9),
), "06_square_infographic")

save(px.map(
    CATEGORICAL, kind="categorical", title="Regional classification — landscape",
    subtitle="16:9 responsive composition verification",
    source="Synthetic demonstration data", figsize=(12.8, 7.2),
), "07_landscape_16x9")

