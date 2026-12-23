"""Illustrative multistage energy distribution — midnight theme."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

chart = px.flow(
    sources=[
        "Solar", "Wind", "Natural Gas", "Natural Gas", "Hydro",
        "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid",
        "Direct Heat", "Buildings", "Industry", "Transport",
    ],
    targets=[
        "Electricity Grid", "Electricity Grid", "Electricity Grid", "Direct Heat", "Electricity Grid",
        "Buildings", "Industry", "Transport", "Grid Losses",
        "Buildings", "Useful Energy", "Useful Energy", "Useful Energy",
    ],
    values=[28, 24, 32, 18, 16, 34, 37, 19, 10, 18, 39, 31, 13],
    title="From primary supply to useful energy",
    subtitle="Illustrative energy units · flows are intentionally simplified",
    value_format=lambda value: f"{value:,.0f} units",
    theme="midnight",
    color_by="source",
    node_gap=0.045,
)
chart.save(OUTPUT / "energy_flow.png", dpi=220)
chart.save(OUTPUT / "energy_flow.svg")
chart.save(OUTPUT / "energy_flow.pdf")

