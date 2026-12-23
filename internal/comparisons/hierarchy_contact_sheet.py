"""Build the required before/after review sheet from actual PNG exports."""

from pathlib import Path

import matplotlib.image as mpimg
import matplotlib.pyplot as plt


OUTPUT = Path(__file__).parents[1] / "outputs"
rows = [
    ("Dense treemap · 48 leaves", "dense_hierarchy_treemap.png"),
    ("Dense sunburst · 48 leaves", "dense_hierarchy_sunburst.png"),
    ("University enrollment", "university_sunburst.png"),
]

figure, axes = plt.subplots(len(rows), 2, figsize=(15, 17), facecolor="#ECEAE5")
for column, heading in enumerate(("BEFORE", "AFTER")):
    axes[0, column].set_title(heading, fontsize=17, fontweight="bold", color="#25282D", pad=18)

for row_index, (label, filename) in enumerate(rows):
    paths = (OUTPUT / "comparison" / f"before_{filename}", OUTPUT / filename)
    for column, path in enumerate(paths):
        axes[row_index, column].imshow(mpimg.imread(path))
        axes[row_index, column].axis("off")
    axes[row_index, 0].text(
        -0.025, 0.5, label, transform=axes[row_index, 0].transAxes,
        rotation=90, ha="right", va="center", fontsize=11.5,
        fontweight="bold", color="#4B5058",
    )

figure.suptitle("Pix hierarchy redesign", x=0.5, y=0.993, fontsize=21, fontweight="bold", color="#202329")
figure.subplots_adjust(left=0.075, right=0.985, bottom=0.02, top=0.96, wspace=0.035, hspace=0.10)
figure.savefig(OUTPUT / "hierarchy_before_after.png", dpi=160, facecolor=figure.get_facecolor())
plt.close(figure)
