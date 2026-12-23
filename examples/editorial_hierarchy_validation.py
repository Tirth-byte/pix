"""Mandatory visual validation matrix for the production story renderer."""

from pathlib import Path

import matplotlib.pyplot as plt

import pix as px

import dense_hierarchy as dense
import small_hierarchy as small


OUTPUT = Path(__file__).parents[1] / "outputs" / "editorial_validation"
OUTPUT.mkdir(parents=True, exist_ok=True)


def save_all(chart, stem: str) -> None:
    chart.save(OUTPUT / f"{stem}.png", dpi=220)
    chart.save(OUTPUT / f"{stem}.svg")
    chart.save(OUTPUT / f"{stem}.pdf")
    plt.close(chart.figure)


def story(arguments: dict, *, chart_type: str, figsize: tuple[float, float]):
    return px.hierarchy(
        **arguments,
        type=chart_type,
        theme="editorial",
        presentation="story",
        show_percentages=True,
        source="Pix hierarchy validation data",
        footer="All geometry retained; low-priority labels may be suppressed",
        figsize=figsize,
    )


small_arguments = dict(small.common)
dense_arguments = dict(dense.common)
small_arguments.pop("theme", None)
dense_arguments.pop("theme", None)

# Landscape: compact and dense source hierarchies.
save_all(story(small_arguments, chart_type="treemap", figsize=(12.0, 7.4)), "small_landscape_treemap")
save_all(story(small_arguments, chart_type="sunburst", figsize=(11.4, 7.6)), "small_landscape_sunburst")
save_all(story(dense_arguments, chart_type="treemap", figsize=(13.0, 8.2)), "dense_48_leaf_treemap")
save_all(story(dense_arguments, chart_type="sunburst", figsize=(12.0, 8.0)), "dense_48_leaf_sunburst")

# Square composition uses the compact horizontal summary.
save_all(story(small_arguments, chart_type="treemap", figsize=(7.4, 7.4)), "small_square_treemap")
save_all(story(small_arguments, chart_type="sunburst", figsize=(7.4, 7.4)), "small_square_sunburst")

# Long names plus small categories exercise measured wrapping and suppression.
long_arguments = dict(small_arguments)
long_arguments["labels"] = [
    "Orchard International Studio Holdings" if label == "Orchard Studio" else
    "Enterprise Intelligence and Automation Platforms" if label == "Product" else
    "Customer Transformation and Advisory Services" if label == "Services" else
    "Institutional and Public Sector Markets" if label == "Markets" else
    "Public Sector Strategic Partnerships" if label == "Public sector" else label
    for label in small_arguments["labels"]
]
long_arguments["title"] = "Long names and small categories"
long_arguments["subtitle"] = "Measured fitting suppresses text before it clips or collides"
save_all(story(long_arguments, chart_type="treemap", figsize=(12.0, 7.4)), "long_names_treemap")
save_all(story(long_arguments, chart_type="sunburst", figsize=(11.4, 7.6)), "long_names_sunburst")
