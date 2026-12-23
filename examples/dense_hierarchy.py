"""Four-level, 48-leaf hierarchy stress test in both chart forms."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

ids = ["portfolio"]
labels = ["Global Portfolio"]
parents = [None]
values = [0]

divisions = ["North", "South", "East", "West"]
categories = ["Essentials", "Growth", "Specialty"]
products = ["Core", "Plus", "Select", "Studio"]  # repeated labels across branches

for division_index, division in enumerate(divisions):
    division_id = f"division_{division_index}"
    ids.append(division_id); labels.append(f"{division} Division"); parents.append("portfolio"); values.append(0)
    for category_index, category in enumerate(categories):
        category_id = f"{division_id}_category_{category_index}"
        ids.append(category_id); labels.append(category); parents.append(division_id); values.append(0)
        for product_index, product in enumerate(products):
            product_id = f"{category_id}_product_{product_index}"
            amount = (division_index + 2) * (category_index + 2) * (product_index + 1) * 3
            if product_index == 3:
                amount = category_index + 1  # deliberately small tail categories
            ids.append(product_id); labels.append(product); parents.append(category_id); values.append(amount)

common = dict(
    ids=ids, labels=labels, parents=parents, values=values,
    title="Global portfolio structure",
    subtitle="Stress test · four levels · 48 leaves · repeated display labels",
    value_format=lambda amount: f"{amount:,.0f}",
)

def render() -> None:
    treemap = px.hierarchy(**common, type="treemap", theme="editorial", figsize=(12.5, 8.2))
    treemap.save(OUTPUT / "dense_hierarchy_treemap.png", dpi=220)
    treemap.save(OUTPUT / "dense_hierarchy_treemap.svg")
    treemap.save(OUTPUT / "dense_hierarchy_treemap.pdf")

    sunburst = px.hierarchy(**common, type="sunburst", theme="midnight", figsize=(10.5, 9.0), inner_radius=0.18)
    sunburst.save(OUTPUT / "dense_hierarchy_sunburst.png", dpi=220)
    sunburst.save(OUTPUT / "dense_hierarchy_sunburst.svg")
    sunburst.save(OUTPUT / "dense_hierarchy_sunburst.pdf")


if __name__ == "__main__":
    render()

