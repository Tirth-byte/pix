"""Before/after contact sheet for the Editorial Hierarchy 2.2 renderer."""

from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np

import pix as px

import dense_hierarchy as dense
import small_hierarchy as small


OUTPUT = Path(__file__).parents[1] / "outputs"


def rendered_pixels(chart) -> np.ndarray:
    """Capture a chart in memory so comparison-only images do not clutter outputs."""
    chart.figure.canvas.draw()
    pixels = np.asarray(chart.figure.canvas.buffer_rgba()).copy()
    plt.close(chart.figure)
    return pixels


small_classic = dict(small.common)
small_classic.update(presentation="classic")
dense_classic = dict(dense.common)
dense_classic.update(presentation="classic")

rows = [
    (
        "Small treemap · 12 leaves",
        rendered_pixels(px.hierarchy(**small_classic, type="treemap", figsize=(12.0, 7.4))),
        OUTPUT / "editorial_2_2_small_treemap.png",
    ),
    (
        "Small sunburst · 12 leaves",
        rendered_pixels(px.hierarchy(**small_classic, type="sunburst", figsize=(11.4, 7.6), inner_radius=0.25)),
        OUTPUT / "editorial_2_2_small_sunburst.png",
    ),
    (
        "Dense treemap · 48 leaves",
        rendered_pixels(px.hierarchy(**dense_classic, type="treemap", theme="editorial", figsize=(13.0, 8.2))),
        OUTPUT / "editorial_2_2_dense_treemap.png",
    ),
    (
        "Dense sunburst · 48 leaves",
        rendered_pixels(px.hierarchy(**dense_classic, type="sunburst", theme="editorial", figsize=(12.0, 8.0), inner_radius=0.24)),
        OUTPUT / "editorial_2_2_dense_sunburst.png",
    ),
]

figure, axes = plt.subplots(4, 2, figsize=(15, 20), facecolor="#ECEAE5")
for column, heading in enumerate(("CLASSIC", "EDITORIAL STORY")):
    axes[0, column].set_title(heading, fontsize=17, fontweight="bold", color="#25282D", pad=18)
for row_index, (label, before, after) in enumerate(rows):
    for column, image in enumerate((before, mpimg.imread(after))):
        axes[row_index, column].imshow(image)
        axes[row_index, column].axis("off")
    axes[row_index, 0].text(
        -0.025, 0.5, label, transform=axes[row_index, 0].transAxes,
        rotation=90, ha="right", va="center", fontsize=11.5,
        fontweight="bold", color="#4B5058",
    )
figure.suptitle("Pix · Editorial Hierarchy 2.2", y=0.993, fontsize=21, fontweight="bold", color="#202329")
figure.subplots_adjust(left=0.075, right=0.985, bottom=0.018, top=0.965, wspace=0.035, hspace=0.11)
figure.savefig(OUTPUT / "editorial_hierarchy_before_after.png", dpi=160, facecolor=figure.get_facecolor())
plt.close(figure)
