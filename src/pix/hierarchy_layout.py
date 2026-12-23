"""Validated hierarchy model and deterministic hierarchy layouts."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isclose
from typing import Hashable, Iterable, Sequence

import numpy as np


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    try:
        result = value != value
        return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except Exception:
        return False


class _SyntheticId:
    def __repr__(self) -> str:
        return "<Pix synthetic root>"


@dataclass
class HierarchyNode:
    id: Hashable
    label: str
    parent_id: Hashable | None
    explicit_value: float
    index: int
    children: list["HierarchyNode"] = field(default_factory=list)
    depth: int = 0
    value: float = 0.0
    synthetic: bool = False

    @property
    def is_leaf(self) -> bool:
        return not self.children


@dataclass
class HierarchyTree:
    nodes: list[HierarchyNode]
    roots: list[HierarchyNode]
    display_root: HierarchyNode
    by_id: dict[Hashable, HierarchyNode]
    max_depth: int
    value_mode: str


def build_hierarchy(
    ids: Iterable[Hashable],
    labels: Iterable[object],
    parents: Iterable[Hashable | None],
    values: Iterable[float],
    *,
    value_mode: str = "leaf",
) -> HierarchyTree:
    """Validate rows and construct a stable hierarchy.

    ``leaf`` mode aggregates leaves and requires internal input values to be
    zero. ``total`` mode treats every value as an explicit node total and
    requires each internal total to equal the sum of its children.
    """
    if value_mode not in {"leaf", "total"}:
        raise ValueError("value_mode must be 'leaf' or 'total'.")
    ids, labels, parents, values = list(ids), list(labels), list(parents), list(values)
    if not (len(ids) == len(labels) == len(parents) == len(values)):
        raise ValueError("ids, labels, parents, and values must have the same length.")
    if not ids:
        raise ValueError("At least one hierarchy node is required.")

    nodes: list[HierarchyNode] = []
    by_id: dict[Hashable, HierarchyNode] = {}
    for index, (node_id, label, parent, raw_value) in enumerate(zip(ids, labels, parents, values)):
        if _is_missing(node_id):
            raise ValueError(f"Missing node ID at row {index}.")
        try:
            hash(node_id)
        except TypeError as exc:
            raise TypeError(f"Node ID at row {index} must be hashable.") from exc
        if node_id in by_id:
            raise ValueError(f"Duplicate node ID {node_id!r} at row {index}.")
        if _is_missing(label):
            raise ValueError(f"Missing label at row {index}.")
        if isinstance(raw_value, (bool, np.bool_)):
            raise TypeError(f"Value at row {index} must be numeric, not boolean.")
        try:
            number = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise TypeError(f"Value at row {index} must be numeric; got {raw_value!r}.") from exc
        if not np.isfinite(number):
            raise ValueError(f"Value at row {index} must be finite; got {raw_value!r}.")
        if number < 0:
            raise ValueError(f"Value at row {index} is negative ({number:g}); values must be nonnegative.")
        parent_id = None if _is_missing(parent) else parent
        node = HierarchyNode(node_id, str(label), parent_id, number, index)
        nodes.append(node)
        by_id[node_id] = node

    for node in nodes:
        if node.parent_id is None:
            continue
        if node.parent_id == node.id:
            raise ValueError(f"Node {node.id!r} cannot be its own parent; cycle detected.")
        if node.parent_id not in by_id:
            raise ValueError(f"Orphan node {node.id!r}: parent {node.parent_id!r} does not exist.")
        by_id[node.parent_id].children.append(node)

    state: dict[Hashable, int] = {node.id: 0 for node in nodes}

    def visit(node: HierarchyNode, trail: list[Hashable]) -> None:
        if state[node.id] == 1:
            cycle = trail[trail.index(node.id):] + [node.id]
            raise ValueError("Cycle detected: " + " -> ".join(map(str, cycle)))
        if state[node.id] == 2:
            return
        state[node.id] = 1
        for child in node.children:
            visit(child, trail + [child.id])
        state[node.id] = 2

    for node in nodes:
        if state[node.id] == 0:
            visit(node, [node.id])

    roots = [node for node in nodes if node.parent_id is None]
    if not roots:
        raise ValueError("Hierarchy has no root node.")

    def aggregate(node: HierarchyNode, depth: int) -> float:
        node.depth = depth
        if node.is_leaf:
            node.value = node.explicit_value
            return node.value
        child_total = sum(aggregate(child, depth + 1) for child in node.children)
        if value_mode == "leaf":
            if not isclose(node.explicit_value, 0.0, abs_tol=1e-12):
                raise ValueError(
                    f"Internal node {node.id!r} has value {node.explicit_value:g} in leaf mode; "
                    "use 0 for internal nodes or value_mode='total'."
                )
            node.value = child_total
        else:
            tolerance = max(1e-9, abs(node.explicit_value) * 1e-9)
            if not isclose(node.explicit_value, child_total, rel_tol=1e-9, abs_tol=tolerance):
                raise ValueError(
                    f"Parent total mismatch for {node.id!r}: explicit value {node.explicit_value:g} "
                    f"does not equal child sum {child_total:g}."
                )
            node.value = node.explicit_value
        return node.value

    for root in roots:
        aggregate(root, 0)
    if not any(root.value > 0 for root in roots):
        raise ValueError("At least one leaf value must be greater than zero.")

    if len(roots) == 1:
        display_root = roots[0]
    else:
        display_root = HierarchyNode(_SyntheticId(), "", None, 0.0, -1, roots, -1, sum(r.value for r in roots), True)
    max_depth = max(node.depth for node in nodes)
    return HierarchyTree(nodes, roots, display_root, by_id, max_depth, value_mode)


def ordered_children(node: HierarchyNode) -> list[HierarchyNode]:
    """Value-descending order with stable input order as the tie-breaker."""
    return sorted(node.children, key=lambda child: (-child.value, child.index))


@dataclass(frozen=True)
class TreemapRect:
    node_id: Hashable
    x: float
    y: float
    width: float
    height: float
    depth: int
    value: float
    top_id: Hashable
    parent_id: Hashable | None

    @property
    def area(self) -> float:
        return self.width * self.height


@dataclass
class TreemapLayout:
    rectangles: list[TreemapRect]
    width: float = 1.0
    height: float = 1.0


def _worst(row: Sequence[float], side: float) -> float:
    if not row or min(row) <= 0 or side <= 0:
        return float("inf")
    total = sum(row)
    return max((side * side * max(row)) / (total * total), (total * total) / (side * side * min(row)))


def _layout_row(row: Sequence[tuple[HierarchyNode, float]], x: float, y: float, w: float, h: float):
    total = sum(area for _, area in row)
    result = []
    if w >= h:
        row_height = total / w if w else 0
        cursor = x
        for node, area in row:
            item_width = area / row_height if row_height else 0
            result.append((node, cursor, y, item_width, row_height))
            cursor += item_width
        return result, (x, y + row_height, w, max(0.0, h - row_height))
    row_width = total / h if h else 0
    cursor = y
    for node, area in row:
        item_height = area / row_width if row_width else 0
        result.append((node, x, cursor, row_width, item_height))
        cursor += item_height
    return result, (x + row_width, y, max(0.0, w - row_width), h)


def _squarify(nodes: Sequence[HierarchyNode], x: float, y: float, w: float, h: float):
    positive = [node for node in nodes if node.value > 0]
    total = sum(node.value for node in positive)
    if not positive or total <= 0 or w <= 0 or h <= 0:
        return []
    remaining = [(node, node.value / total * w * h) for node in positive]
    output = []
    row: list[tuple[HierarchyNode, float]] = []
    bounds = (x, y, w, h)
    while remaining:
        candidate = remaining[0]
        # _layout_row spans the container's long side. The aspect-ratio
        # quality measure must use that same side; using the short side
        # degenerates wide containers into unreadable horizontal strips.
        side = max(bounds[2], bounds[3])
        if not row or _worst([area for _, area in row] + [candidate[1]], side) <= _worst([area for _, area in row], side):
            row.append(candidate)
            remaining.pop(0)
        else:
            placed, bounds = _layout_row(row, *bounds)
            output.extend(placed)
            row = []
    if row:
        placed, _ = _layout_row(row, *bounds)
        output.extend(placed)
    return output


def treemap_layout(
    tree: HierarchyTree,
    *,
    padding: float = 0.006,
    presentation: str = "classic",
) -> TreemapLayout:
    if not 0 <= padding < 0.05:
        raise ValueError("padding must be between 0 and 0.05.")
    if presentation not in {"classic", "story", "minimal", "editorial", "detailed"}:
        raise ValueError("Unknown hierarchy presentation.")
    rectangles: list[TreemapRect] = []

    def descend(parent: HierarchyNode, x: float, y: float, w: float, h: float, top_id: Hashable | None) -> None:
        children = ordered_children(parent)
        for child, cx, cy, cw, ch in _squarify(children, x, y, w, h):
            branch_id = child.id if top_id is None else top_id
            rectangles.append(TreemapRect(child.id, cx, cy, cw, ch, child.depth, child.value, branch_id, parent.id if not parent.synthetic else None))
            if child.children:
                # Stronger separation at the branch level, quieter spacing
                # deeper in the tree. This preserves all allocated sibling
                # areas while avoiding a stack of equally heavy outlines.
                if presentation != "classic":
                    # Editorial labels and separators overlay the encoded
                    # geometry. No decorative header or gutter consumes area.
                    inset = 0.0
                    header = 0.0
                else:
                    level_scale = 1.35 if child.depth <= 1 else 0.68
                    inset = min(padding * level_scale, cw * 0.075, ch * 0.075)
                    header = min(0.036 if child.depth <= 1 else 0.029, ch * 0.14) if cw > 0.11 and ch > 0.09 else 0.0
                descend(
                    child, cx + inset, cy + inset,
                    max(0.0, cw - 2 * inset),
                    max(0.0, ch - 2 * inset - header),
                    branch_id,
                )

    root = tree.display_root
    if root.children:
        descend(root, 0.0, 0.0, 1.0, 1.0, None)
    else:
        rectangles.append(TreemapRect(root.id, 0, 0, 1, 1, 0, root.value, root.id, None))
    return TreemapLayout(rectangles)


@dataclass(frozen=True)
class SunburstSector:
    node_id: Hashable
    theta1: float
    theta2: float
    r0: float
    r1: float
    ring: int
    value: float
    top_id: Hashable
    parent_id: Hashable | None

    @property
    def span(self) -> float:
        return self.theta2 - self.theta1


@dataclass
class SunburstLayout:
    sectors: list[SunburstSector]
    inner_radius: float
    ring_width: float
    ring_count: int
    center_node: HierarchyNode | None
    ring_boundaries: tuple[float, ...]


def sunburst_layout(
    tree: HierarchyTree,
    *,
    start_angle: float = 90,
    clockwise: bool = True,
    inner_radius: float = 0.22,
) -> SunburstLayout:
    if not 0 <= inner_radius < 0.8:
        raise ValueError("inner_radius must be between 0 and 0.8.")
    root = tree.display_root
    hide_root = not root.synthetic and bool(root.children)
    if hide_root:
        first_nodes = ordered_children(root)
        center_node = root
        max_ring = max((node.depth for node in tree.nodes), default=0)
    else:
        first_nodes = ordered_children(root) if root.synthetic else [root]
        center_node = None
        max_ring = max((node.depth + 1 for node in tree.nodes), default=1)
    ring_count = max(1, max_ring)
    ring_width = (1.0 - inner_radius) / ring_count
    # Inner levels receive a little more radial room because they carry the
    # hierarchy's strongest labels. The normalized boundaries still end at
    # radius 1 and do not affect any angular/value calculation.
    if ring_count == 1:
        weights = [1.0]
    else:
        weights = np.linspace(1.14, 0.86, ring_count).tolist()
    scale = (1.0 - inner_radius) / sum(weights)
    ring_boundaries = [inner_radius]
    for weight in weights:
        ring_boundaries.append(ring_boundaries[-1] + weight * scale)
    ring_boundaries[-1] = 1.0
    sectors: list[SunburstSector] = []
    sign = -1.0 if clockwise else 1.0

    def place(nodes: Sequence[HierarchyNode], start: float, total_span: float, ring: int, top_id: Hashable | None, parent_id: Hashable | None) -> None:
        total = sum(node.value for node in nodes)
        if total <= 0:
            return
        cursor = start
        for node in nodes:
            span = total_span * node.value / total
            end = cursor + sign * span
            branch = node.id if top_id is None else top_id
            sectors.append(SunburstSector(
                node.id, min(cursor, end), max(cursor, end),
                ring_boundaries[ring],
                ring_boundaries[ring + 1],
                ring, node.value, branch, parent_id,
            ))
            if node.children:
                place(ordered_children(node), cursor, span, ring + 1, branch, node.id)
            cursor = end

    place(first_nodes, start_angle, 360.0, 0, None, root.id if hide_root else None)
    return SunburstLayout(sectors, inner_radius, ring_width, ring_count, center_node, tuple(ring_boundaries))

