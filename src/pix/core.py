"""Graph normalization and deterministic Sankey geometry."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Hashable, Iterable, Sequence

import numpy as np


@dataclass(frozen=True)
class FlowEdge:
    source: Hashable
    target: Hashable
    value: float


@dataclass
class NodeGeometry:
    name: Hashable
    index: int
    layer: int
    order: int
    x0: float
    x1: float
    y0: float
    y1: float
    inflow: float
    outflow: float

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def throughput(self) -> float:
        return max(self.inflow, self.outflow)


@dataclass
class EdgeGeometry:
    source: Hashable
    target: Hashable
    value: float
    source_y0: float
    source_y1: float
    target_y0: float
    target_y1: float

    @property
    def width(self) -> float:
        return self.source_y1 - self.source_y0


@dataclass
class Layout:
    nodes: list[NodeGeometry]
    edges: list[EdgeGeometry]
    scale: float
    layers: list[list[Hashable]]


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    try:
        result = value != value
        return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except Exception:
        return False


def normalize_edges(
    sources: Iterable[Hashable], targets: Iterable[Hashable], values: Iterable[float]
) -> tuple[list[Hashable], list[FlowEdge]]:
    """Validate inputs, discover nodes stably, and aggregate duplicate edges."""
    sources, targets, values = list(sources), list(targets), list(values)
    if not (len(sources) == len(targets) == len(values)):
        raise ValueError("sources, targets, and values must have the same length.")
    if not sources:
        raise ValueError("At least one flow connection is required.")

    nodes: list[Hashable] = []
    seen: set[Hashable] = set()
    totals: dict[tuple[Hashable, Hashable], float] = {}
    for i, (source, target, raw_value) in enumerate(zip(sources, targets, values)):
        if _is_missing(source) or _is_missing(target):
            raise ValueError(f"Missing node name at row {i}.")
        try:
            hash(source); hash(target)
        except TypeError as exc:
            raise TypeError(f"Node names must be hashable (row {i}).") from exc
        if source == target:
            raise ValueError(f"Self-loop at {source!r} is a cycle and is not supported.")
        if isinstance(raw_value, (bool, np.bool_)):
            raise TypeError(f"Flow value at row {i} must be numeric, not boolean.")
        try:
            value = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise TypeError(f"Flow value at row {i} must be numeric; got {raw_value!r}.") from exc
        if not np.isfinite(value):
            raise ValueError(f"Flow value at row {i} must be finite; got {raw_value!r}.")
        if value < 0:
            raise ValueError(f"Flow value at row {i} is negative ({value:g}); only nonnegative flows are supported.")
        for node in (source, target):
            if node not in seen:
                seen.add(node)
                nodes.append(node)
        key = (source, target)
        totals[key] = totals.get(key, 0.0) + value

    if not any(totals.values()):
        raise ValueError("At least one flow value must be greater than zero.")
    return nodes, [FlowEdge(s, t, v) for (s, t), v in totals.items()]


def assign_layers(nodes: Sequence[Hashable], edges: Sequence[FlowEdge]) -> dict[Hashable, int]:
    """Assign DAG layers using stable Kahn ordering and longest paths."""
    successors: dict[Hashable, list[Hashable]] = {n: [] for n in nodes}
    indegree = {n: 0 for n in nodes}
    for edge in edges:
        successors[edge.source].append(edge.target)
        indegree[edge.target] += 1
    queue = [n for n in nodes if indegree[n] == 0]
    layer = {n: 0 for n in nodes}
    processed: list[Hashable] = []
    cursor = 0
    while cursor < len(queue):
        node = queue[cursor]
        cursor += 1
        processed.append(node)
        for target in successors[node]:
            layer[target] = max(layer[target], layer[node] + 1)
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    if len(processed) != len(nodes):
        cyclic = [str(n) for n in nodes if indegree[n] > 0]
        raise ValueError("Cycles are not supported; cycle involves: " + ", ".join(cyclic))
    return layer


def order_layers(
    nodes: Sequence[Hashable], edges: Sequence[FlowEdge], layer_of: dict[Hashable, int]
) -> list[list[Hashable]]:
    """Use deterministic weighted barycentric sweeps to reduce crossings."""
    count = max(layer_of.values()) + 1
    layers = [[n for n in nodes if layer_of[n] == layer] for layer in range(count)]
    incoming: dict[Hashable, list[tuple[Hashable, float]]] = defaultdict(list)
    outgoing: dict[Hashable, list[tuple[Hashable, float]]] = defaultdict(list)
    for edge in edges:
        incoming[edge.target].append((edge.source, edge.value))
        outgoing[edge.source].append((edge.target, edge.value))

    stable_index = {n: i for i, n in enumerate(nodes)}
    def normalized_positions() -> dict[Hashable, float]:
        return {
            node: (index / (len(layer) - 1) if len(layer) > 1 else 0.5)
            for layer in layers
            for index, node in enumerate(layer)
        }

    for _ in range(8):
        positions = normalized_positions()
        for layer_no in range(1, count):
            def forward_key(node: Hashable) -> tuple[float, int]:
                peers = incoming[node]
                total = sum(max(weight, 1e-15) for _, weight in peers)
                bary = sum(positions[p] * max(w, 1e-15) for p, w in peers) / total if peers else positions[node]
                return bary, stable_index[node]
            layers[layer_no].sort(key=forward_key)
        positions = normalized_positions()
        for layer_no in range(count - 2, -1, -1):
            def backward_key(node: Hashable) -> tuple[float, int]:
                peers = outgoing[node]
                total = sum(max(weight, 1e-15) for _, weight in peers)
                bary = sum(positions[p] * max(w, 1e-15) for p, w in peers) / total if peers else positions[node]
                return bary, stable_index[node]
            layers[layer_no].sort(key=backward_key)
    return layers


def compute_layout(
    nodes: Sequence[Hashable],
    edges: Sequence[FlowEdge],
    *,
    node_width: float = 0.018,
    node_gap: float = 0.035,
    layer_padding: float = 0.08,
) -> Layout:
    if not 0 < node_width < 0.2:
        raise ValueError("node_width must be between 0 and 0.2.")
    if not 0 <= node_gap < 0.5:
        raise ValueError("node_gap must be between 0 and 0.5.")
    if not 0 <= layer_padding < 0.45:
        raise ValueError("layer_padding must be between 0 and 0.45.")

    layer_of = assign_layers(nodes, edges)
    layers = order_layers(nodes, edges, layer_of)
    inflow = {n: 0.0 for n in nodes}
    outflow = {n: 0.0 for n in nodes}
    for edge in edges:
        outflow[edge.source] += edge.value
        inflow[edge.target] += edge.value
    throughput = {n: max(inflow[n], outflow[n]) for n in nodes}

    usable_height = 1.0 - 2 * layer_padding
    effective_gaps: dict[int, float] = {}
    scale_candidates = []
    for layer_no, layer in enumerate(layers):
        # Dense columns still need room for non-zero nodes. Adapt only the
        # decorative gap; flow quantities and their common scale stay exact.
        max_gap = usable_height * 0.42 / max(1, len(layer) - 1)
        effective_gap = min(node_gap, max_gap)
        effective_gaps[layer_no] = effective_gap
        gap_total = effective_gap * max(0, len(layer) - 1)
        scale_candidates.append((usable_height - gap_total) / sum(throughput[n] for n in layer))
    scale = min(scale_candidates)

    node_geometries: list[NodeGeometry] = []
    max_layer = max(1, len(layers) - 1)
    for layer_no, layer in enumerate(layers):
        heights = [throughput[n] * scale for n in layer]
        effective_gap = effective_gaps[layer_no]
        total_height = sum(heights) + effective_gap * max(0, len(layer) - 1)
        cursor = 0.5 + total_height / 2
        x_center = layer_padding + (1 - 2 * layer_padding) * layer_no / max_layer
        for order, (node, height) in enumerate(zip(layer, heights)):
            y1 = cursor
            y0 = y1 - height
            node_geometries.append(NodeGeometry(
                node, nodes.index(node), layer_no, order,
                x_center - node_width / 2, x_center + node_width / 2,
                y0, y1, inflow[node], outflow[node],
            ))
            cursor = y0 - effective_gap
    by_name = {node.name: node for node in node_geometries}
    order_lookup = {node.name: node.order for node in node_geometries}
    rank_lookup = {
        node: (order_lookup[node] / (len(layers[layer_of[node]]) - 1)
               if len(layers[layer_of[node]]) > 1 else 0.5)
        for node in nodes
    }

    outgoing_edges: dict[Hashable, list[FlowEdge]] = defaultdict(list)
    incoming_edges: dict[Hashable, list[FlowEdge]] = defaultdict(list)
    for edge in edges:
        outgoing_edges[edge.source].append(edge)
        incoming_edges[edge.target].append(edge)
    for node in nodes:
        # Slots are filled from y0 (bottom) upward, while layer order zero is
        # drawn at the top. Reverse the visual order to keep nearby ribbons
        # aligned and avoid introducing crossings at their endpoints.
        outgoing_edges[node].sort(key=lambda e: (-rank_lookup[e.target], layer_of[e.target], -order_lookup[e.target]))
        incoming_edges[node].sort(key=lambda e: (-rank_lookup[e.source], layer_of[e.source], -order_lookup[e.source]))

    source_slots: dict[tuple[Hashable, Hashable], tuple[float, float]] = {}
    target_slots: dict[tuple[Hashable, Hashable], tuple[float, float]] = {}
    for node in nodes:
        geometry = by_name[node]
        out_height = outflow[node] * scale
        cursor = geometry.y0 + (geometry.height - out_height) / 2
        for edge in outgoing_edges[node]:
            width = edge.value * scale
            source_slots[(edge.source, edge.target)] = (cursor, cursor + width)
            cursor += width
        in_height = inflow[node] * scale
        cursor = geometry.y0 + (geometry.height - in_height) / 2
        for edge in incoming_edges[node]:
            width = edge.value * scale
            target_slots[(edge.source, edge.target)] = (cursor, cursor + width)
            cursor += width

    edge_geometries = [
        EdgeGeometry(edge.source, edge.target, edge.value, *source_slots[(edge.source, edge.target)], *target_slots[(edge.source, edge.target)])
        for edge in edges
    ]
    node_geometries.sort(key=lambda n: n.index)
    return Layout(node_geometries, edge_geometries, scale, layers)

