"""Render Pix's minimal, editorial, and detailed hierarchy modes."""

from pathlib import Path

import matplotlib.pyplot as plt

import pix as px

import dense_hierarchy as dense


OUTPUT = Path(__file__).parents[1] / "outputs" / "presentation_modes"
OUTPUT.mkdir(parents=True, exist_ok=True)


def save_all(chart, stem: str) -> None:
    chart.save(OUTPUT / f"{stem}.png", dpi=220)
    chart.save(OUTPUT / f"{stem}.svg")
    chart.save(OUTPUT / f"{stem}.pdf")
    plt.close(chart.figure)


arguments = dict(dense.common)
arguments.update(
    source="Synthetic 48-leaf hierarchy",
    footer="Exact geometry; labels depend on measured space",
)

for mode in ("minimal", "editorial", "detailed"):
    save_all(
        px.hierarchy(
            **arguments, type="treemap", theme="editorial",
            presentation=mode, figsize=(11.2, 6.8),
        ),
        f"{mode}_treemap",
    )
    save_all(
        px.hierarchy(
            **arguments, type="sunburst", theme="editorial",
            presentation=mode, figsize=(9.2, 8.0), inner_radius=0.22,
        ),
        f"{mode}_sunburst",
    )
