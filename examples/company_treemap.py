"""Illustrative company revenue hierarchy — editorial treemap."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

ids = [
    "company",
    "platforms", "consulting", "consumer",
    "cloud", "data", "advisory", "delivery", "home", "personal",
    "cloud_core", "cloud_edge", "analytics", "security",
    "strategy", "operations", "implementation", "support",
    "smart_home", "appliances", "wearables", "audio",
]
labels = [
    "Northstar Group",
    "Digital Platforms", "Business Services", "Consumer Products",
    "Cloud Infrastructure", "Data Products", "Advisory", "Managed Delivery", "Connected Home", "Personal Devices",
    "Core Cloud", "Edge Services", "Analytics Suite", "Security Tools",
    "Strategy", "Operations", "Implementation", "Customer Support",
    "Smart Home", "Appliances", "Wearables", "Audio",
]
parents = [
    None,
    "company", "company", "company",
    "platforms", "platforms", "consulting", "consulting", "consumer", "consumer",
    "cloud", "cloud", "data", "data",
    "advisory", "advisory", "delivery", "delivery",
    "home", "home", "personal", "personal",
]
values = [
    0,
    0, 0, 0,
    0, 0, 0, 0, 0, 0,
    128, 76, 94, 52,
    68, 44, 86, 37,
    58, 41, 49, 32,
]

chart = px.hierarchy(
    ids=ids, labels=labels, parents=parents, values=values,
    type="treemap",
    title="Revenue mix across the business",
    subtitle="Illustrative FY2026 revenue · USD millions",
    value_format=lambda amount: f"${amount:,.0f}M",
    theme="editorial",
)
chart.save(OUTPUT / "company_treemap.png", dpi=220)
chart.save(OUTPUT / "company_treemap.svg")
chart.save(OUTPUT / "company_treemap.pdf")

