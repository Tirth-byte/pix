"""Editorial Hierarchy 2.2 production renders using real example datasets."""

from pathlib import Path

import pix as px

import dense_hierarchy as dense
import small_hierarchy as small


OUTPUT = Path(__file__).parents[1] / "outputs"


def save_all(chart, stem: str) -> None:
    chart.save(OUTPUT / f"{stem}.png", dpi=220)
    chart.save(OUTPUT / f"{stem}.svg")
    chart.save(OUTPUT / f"{stem}.pdf")


small_common = dict(small.common)
small_common.update(
    presentation="story",
    show_percentages=True,
    source="Illustrative Pix portfolio data",
    footer="Values are proportional to area or angle",
)

save_all(
    px.hierarchy(**small_common, type="treemap", figsize=(12.0, 7.4)),
    "editorial_2_2_small_treemap",
)
save_all(
    px.hierarchy(**small_common, type="sunburst", figsize=(11.4, 7.6), inner_radius=0.25),
    "editorial_2_2_small_sunburst",
)

dense_common = dict(dense.common)
dense_common.update(
    presentation="story",
    show_percentages=True,
    source="Synthetic 48-leaf stress-test hierarchy",
    footer="Low-priority labels suppressed; all geometry retained",
)

save_all(
    px.hierarchy(**dense_common, type="treemap", theme="editorial", figsize=(13.0, 8.2)),
    "editorial_2_2_dense_treemap",
)
save_all(
    px.hierarchy(**dense_common, type="sunburst", theme="editorial", figsize=(12.0, 8.0), inner_radius=0.24),
    "editorial_2_2_dense_sunburst",
)
