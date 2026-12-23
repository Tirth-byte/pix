"""Five-region sparse India choropleth demonstrating missing values."""
from pathlib import Path
import pix as px

OUT = Path("outputs/geographic_phase_3")
values = {"Gujarat": 85, "Maharashtra": 65, "Rajasthan": 40, "Kerala": 95, "Delhi": 0}
chart = px.map(values, region="india", title="Sparse state comparison",
               subtitle="Five supplied values; all other regions are explicitly shown as missing",
               source="Synthetic demonstration data · Zero is retained as data, not treated as missing",
               unit="index")
for extension in ("png", "svg", "pdf"):
    chart.save(OUT / f"india_sparse.{extension}", dpi=220)
