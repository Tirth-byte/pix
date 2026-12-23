"""Twelve-leaf hierarchy at compact landscape and near-square sizes."""

from pathlib import Path

import pix as px


OUTPUT = Path(__file__).parents[1] / "outputs"

ids = ["studio"]
labels = ["Orchard Studio"]
parents = [None]
values = [0]

groups = {
    "Product": [("Workspace", 84), ("Insights", 62), ("Automation", 48), ("Mobile", 31)],
    "Services": [("Advisory", 56), ("Delivery", 47), ("Support", 38), ("Training", 22)],
    "Markets": [("Enterprise", 73), ("Mid-market", 51), ("Public sector", 34), ("Partners", 19)],
}

for group_index, (group, leaves) in enumerate(groups.items()):
    group_id = f"group_{group_index}"
    ids.append(group_id)
    labels.append(group)
    parents.append("studio")
    values.append(0)
    for leaf_index, (leaf, amount) in enumerate(leaves):
        ids.append(f"{group_id}_leaf_{leaf_index}")
        labels.append(leaf)
        parents.append(group_id)
        values.append(amount)

common = dict(
    ids=ids, labels=labels, parents=parents, values=values,
    title="Orchard Studio portfolio",
    subtitle="Compact hierarchy test · 12 leaves · illustrative revenue index",
    value_format=lambda amount: f"{amount:,.0f}",
    theme="editorial", detail="balanced",
)

def render() -> None:
    treemap = px.hierarchy(**common, type="treemap", figsize=(10.0, 5.8))
    treemap.save(OUTPUT / "small_hierarchy_treemap.png", dpi=220)
    treemap.save(OUTPUT / "small_hierarchy_treemap.svg")
    treemap.save(OUTPUT / "small_hierarchy_treemap.pdf")

    sunburst = px.hierarchy(**common, type="sunburst", figsize=(7.6, 7.0), inner_radius=0.24)
    sunburst.save(OUTPUT / "small_hierarchy_sunburst.png", dpi=220)
    sunburst.save(OUTPUT / "small_hierarchy_sunburst.svg")
    sunburst.save(OUTPUT / "small_hierarchy_sunburst.pdf")


if __name__ == "__main__":
    render()
