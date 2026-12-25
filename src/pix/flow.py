"""Premium Sankey flow chart public API."""

from __future__ import annotations

import textwrap
from typing import Any, Callable, Hashable, Iterable

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch, Rectangle

from .chart import Chart
from .core import Layout, compute_layout, normalize_edges
from .progress import progress_scope
from .themes import Theme, get_theme


def _default_formatter(value: float) -> str:
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2g}B"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2g}M"
    if abs(value) >= 10_000:
        return f"{value / 1_000:.3g}k"
    return f"{value:,.4g}"


def _wrap_label(label: object, width: int) -> str:
    """Wrap labels predictably without depending on a GUI text renderer."""
    return "\n".join(textwrap.wrap(
        str(label), width=max(10, width), break_long_words=True,
        break_on_hyphens=True, replace_whitespace=True,
    ))


def _resolve_label_centers(
    desired: list[float], heights: list[float], *, lower: float = 0.025,
    upper: float = 0.975, gap: float = 0.012,
) -> list[float]:
    """Resolve vertical label collisions while preserving visual order."""
    if not desired:
        return []
    centers = [min(desired[0], upper - heights[0] / 2)]
    for index in range(1, len(desired)):
        ceiling = centers[-1] - (heights[index - 1] + heights[index]) / 2 - gap
        centers.append(min(desired[index], ceiling))
    underflow = lower - (centers[-1] - heights[-1] / 2)
    if underflow > 0:
        centers = [center + underflow for center in centers]
    overflow = centers[0] + heights[0] / 2 - upper
    if overflow > 0:
        centers = [center - overflow for center in centers]
    return centers


def _label_side(
    node: Any, max_layer: int, estimated_width: float, edge_extension: float,
) -> tuple[str, bool]:
    """Choose an outside edge lane when it fits, otherwise an inner lane."""
    margin = 0.018
    if node.layer == 0:
        fits_outside = estimated_width + margin <= node.x0 + edge_extension
        return ("left", not fits_outside) if fits_outside else ("right", True)
    if node.layer == max_layer:
        fits_outside = estimated_width + margin <= 1 - node.x1 + edge_extension
        return ("right", not fits_outside) if fits_outside else ("left", True)
    # Every middle column owns the gap to its right. This prevents labels from
    # adjacent columns entering the same horizontal lane on dense diagrams.
    return ("right", True)


class FlowChart(Chart):
    """A rendered chart with Matplotlib figure and reusable layout geometry."""

    def __init__(self, figure: Figure, layout: Layout):
        super().__init__(figure)
        self.layout = layout


def _extract_dataframe(data: Any, source: str, target: str, value: str) -> tuple[list[Any], list[Any], list[Any]]:
    if not hasattr(data, "columns") or not hasattr(data, "__getitem__"):
        raise TypeError("data must be a pandas-like DataFrame with named columns.")
    missing = [column for column in (source, target, value) if column not in data.columns]
    if missing:
        raise ValueError("DataFrame is missing columns: " + ", ".join(map(str, missing)))
    return list(data[source]), list(data[target]), list(data[value])


