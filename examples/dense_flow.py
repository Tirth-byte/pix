"""Dense 15-node multistage flow used for visual stress testing."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

sources = [
    "Solar & distributed renewables", "Onshore and offshore wind", "Hydroelectric", "Natural Gas", "Natural Gas", "Natural Gas",
    "Power Grid", "Power Grid", "Power Grid", "Power Grid", "Power Grid", "Power Grid",
    "District Heat", "District Heat", "District Heat", "Fuel Refinery", "Fuel Refinery",
    "Residential Buildings", "Residential Buildings", "Commercial Buildings", "Commercial Buildings",
    "Manufacturing", "Manufacturing", "Mobility", "Mobility", "Agriculture", "Agriculture",
]
targets = [
    "Power Grid", "Power Grid", "Power Grid", "Power Grid", "District Heat", "Fuel Refinery",
    "Residential Buildings", "Commercial Buildings", "Manufacturing", "Mobility", "Agriculture", "Distribution Losses",
    "Residential Buildings", "Commercial Buildings", "Distribution Losses", "Mobility", "Agriculture",
    "Useful Services", "End-use Losses", "Useful Services", "End-use Losses",
    "Useful Services", "End-use Losses", "Useful Services", "End-use Losses", "Useful Services", "End-use Losses",
]
values = [
    28, 25, 17, 20, 18, 12,
    25, 18, 24, 10, 8, 5,
    12, 4, 2, 10, 2,
    30, 7, 18, 4, 18, 6, 15, 5, 8, 2,
]

chart = px.flow(
    sources=sources,
    targets=targets,
    values=values,
    title="Energy conversion across a connected system",
    subtitle="Dense layout stress test · 15 nodes · illustrative energy units",
    value_format=lambda value: f"{value:,.0f} units",
    theme="editorial",
    color_by="source",
    node_gap=0.032,
)
chart.save(OUTPUT / "dense_flow.png", dpi=220)
chart.save(OUTPUT / "dense_flow.svg")
chart.save(OUTPUT / "dense_flow.pdf")

