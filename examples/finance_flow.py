"""Personal finance flow — editorial theme."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

chart = px.flow(
    sources=["Income", "Income", "Income", "Living Expenses", "Living Expenses", "Living Expenses"],
    targets=["Living Expenses", "Savings", "Investments", "Housing", "Food", "Transport"],
    values=[45_000, 35_000, 20_000, 25_000, 12_000, 8_000],
    title="Where the monthly income goes",
    subtitle="Illustrative household budget · ₹100,000 monthly income",
    value_format=lambda value: f"₹{value:,.0f}",
    theme="editorial",
)
chart.save(OUTPUT / "finance_flow.png", dpi=220)
chart.save(OUTPUT / "finance_flow.svg")
chart.save(OUTPUT / "finance_flow.pdf")

