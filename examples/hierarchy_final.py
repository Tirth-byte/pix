"""Generate the frozen hierarchy craftsmanship verification set."""

from pathlib import Path

import matplotlib.pyplot as plt

import pix as px

import dense_hierarchy as dense
import small_hierarchy as small
from editorial_precision_3 import long_name_arguments, normalized, skewed_arguments


OUTPUT = Path(__file__).parents[1] / "outputs" / "hierarchy_final"
OUTPUT.mkdir(parents=True, exist_ok=True)


def save_all(chart, stem: str) -> None:
    chart.save(OUTPUT / f"{stem}.png", dpi=240)
    chart.save(OUTPUT / f"{stem}.svg")
    chart.save(OUTPUT / f"{stem}.pdf")
    plt.close(chart.figure)


def render_pair(arguments: dict, stem: str, *, treemap_size=(11.2, 6.8), sunburst_size=(9.2, 8.0)) -> None:
    common = normalized(arguments)
    shared = dict(
        theme="editorial",
        presentation="editorial",
        show_percentages=True,
        source="Illustrative Pix validation data",
        footer="Areas and angles use unmodified source values",
    )
    save_all(
        px.hierarchy(**common, **shared, type="treemap", figsize=treemap_size),
        f"{stem}_treemap",
    )
    save_all(
        px.hierarchy(**common, **shared, type="sunburst", figsize=sunburst_size),
        f"{stem}_sunburst",
    )


def render() -> None:
    render_pair(small.common, "orchard_12_leaf")
    render_pair(dense.common, "global_48_leaf", treemap_size=(12.4, 7.4), sunburst_size=(10.4, 8.4))
    render_pair(skewed_arguments(), "skewed_95_5")
    render_pair(long_name_arguments(), "long_names", treemap_size=(12.0, 7.2), sunburst_size=(10.0, 8.2))


if __name__ == "__main__":
    render()