def flow(
    data: Any = None,
    *,
    sources: Iterable[Hashable] | None = None,
    targets: Iterable[Hashable] | None = None,
    values: Iterable[float] | None = None,
    source: str = "source",
    target: str = "target",
    value: str = "value",
    title: str | None = None,
    subtitle: str | None = None,
    theme: str | Theme = "editorial",
    color_by: str = "source",
    value_format: Callable[[float], str] | str | None = None,
    show_values: bool = True,
    node_gap: float = 0.035,
    node_width: float = 0.018,
    layer_padding: float = 0.08,
    curvature: float = 0.42,
    figsize: tuple[float, float] | None = None,
    progress: bool | str = "auto",
) -> FlowChart:
    """Create a publication-quality Sankey flow chart.

    Pass ``sources``, ``targets``, and ``values`` or a DataFrame as ``data``.
    Duplicate connections are aggregated in first-seen order. Zero values are
    retained in the graph but draw zero-width ribbons; at least one positive
    value is required. Unbalanced nodes are represented by unused bar space.
    """
    with progress_scope("Rendered flow chart", progress=progress) as status:
        status.stage("Validating flow data")
        if data is not None:
            if any(item is not None for item in (sources, targets, values)):
                raise ValueError("Pass either data or sources/targets/values, not both.")
            sources, targets, values = _extract_dataframe(data, source, target, value)
        elif any(item is None for item in (sources, targets, values)):
            raise ValueError("sources, targets, and values are all required when data is not provided.")
        assert sources is not None and targets is not None and values is not None
        if color_by not in {"source", "target"}:
            raise ValueError("color_by must be 'source' or 'target'.")
        if not 0 <= curvature <= 1:
            raise ValueError("curvature must be between 0 and 1.")

        node_names, edges = normalize_edges(sources, targets, values)
        status.stage("Computing layered layout")
        layout = compute_layout(node_names, edges, node_width=node_width, node_gap=node_gap, layer_padding=layer_padding)
        status.stage("Rendering Sankey figure")
        style = get_theme(theme)
    max_layer = max(node.layer for node in layout.nodes)
    longest = max(len(str(node)) for node in node_names)
    busiest_layer = max(len(layer) for layer in layout.layers)
    if figsize is None:
        figsize = (
            max(9.5, 3.2 + max_layer * 2.3 + min(longest, 32) * 0.075),
            max(5.7, 3.7 + busiest_layer * 0.58),
        )
    figure, axis = plt.subplots(figsize=figsize, facecolor=style.background)
    axis.set_facecolor(style.background)
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.axis("off")

    color_index = {name: i for i, name in enumerate(node_names)}
    colors = {name: style.palette[color_index[name] % len(style.palette)] for name in node_names}
    node_lookup = {node.name: node for node in layout.nodes}

    for edge in sorted(layout.edges, key=lambda e: e.value, reverse=True):
        if edge.value == 0:
            continue
        start = node_lookup[edge.source].x1
        end = node_lookup[edge.target].x0
        bend = (end - start) * curvature
        vertices = [
            (start, edge.source_y0),
            (start + bend, edge.source_y0), (end - bend, edge.target_y0), (end, edge.target_y0),
            (end, edge.target_y1),
            (end - bend, edge.target_y1), (start + bend, edge.source_y1), (start, edge.source_y1),
            (start, edge.source_y0),
        ]
        codes = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
                 MplPath.LINETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4, MplPath.CLOSEPOLY]
        color_key = edge.source if color_by == "source" else edge.target
        axis.add_patch(PathPatch(MplPath(vertices, codes), facecolor=colors[color_key], edgecolor="none", alpha=style.ribbon_alpha, zorder=1))

    if value_format is None:
        formatter = _default_formatter
    elif isinstance(value_format, str):
        formatter = lambda number: value_format.format(number)
    elif callable(value_format):
        formatter = value_format
    else:
        raise TypeError("value_format must be a format string, callable, or None.")

    for node in layout.nodes:
        visible_height = max(node.height, 0.0025)
        axis.add_patch(Rectangle(
            (node.x0, node.y0), node.x1 - node.x0, visible_height,
            facecolor=colors[node.name], edgecolor=style.node_edge, linewidth=0.8,
            alpha=style.node_alpha, zorder=3,
        ))

    # Labels are laid out as independent typographic blocks. Their vertical
    # lanes are collision-resolved per column and shifted labels get a subtle
    # leader, which keeps dense and long-label charts readable.
    wrap_width = max(14, min(24, int(18 + figsize[0] / max(1, max_layer + 1))))
    outer_left_chars = max(
        (len(line) for name in layout.layers[0] for line in _wrap_label(name, wrap_width).splitlines()),
        default=0,
    )
    outer_right_chars = max(
        (len(line) for name in layout.layers[-1] for line in _wrap_label(name, wrap_width).splitlines()),
        default=0,
    )
    fig_width_points = figsize[0] * 72
    needed_left = (outer_left_chars * 10.0 * 0.62 + 30.0) / fig_width_points
    needed_right = (outer_right_chars * 10.0 * 0.62 + 30.0) / fig_width_points
    subplot_left = min(0.24, max(0.105, needed_left))
    subplot_right = max(0.76, min(0.895, 1.0 - needed_right))
    subplot_width = subplot_right - subplot_left
    edge_extension = subplot_left / subplot_width
    right_extension = (1.0 - subplot_right) / subplot_width
    axis_height_points = figsize[1] * 72 * (0.775 if (title or subtitle) else 0.855)
    axis_width_points = fig_width_points * subplot_width
    for layer_no, layer_names in enumerate(layout.layers):
        nodes_in_layer = sorted(
            (node_lookup[name] for name in layer_names), key=lambda node: node.order
        )
        wrapped = [_wrap_label(node.name, wrap_width) for node in nodes_in_layer]
        line_counts = [label.count("\n") + 1 for label in wrapped]
        label_heights = [
            (lines * 10.0 * 1.18 + (10.0 if show_values else 0) + 5.0) / axis_height_points
            for lines in line_counts
        ]
        desired = [(node.y0 + node.y1) / 2 for node in nodes_in_layer]
        centers = _resolve_label_centers(desired, label_heights)
        for node, label, label_y in zip(nodes_in_layer, wrapped, centers):
            longest_line = max(len(line) for line in label.splitlines())
            width_estimate = (longest_line * 10.0 * 0.56 + 10.0) / axis_width_points
            ext = right_extension if node.layer == max_layer else edge_extension
            side, internal = _label_side(node, max_layer, width_estimate, ext)
            label_x = node.x0 - 0.014 if side == "left" else node.x1 + 0.014
            alignment = "right" if side == "left" else "left"
            label_area = TextArea(label, textprops={
                "color": style.foreground, "fontsize": 10.0,
                "fontweight": "bold", "multialignment": alignment,
                "linespacing": 1.08,
            })
            children = [label_area]
            if show_values:
                children.append(TextArea(formatter(node.throughput), textprops={
                    "color": style.muted, "fontsize": 8.5,
                    "multialignment": alignment,
                }))
            content = VPacker(children=children, align=alignment, pad=0, sep=2.5)
            moved = abs(label_y - (node.y0 + node.y1) / 2) > 0.018
            anchor_x = node.x0 if side == "left" else node.x1
            annotation = AnnotationBbox(
                content,
                (anchor_x, (node.y0 + node.y1) / 2),
                xybox=(label_x, label_y),
                xycoords="data", boxcoords="data",
                box_alignment=(1, 0.5) if side == "left" else (0, 0.5),
                frameon=internal,
                bboxprops={
                    "boxstyle": "round,pad=0.32,rounding_size=0.12",
                    "facecolor": style.background,
                    "edgecolor": "none",
                    "alpha": style.label_box_alpha,
                },
                arrowprops={
                    "arrowstyle": "-", "color": style.muted,
                    "alpha": 0.55, "linewidth": 0.65,
                    "shrinkA": 3, "shrinkB": 2,
                } if moved else None,
                pad=0.0, zorder=5,
                annotation_clip=False,
            )
            axis.add_artist(annotation)

    if title:
        figure.text(0.055, 0.955, title, ha="left", va="top", fontsize=18.5, fontweight="bold", color=style.foreground)
    if subtitle:
        figure.text(0.055, 0.902, subtitle, ha="left", va="top", fontsize=10.0, color=style.muted)
    figure.subplots_adjust(left=subplot_left, right=subplot_right, bottom=0.07, top=0.845 if (title or subtitle) else 0.925)
    return FlowChart(figure, layout)

