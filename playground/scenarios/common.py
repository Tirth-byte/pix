from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
import json


PLAYGROUND = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    engine: str
    dataset: str
    description: str
    build: Callable[[dict[str, Any]], Any]
    verify: Callable[[Any, dict[str, Any]], list[str]]
    signature: Callable[[Any], Any]

    @property
    def dataset_path(self) -> Path:
        return PLAYGROUND / "datasets" / self.dataset

    def load(self) -> dict[str, Any]:
        with self.dataset_path.open(encoding="utf-8") as handle:
            return json.load(handle)


def flow_signature(chart):
    return (
        tuple((node.name, node.layer, node.order, round(node.x0, 9), round(node.y0, 9),
               round(node.x1, 9), round(node.y1, 9)) for node in chart.layout.nodes),
        tuple((edge.source, edge.target, round(edge.value, 9), round(edge.source_y0, 9),
               round(edge.target_y0, 9)) for edge in chart.layout.edges),
    )


def hierarchy_signature(chart):
    if chart.type == "treemap":
        geometry = tuple((item.node_id, round(item.x, 9), round(item.y, 9),
                          round(item.width, 9), round(item.height, 9))
                         for item in chart.layout.rectangles)
    else:
        geometry = tuple((item.node_id, round(item.theta1, 9), round(item.theta2, 9),
                          round(item.r0, 9), round(item.r1, 9))
                         for item in chart.layout.sectors)
    return chart.type, geometry


def map_signature(chart):
    labels = tuple((label.name, label.placement, tuple(round(float(v), 6) for v in label.bounds))
                   for label in chart.layout["labels"])
    norm = None if chart.norm is None else (float(chart.norm.vmin), float(chart.norm.vmax))
    return chart.kind, tuple(sorted(chart.data.items())), tuple(chart.category_colors.items()), norm, labels


def verify_flow(chart, dataset):
    expected = {}
    for edge in dataset["edges"]:
        key = (edge["source"], edge["target"])
        expected[key] = expected.get(key, 0.0) + float(edge["value"])
    actual = {(edge.source, edge.target): float(edge.value) for edge in chart.layout.edges}
    assert actual == expected, f"flow values changed: {actual!r} != {expected!r}"
    assert all(edge.value >= 0 for edge in chart.layout.edges)
    return [f"{len(actual)} aggregated edges preserved", f"{len(chart.layout.nodes)} nodes rendered"]


def verify_hierarchy(chart, dataset):
    leaves = {row["id"]: float(row["value"]) for row in dataset["nodes"]
              if row["id"] not in {item["parent"] for item in dataset["nodes"] if item["parent"] is not None}}
    actual = {node.id: float(node.value) for node in chart.tree.nodes if not node.children}
    assert actual == leaves, f"leaf values changed: {actual!r} != {leaves!r}"
    assert abs(chart.tree.display_root.value - sum(leaves.values())) < 1e-9
    return [f"{len(leaves)} leaf values preserved",
            f"root total {chart.tree.display_root.value:g} reconciles"]


def verify_map(chart, dataset):
    expected = dict(dataset["values"])
    if chart.kind == "numeric":
        expected = {name: (None if value is None else float(value)) for name, value in expected.items()}
    else:
        expected = {name: (None if value is None else str(value)) for name, value in expected.items()}
    assert chart.data == expected, f"map values changed: {chart.data!r} != {expected!r}"
    assert len(chart.boundaries) == 36 and chart.boundaries.geometry.is_valid.all()
    return [f"{len(expected)} supplied values preserved", "36 valid geographic units rendered"]

