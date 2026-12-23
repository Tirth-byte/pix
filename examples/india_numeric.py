"""All-region synthetic numeric India choropleth."""
from pathlib import Path
import pix as px
from pix.geo_data import ISO_NAMES

OUT = Path("outputs/geographic_phase_3")
values = {name: 18 + (i * 17) % 83 for i, name in enumerate(ISO_NAMES.values())}
chart = px.map(values, region="india", title="India state-wise index",
               subtitle="Synthetic values for renderer verification — not observed data",
               source="Synthetic demonstration data · Boundary provenance shown by Pix",
               unit="index")
for extension in ("png", "svg", "pdf"):
    chart.save(OUT / f"india_numeric.{extension}", dpi=220)
