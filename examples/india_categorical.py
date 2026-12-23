"""Synthetic categorical India choropleth."""
from pathlib import Path
import pix as px
from pix.geo_data import ISO_NAMES

OUT = Path("outputs/geographic_phase_3")
groups = ("Cluster A", "Cluster B", "Cluster C", "Cluster D")
values = {name: groups[i % len(groups)] for i, name in enumerate(ISO_NAMES.values())}
chart = px.map(values, region="india", kind="categorical", title="Regional classification",
               subtitle="Synthetic categories for renderer verification — not observed data",
               source="Synthetic demonstration data · Boundary provenance shown by Pix")
for extension in ("png", "svg", "pdf"):
    chart.save(OUT / f"india_categorical.{extension}", dpi=220)
