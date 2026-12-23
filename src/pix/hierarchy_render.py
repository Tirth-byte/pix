"""Matplotlib renderers for Pix hierarchy layouts."""

from __future__ import annotations

import math
import textwrap
import warnings
from dataclasses import dataclass
from typing import Callable, Hashable

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Circle, FancyBboxPatch, Patch, Rectangle, Wedge
from matplotlib.transforms import Bbox

from .hierarchy_layout import HierarchyTree, SunburstLayout, TreemapLayout
from .themes import Theme, get_hierarchy_design


@dataclass(frozen=True)
class _EditorialGrid:
    axis_rect: tuple[float, float, float, float]
    compact: bool
    panel_left: float
    panel_right: float
    content_top: float


def _editorial_grid(
    figsize: tuple[float, float],
    *,
    chart_type: str,
    has_heading: bool,
    show_summary: bool,
) -> _EditorialGrid:
    """Return the shared header / chart / summary / footer composition."""
    ratio = figsize[0] / figsize[1]
    compact = ratio < 1.24 or figsize[0] < 8.4
    content_top = (0.79 if show_summary else 0.82) if has_heading else 0.92
    if not show_summary:
        left = 0.055 if chart_type == "treemap" else 0.070
        width = 0.890 if chart_type == "treemap" else 0.860
        return _EditorialGrid(
            (left, 0.075, width, max(0.58, content_top - 0.075)),
            compact, 0.055, 0.945, content_top,
        )
    if compact:
        bottom = 0.205
        left = 0.070 if chart_type == "sunburst" else 0.055
        width = 0.860 if chart_type == "sunburst" else 0.890
        return _EditorialGrid(
            (left, bottom, width, max(0.46, content_top - bottom)),
            True, 0.055, 0.945, content_top,
        )
    return _EditorialGrid(
        (0.055, 0.075, 0.665, max(0.56, content_top - 0.075)),
        False, 0.750, 0.950, content_top,
    )


def _font(
    style: Theme,
    size: float,
    *,
    weight: str = "normal",
    display: bool = False,
) -> FontProperties:
    typography = get_hierarchy_design(style).typography
    family = typography.display_family if display else typography.family
    return FontProperties(family=list(family), size=size, weight=weight)


def _measure(renderer, text: str, properties: FontProperties, *, linespacing: float = 1.05) -> tuple[float, float]:
    """Measure a text block with the active Matplotlib backend renderer."""
    lines = text.splitlines() or [""]
    widths: list[float] = []
    heights: list[float] = []
    minimum_line_height = renderer.points_to_pixels(properties.get_size_in_points()) * linespacing
    for line in lines:
        width, height, descent = renderer.get_text_width_height_descent(line or " ", properties, ismath=False)
        widths.append(width)
        heights.append(max(minimum_line_height, height + descent))
    return max(widths, default=0.0), sum(heights)


def _wrap_measured(
    renderer,
    text: str,
    properties: FontProperties,
    max_width: float,
    *,
    max_lines: int = 2,
) -> str | None:
    """Greedily wrap using renderer metrics; suppress unbreakable overflow."""
    words = text.split()
    if not words:
        return None
    lines: list[str] = []
    current = words[0]
    if _measure(renderer, current, properties)[0] > max_width:
        return None
    for word in words[1:]:
        candidate = f"{current} {word}"
        if _measure(renderer, candidate, properties)[0] <= max_width:
            current = candidate
            continue
        lines.append(current)
        current = word
        if len(lines) >= max_lines or _measure(renderer, current, properties)[0] > max_width:
            return None
    lines.append(current)
    if len(lines) > max_lines:
        return None
    return "\n".join(lines)


def _fit_measured_text(
    renderer,
    text: str,
    style: Theme,
    *,
    max_width: float,
    max_height: float,
    preferred: float,
    minimum: float,
    maximum: float,
    weight: str = "normal",
    display: bool = False,
    max_lines: int = 2,
    linespacing: float = 1.0,
) -> tuple[str, FontProperties, float, float] | None:
    """Choose the largest readable measured type that fits a region."""
    size = min(maximum, max(minimum, preferred))
    while size >= minimum - 1e-9:
        properties = _font(style, size, weight=weight, display=display)
        wrapped = _wrap_measured(renderer, text, properties, max_width, max_lines=max_lines)
        if wrapped is not None:
            width, height = _measure(renderer, wrapped, properties, linespacing=linespacing)
            if width <= max_width and height <= max_height:
                return wrapped, properties, width, height
        size -= 0.5
    return None


def _overlaps(left: Bbox, right: Bbox, *, pad: float = 1.0) -> bool:
    return not (
        left.x1 + pad <= right.x0 or right.x1 + pad <= left.x0
        or left.y1 + pad <= right.y0 or right.y1 + pad <= left.y0
    )


def _display_to_data(axis, x: float, y: float) -> tuple[float, float]:
    return tuple(axis.transData.inverted().transform((x, y)))


def _set_text_metadata(text, *, role: str, patch=None, node_id=None, percentage=None, value=None) -> None:
    text._pix_role = role
    if patch is not None:
        text._pix_region_patch = patch
        text.set_clip_path(patch)
    if node_id is not None:
        text._pix_node_id = node_id
    if percentage is not None:
        text._pix_percentage = percentage
    if value is not None:
        text._pix_value = value


def _mix(color: str, background: str, amount: float) -> tuple[float, float, float]:
    foreground = mcolors.to_rgb(color)
    backdrop = mcolors.to_rgb(background)
    amount = min(0.72, max(0.0, amount))
    return tuple((1 - amount) * channel + amount * base for channel, base in zip(foreground, backdrop))


def _text_color(fill: tuple[float, float, float], style: Theme) -> str:
    def relative_luminance(rgb: tuple[float, float, float]) -> float:
        channels = tuple(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in rgb)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    luminance = relative_luminance(fill)
    dark, light = mcolors.to_rgb("#172027"), mcolors.to_rgb("#F7F8FA")
    dark_ratio = (luminance + 0.05) / (relative_luminance(dark) + 0.05)
    light_ratio = (relative_luminance(light) + 0.05) / (luminance + 0.05)
    return "#172027" if dark_ratio >= light_ratio else "#F7F8FA"


def _branch_colors(tree: HierarchyTree, style: Theme) -> dict[Hashable, str]:
    roots = tree.display_root.children if tree.display_root.children else [tree.display_root]
    return {node.id: style.palette[index % len(style.palette)] for index, node in enumerate(roots)}


def _add_heading(
    figure: Figure,
    title: str | None,
    subtitle: str | None,
    style: Theme,
    *,
    story: bool = False,
    compact: bool = False,
) -> None:
    design = get_hierarchy_design(style)
    typography = design.typography
    title_size = typography.title * (0.86 if compact else 1.0) if story else 18.5
    subtitle_y = 0.900 if story else 0.902
    if title:
        title_artist = figure.text(
            0.055, 0.955, title, ha="left", va="top", fontsize=title_size,
            fontproperties=_font(style, title_size, weight="bold", display=True), color=style.foreground,
        )
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        title_bounds = title_artist.get_window_extent(renderer)
        subtitle_y = (
            title_bounds.y0 - renderer.points_to_pixels(3.2)
        ) / figure.bbox.height
    if subtitle:
        figure.text(
            0.055, subtitle_y, subtitle, ha="left", va="top",
            fontproperties=_font(style, typography.subtitle), color=style.muted,
        )


def _top_nodes(tree: HierarchyTree):
    return tree.display_root.children if tree.display_root.children else [tree.display_root]


def _add_notes(figure: Figure, source: str | None, footer: str | None, style: Theme) -> None:
    typography = get_hierarchy_design(style).typography
    if source:
        figure.text(0.055, 0.028, f"Source: {source}", ha="left", va="bottom", fontproperties=_font(style, typography.footnote), color=style.muted)
    if footer:
        figure.text(0.945, 0.028, footer, ha="right", va="bottom", fontproperties=_font(style, typography.footnote), color=style.muted)


def _add_editorial_summary(
    figure: Figure,
    tree: HierarchyTree,
    colors: dict[Hashable, str | tuple[float, float, float]],
    formatter: Callable[[float], str],
    style: Theme,
    grid: _EditorialGrid,
) -> None:
    """Add the shared data-derived category summary to story layouts."""
    typography = get_hierarchy_design(style).typography
    total = tree.display_root.value or 1.0
    nodes = sorted(_top_nodes(tree), key=lambda node: (-node.value, node.index))[:4 if not grid.compact else 3]
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    if grid.compact:
        figure.text(
            grid.panel_left, 0.168, "LARGEST CATEGORIES", ha="left", va="top",
            fontproperties=_font(style, typography.section, weight="bold"), color=style.muted,
        )
        gap = 0.022
        width = (grid.panel_right - grid.panel_left - gap * (len(nodes) - 1)) / max(1, len(nodes))
        for index, node in enumerate(nodes):
            x = grid.panel_left + index * (width + gap)
            color = colors[node.id]
            figure.add_artist(Rectangle((x, 0.142), width, 0.004, transform=figure.transFigure, facecolor=color, edgecolor="none"))
            name_prop = _font(style, typography.secondary_name, weight="bold")
            wrapped = _wrap_measured(renderer, node.label, name_prop, figure.bbox.width * width, max_lines=2)
            name_height = 0.0
            if wrapped:
                figure.text(x, 0.130, wrapped, ha="left", va="top", fontproperties=name_prop, color=style.foreground)
                name_height = _measure(renderer, wrapped, name_prop)[1]
            percentage = node.value / total * 100
            value_y = min(0.093, 0.130 - name_height / figure.bbox.height - 0.008)
            value = figure.text(
                x, value_y, formatter(node.value), ha="left", va="top",
                fontproperties=_font(style, typography.primary_name, weight="bold", display=True), color=style.foreground,
            )
            _set_text_metadata(value, role="summary_value", node_id=node.id, value=node.value)
            share = figure.text(
                x + width, value_y, f"{percentage:.1f}%", ha="right", va="top",
                fontproperties=_font(style, typography.percentage), color=style.muted,
            )
            _set_text_metadata(share, role="summary_percentage", node_id=node.id, percentage=percentage)
        return

    panel_width = grid.panel_right - grid.panel_left
    figure.text(
        grid.panel_left, grid.content_top, "LARGEST CATEGORIES", ha="left", va="top",
        fontproperties=_font(style, typography.section, weight="bold"), color=style.muted,
    )
    row_top = grid.content_top - 0.057
    row_height = min(0.180, max(0.125, (grid.content_top - 0.130) / max(1, len(nodes))))
    for index, node in enumerate(nodes):
        y = row_top - index * row_height
        color = colors[node.id]
        figure.add_artist(Rectangle(
            (grid.panel_left, y + 0.018), panel_width, 0.004,
            transform=figure.transFigure, facecolor=color, edgecolor="none",
        ))
        name_prop = _font(style, typography.secondary_name, weight="bold")
        wrapped = _wrap_measured(renderer, node.label, name_prop, figure.bbox.width * panel_width, max_lines=3)
        name_height = 0.0
        if wrapped:
            figure.text(grid.panel_left, y, wrapped, ha="left", va="top", fontproperties=name_prop, color=style.foreground)
            name_height = _measure(renderer, wrapped, name_prop)[1]
        percentage = node.value / total * 100
        value_y = y - name_height / figure.bbox.height - 0.014
        value = figure.text(
            grid.panel_left, value_y, formatter(node.value), ha="left", va="top",
            fontproperties=_font(style, typography.primary_value * 0.78, weight="bold", display=True), color=style.foreground,
        )
        _set_text_metadata(value, role="summary_value", node_id=node.id, value=node.value)
        share = figure.text(
            grid.panel_right, value_y + 0.006, f"{percentage:.1f}%", ha="right", va="top",
            fontproperties=_font(style, typography.percentage), color=style.muted,
        )
        _set_text_metadata(share, role="summary_percentage", node_id=node.id, percentage=percentage)


def _fit_lines(label: str, characters: int, max_lines: int = 2) -> str | None:
    lines = textwrap.wrap(label, width=max(4, characters), break_long_words=True, break_on_hyphens=True)
    if not lines or len(lines) > max_lines:
        return None
    return "\n".join(lines)


def _inside(outer, inner, pad: float = 1.5) -> bool:
    return (
        inner.x0 >= outer.x0 + pad and inner.x1 <= outer.x1 - pad
        and inner.y0 >= outer.y0 + pad and inner.y1 <= outer.y1 - pad
    )


def _text_inside_wedge(axis, renderer, text_artist, wedge: Wedge, *, pad_px: float = 2.0, samples_per_edge: int = 9) -> bool:
    """Return True only when the entire rotated text block fits strictly inside the curved wedge."""
    rot = text_artist.get_rotation()
    ang = math.radians(rot)
    cos_a, sin_a = math.cos(ang), math.sin(ang)
    prop = text_artist.get_fontproperties()
    raw_ls = getattr(text_artist, "_linespacing", 1.05)
    ls = float(raw_ls) if isinstance(raw_ls, (int, float)) else 1.05
    w_px, h_px = _measure(renderer, text_artist.get_text(), prop, linespacing=ls)
    ha = text_artist.get_horizontalalignment()
    va = text_artist.get_verticalalignment()
    ax_px, ay_px = axis.transData.transform(text_artist.get_position())
    x0, x1 = (-w_px / 2, w_px / 2) if ha == "center" else ((0.0, w_px) if ha == "left" else (-w_px, 0.0))
    y0, y1 = (-h_px / 2, h_px / 2) if va == "center" else ((0.0, h_px) if va == "bottom" else (-h_px, 0.0))

    origin = axis.transData.transform((0.0, 0.0))
    unit_px = abs(axis.transData.transform((1.0, 0.0))[0] - origin[0])
    pad_data = pad_px / max(unit_px, 1e-6)
    cx, cy = wedge.center
    r1 = wedge.r - pad_data
    r0 = max(0.0, wedge.r - wedge.width + pad_data)
    if r1 <= r0:
        return False
    span = (wedge.theta2 - wedge.theta1) % 360.0
    if span == 0.0 and wedge.theta2 > wedge.theta1:
        span = 360.0
    full_circle = span >= 359.99
    t1 = wedge.theta1 % 360.0

    inv = axis.transData.inverted()
    edges = (
        ((x0, y0), (x1, y0)),
        ((x1, y0), (x1, y1)),
        ((x1, y1), (x0, y1)),
        ((x0, y1), (x0, y0)),
    )
    for (sx, sy), (ex, ey) in edges:
        for k in range(samples_per_edge):
            t = k / max(1, samples_per_edge - 1)
            lx = sx + (ex - sx) * t
            ly = sy + (ey - sy) * t
            rx = ax_px + lx * cos_a - ly * sin_a
            ry = ay_px + lx * sin_a + ly * cos_a
            dx_d, dy_d = inv.transform((rx, ry))
            dx, dy = dx_d - cx, dy_d - cy
            r = math.hypot(dx, dy)
            if r < r0 or r > r1:
                return False
            if not full_circle:
                deg = math.degrees(math.atan2(dy, dx)) % 360.0
                rel = (deg - t1) % 360.0
                pad_deg = math.degrees(pad_data / max(r, 1e-6))
                if rel < pad_deg or rel > span - pad_deg:
                    return False
    return True


def _resolve_callout_y(items: list[tuple[object, float, float]], minimum_gap: float = 0.13) -> dict[Hashable, float]:
    """Resolve exterior callout collisions independently on each side."""
    resolved: dict[Hashable, float] = {}
    for side in (-1, 1):
        group = sorted((item for item in items if (1 if item[1] >= 0 else -1) == side), key=lambda item: item[2])
        if not group:
            continue
        positions = [max(-1.08, min(1.08, y)) for _, _, y in group]
        for index in range(1, len(positions)):
            positions[index] = max(positions[index], positions[index - 1] + minimum_gap)
        overflow = positions[-1] - 1.08
        if overflow > 0:
            positions = [position - overflow for position in positions]
        for (sector, _, _), position in zip(group, positions):
            resolved[sector.node_id] = position
    return resolved


def _render_story_treemap(
    tree: HierarchyTree,
    layout: TreemapLayout,
    style: Theme,
    formatter: Callable[[float], str],
    *,
    title: str | None,
    subtitle: str | None,
    show_values: bool,
    label_mode: str,
    detail: str,
    show_summary: bool,
    show_percentages: bool,
    source: str | None,
    footer: str | None,
    figsize: tuple[float, float],
) -> Figure:
    """Render the approved full-geometry editorial treemap composition."""
    figure = plt.figure(figsize=figsize, facecolor=style.background)
    grid = _editorial_grid(
        figsize, chart_type="treemap", has_heading=bool(title or subtitle),
        show_summary=show_summary,
    )
    axis = figure.add_axes(grid.axis_rect, facecolor=style.background)
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.axis("off")
    design = get_hierarchy_design(style)
    typography = design.typography
    branch_colors = _branch_colors(tree, style)
    node_lookup = tree.by_id
    patches: dict[Hashable, Rectangle] = {}
    fills: dict[Hashable, tuple[float, float, float]] = {}

    # Parents establish the family color; descendants cover them without any
    # inset or header subtraction. Separators are strokes over exact geometry.
    for rectangle in layout.rectangles:
        node = node_lookup[rectangle.node_id]
        base = branch_colors.get(rectangle.top_id, style.palette[0])
        if rectangle.depth <= 1:
            amount = 0.08
        elif node.children:
            amount = 0.34 + min(0.12, (rectangle.depth - 2) * 0.06)
        else:
            amount = 0.55 + ((node.index % 4) - 1.5) * 0.035
        fill = _mix(base, style.background, amount)
        fills[node.id] = fill
        patch = Rectangle(
            (rectangle.x, rectangle.y), rectangle.width, rectangle.height,
            facecolor=fill,
            edgecolor=mcolors.to_rgba(style.background, 0.94),
            linewidth=0.75 if node.children else 0.55,
            zorder=1 + rectangle.depth * 0.02,
        )
        axis.add_patch(patch)
        patches[node.id] = patch

    # Reassert primary group boundaries above descendants.
    primary_rectangles = [
        rectangle for rectangle in layout.rectangles
        if rectangle.parent_id == tree.display_root.id or (tree.display_root.synthetic and rectangle.parent_id is None)
    ]
    for rectangle in primary_rectangles:
        axis.add_patch(Rectangle(
            (rectangle.x, rectangle.y), rectangle.width, rectangle.height,
            facecolor="none", edgecolor=branch_colors[rectangle.node_id],
            linewidth=1.45, zorder=3,
        ))

    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    reserved: list[Bbox] = []
    total = tree.display_root.value or 1.0

    if label_mode != "none":
        for rectangle in primary_rectangles:
            node = node_lookup[rectangle.node_id]
            patch = patches[node.id]
            bounds = patch.get_window_extent(renderer)
            regular_inset = renderer.points_to_pixels(typography.footnote * 0.75)
            inset = min(regular_inset, max(3.0, bounds.height * 0.12))
            available_width = max(0.0, min(bounds.width - 2 * inset, bounds.width * 0.76))
            available_height = max(0.0, bounds.height - 2 * inset)
            # Area, not the shortest side alone, determines prominence. This
            # keeps a wide, shallow but important division from receiving
            # footnote-sized typography.
            geometry_scale = min(1.55, max(0.90, math.sqrt(bounds.width * bounds.height) / 450.0))
            name_fit = _fit_measured_text(
                renderer, node.label.upper(), style,
                max_width=available_width, max_height=available_height,
                preferred=typography.primary_name * geometry_scale,
                minimum=max(typography.minimum, 8.0), maximum=16.0,
                weight="bold", display=True, max_lines=2, linespacing=0.98,
            )
            if name_fit is None:
                continue
            name, name_prop, name_width, name_height = name_fit
            value_text = formatter(node.value)
            value_fit = _fit_measured_text(
                renderer, value_text, style,
                max_width=available_width, max_height=available_height,
                preferred=typography.primary_value * geometry_scale,
                minimum=12.0, maximum=30.0, weight="bold", display=True, max_lines=1,
            )
            percentage = node.value / total * 100
            percent_text = f"{percentage:.1f}% of total"
            percent_fit = _fit_measured_text(
                renderer, percent_text, style,
                max_width=available_width, max_height=available_height,
                preferred=typography.percentage * min(1.2, geometry_scale),
                minimum=typography.minimum, maximum=10.0, max_lines=1,
            )
            gap = renderer.points_to_pixels(3.0)
            required_height = name_height
            show_region_value = bool(show_values and value_fit)
            show_region_percentage = bool(show_percentages and percent_fit)
            if show_region_value:
                _, value_prop, value_width, value_height = value_fit
                required_height += gap + value_height
            if show_region_percentage:
                _, percent_prop, percent_width, percent_height = percent_fit
                required_height += gap * 0.65 + percent_height
            if required_height > available_height:
                show_region_percentage = False
                required_height = name_height + (gap + value_height if show_region_value else 0)
            if required_height > available_height:
                show_region_value = False
                required_height = name_height
            if required_height > available_height:
                continue

            x_px, y_px = bounds.x0 + inset, bounds.y1 - inset
            x, y = _display_to_data(axis, x_px, y_px)
            label_surface = _mix(branch_colors[node.id], style.background, 0.48)
            color = _text_color(label_surface, style)
            name_artist = axis.text(
                x, y, name, ha="left", va="top", fontproperties=name_prop,
                linespacing=0.98, color=color, zorder=6,
            )
            _set_text_metadata(name_artist, role="primary_group", patch=patch, node_id=node.id)
            figure.canvas.draw()
            block_bounds = name_artist.get_window_extent(renderer)
            cursor_y = block_bounds.y0 - gap
            if show_region_value:
                vx, vy = _display_to_data(axis, x_px, cursor_y)
                value_artist = axis.text(
                    vx, vy, value_text, ha="left", va="top", fontproperties=value_prop,
                    color=color, zorder=6,
                )
                _set_text_metadata(value_artist, role="primary_metric", patch=patch, node_id=node.id, value=node.value)
                figure.canvas.draw()
                value_bounds = value_artist.get_window_extent(renderer)
                block_bounds = Bbox.union([block_bounds, value_bounds])
                cursor_y = value_bounds.y0 - gap * 0.65
            if show_region_percentage:
                px, py = _display_to_data(axis, x_px, cursor_y)
                percent_artist = axis.text(
                    px, py, percent_text, ha="left", va="top", fontproperties=percent_prop,
                    color=color, alpha=0.82, zorder=6,
                )
                _set_text_metadata(
                    percent_artist, role="primary_percentage", patch=patch,
                    node_id=node.id, percentage=percentage,
                )
                figure.canvas.draw()
                block_bounds = Bbox.union([block_bounds, percent_artist.get_window_extent(renderer)])
            # Subtle fill-matched shield breaks child divider lines cleanly behind
            # parent typography without changing any proportional rectangle geometry.
            shield_pad_x = renderer.points_to_pixels(2.4)
            shield_pad_y = renderer.points_to_pixels(1.8)
            edge_inset = renderer.points_to_pixels(1.4)
            sx0 = max(bounds.x0 + edge_inset, block_bounds.x0 - shield_pad_x)
            sy0 = max(bounds.y0 + edge_inset, block_bounds.y0 - shield_pad_y)
            sx1 = min(bounds.x1 - edge_inset, block_bounds.x1 + shield_pad_x)
            sy1 = min(bounds.y1 - edge_inset, block_bounds.y1 + shield_pad_y)
            if sx1 > sx0 and sy1 > sy0:
                dx0, dy0 = _display_to_data(axis, sx0, sy0)
                dx1, dy1 = _display_to_data(axis, sx1, sy1)
                shield_fill = _mix(branch_colors[node.id], style.background, 0.54)
                shield = FancyBboxPatch(
                    (dx0, dy0), dx1 - dx0, dy1 - dy0,
                    boxstyle="round,pad=0,rounding_size=0.004",
                    facecolor=shield_fill, edgecolor="none",
                    alpha=0.95, zorder=5.4,
                )
                shield._pix_label_shield = True
                shield.set_clip_path(patch)
                axis.add_patch(shield)
                shield_px = Bbox.from_extents(sx0, sy0, sx1, sy1)
                reserved.append(shield_px.expanded(1.03, 1.05))
            else:
                reserved.append(block_bounds.expanded(1.05, 1.08))

        density_threshold = design.label_density[{"minimal": 0, "balanced": 1, "detailed": 2}[detail]]
        for rectangle in sorted(layout.rectangles, key=lambda item: (item.depth, item.value)):
            node = node_lookup[rectangle.node_id]
            if rectangle in primary_rectangles:
                continue
            patch = patches[node.id]
            bounds = patch.get_window_extent(renderer)
            if bounds.width < 34 or bounds.height < 20:
                continue
            parent = node_lookup.get(node.parent_id)
            share = node.value / parent.value if parent is not None and parent.value else 1.0
            if label_mode == "smart" and node.is_leaf and share < density_threshold:
                continue
            inset = 5.0
            max_width = bounds.width - 2 * inset
            max_height = bounds.height - 2 * inset
            spatial_scale = math.sqrt(max(0.0, bounds.width * bounds.height))
            if node.children:
                if rectangle.area < (0.035 if detail == "detailed" else 0.055):
                    continue
                preferred = 7.3 + spatial_scale / 88.0
                minimum = max(typography.minimum, 7.5)
                maximum = 13.5
                role = "secondary_group"
                weight = "bold"
                max_lines = 2
            else:
                preferred = 7.1 + spatial_scale / 78.0
                minimum = typography.minimum
                maximum = 15.0
                role = "leaf"
                weight = "bold" if rectangle.area > 0.055 else "normal"
                max_lines = 2
            label_fit = _fit_measured_text(
                renderer, node.label, style,
                max_width=max_width, max_height=max_height,
                preferred=preferred, minimum=minimum, maximum=maximum,
                weight=weight, max_lines=max_lines, linespacing=1.0,
            )
            if label_fit is None:
                continue
            label, prop, label_width, label_height = label_fit
            value_label = formatter(node.value)
            value_fit = _fit_measured_text(
                renderer, value_label, style,
                max_width=max_width, max_height=max_height,
                preferred=max(typography.minimum, prop.get_size_in_points() - 1.5),
                minimum=typography.minimum, maximum=13.0, max_lines=1,
            )
            include_value = bool(
                show_values and value_fit
                and (node.is_leaf or rectangle.area >= 0.07)
            )
            stack_gap = renderer.points_to_pixels(1.8)
            if include_value:
                _, value_prop, value_width, value_height = value_fit
                include_value = label_height + value_height + stack_gap <= max_height
            if label_height + (value_height + stack_gap if include_value else 0) > max_height:
                continue
            x_px, y_px = bounds.x0 + inset, bounds.y1 - inset
            x, y = _display_to_data(axis, x_px, y_px)
            color = _text_color(fills[node.id], style)
            artist = axis.text(
                x, y, label, ha="left", va="top", fontproperties=prop,
                linespacing=1.0, color=color, zorder=5,
            )
            _set_text_metadata(artist, role=role, patch=patch, node_id=node.id)
            figure.canvas.draw()
            artist_bounds = artist.get_window_extent(renderer)
            blocked = any(_overlaps(artist_bounds, item) for item in reserved)
            if not _inside(bounds, artist_bounds, pad=1.0) or blocked:
                artist.remove()
                # Parent typography often occupies the upper-left of its
                # largest child. Re-anchor that child's label at the lower
                # inset before suppressing it; geometry remains untouched.
                if blocked:
                    bottom_y = bounds.y0 + inset
                    alternate_value = None
                    name_bottom = bottom_y
                    if include_value:
                        alternate_value = axis.text(
                            *_display_to_data(axis, bounds.x0 + inset, bottom_y),
                            value_label, ha="left", va="bottom",
                            fontproperties=value_prop, color=color, alpha=0.78, zorder=5,
                        )
                        _set_text_metadata(
                            alternate_value,
                            role="value" if node.is_leaf else "secondary_metric",
                            patch=patch, node_id=node.id, value=node.value,
                        )
                        figure.canvas.draw()
                        name_bottom = alternate_value.get_window_extent(renderer).y1 + stack_gap
                    artist = axis.text(
                        *_display_to_data(axis, bounds.x0 + inset, name_bottom),
                        label, ha="left", va="bottom", fontproperties=prop,
                        linespacing=1.0, color=color, zorder=5,
                    )
                    _set_text_metadata(artist, role=role, patch=patch, node_id=node.id)
                    figure.canvas.draw()
                    alternate_bounds = [artist.get_window_extent(renderer)]
                    if alternate_value is not None:
                        alternate_bounds.append(alternate_value.get_window_extent(renderer))
                    alternate_block = Bbox.union(alternate_bounds)
                    if _inside(bounds, alternate_block, pad=1.0) and not any(
                        _overlaps(alternate_block, item) for item in reserved
                    ):
                        if node.children:
                            reserved.append(alternate_block.expanded(1.04, 1.08))
                        continue
                    artist.remove()
                    if alternate_value is not None:
                        alternate_value.remove()

                    # A large tile can have both its upper and lower corners
                    # occupied by ancestor labels. Use the measured open
                    # middle before declaring its own verified data unfit.
                    block_height = label_height + (
                        value_height + stack_gap if include_value else 0
                    )
                    middle_top = (bounds.y0 + bounds.y1 + block_height) * 0.5
                    artist = axis.text(
                        *_display_to_data(axis, bounds.x0 + inset, middle_top),
                        label, ha="left", va="top", fontproperties=prop,
                        linespacing=1.0, color=color, zorder=5,
                    )
                    _set_text_metadata(artist, role=role, patch=patch, node_id=node.id)
                    figure.canvas.draw()
                    middle_bounds = [artist.get_window_extent(renderer)]
                    middle_value = None
                    if include_value:
                        middle_value = axis.text(
                            *_display_to_data(
                                axis, bounds.x0 + inset,
                                middle_bounds[0].y0 - stack_gap,
                            ),
                            value_label, ha="left", va="top",
                            fontproperties=value_prop, color=color, alpha=0.78, zorder=5,
                        )
                        _set_text_metadata(
                            middle_value,
                            role="value" if node.is_leaf else "secondary_metric",
                            patch=patch, node_id=node.id, value=node.value,
                        )
                        figure.canvas.draw()
                        middle_bounds.append(middle_value.get_window_extent(renderer))
                    middle_block = Bbox.union(middle_bounds)
                    if _inside(bounds, middle_block, pad=1.0) and not any(
                        _overlaps(middle_block, item) for item in reserved
                    ):
                        if node.children:
                            reserved.append(middle_block.expanded(1.04, 1.08))
                        continue
                    artist.remove()
                    if middle_value is not None:
                        middle_value.remove()
                continue
            label_block = artist_bounds
            if include_value:
                vx, vy = _display_to_data(axis, x_px, artist_bounds.y0 - stack_gap)
                value_artist = axis.text(
                    vx, vy, value_label, ha="left", va="top", fontproperties=value_prop,
                    color=color, alpha=0.78, zorder=5,
                )
                _set_text_metadata(
                    value_artist,
                    role="value" if node.is_leaf else "secondary_metric",
                    patch=patch, node_id=node.id, value=node.value,
                )
                figure.canvas.draw()
                value_bounds = value_artist.get_window_extent(renderer)
                if not _inside(bounds, value_bounds, pad=1.0) or any(_overlaps(value_bounds, item) for item in reserved):
                    value_artist.remove()
                else:
                    label_block = Bbox.union([label_block, value_bounds])
            if node.children:
                reserved.append(label_block.expanded(1.04, 1.08))

    _add_heading(figure, title, subtitle, style, story=True, compact=grid.compact)
    if show_summary:
        _add_editorial_summary(figure, tree, branch_colors, formatter, style, grid)
    _add_notes(figure, source, footer, style)
    figure.canvas.draw()
    return figure


def _upright_rotation(midpoint: float) -> float:
    rotation = (midpoint - 90) % 360
    if rotation > 180:
        rotation -= 360
    if rotation > 90:
        rotation -= 180
    elif rotation < -90:
        rotation += 180
    return rotation


def _render_story_sunburst(
    tree: HierarchyTree,
    layout: SunburstLayout,
    style: Theme,
    formatter: Callable[[float], str],
    *,
    title: str | None,
    subtitle: str | None,
    show_values: bool,
    center_text: str | None,
    label_mode: str,
    detail: str,
    show_summary: bool,
    show_percentages: bool,
    use_callouts: bool,
    source: str | None,
    footer: str | None,
    figsize: tuple[float, float],
) -> Figure:
    """Render the editorial sunburst with a measured center and quiet detail."""
    figure = plt.figure(figsize=figsize, facecolor=style.background)
    grid = _editorial_grid(
        figsize, chart_type="sunburst", has_heading=bool(title or subtitle),
        show_summary=show_summary,
    )
    axis = figure.add_axes(grid.axis_rect, facecolor=style.background)
    axis.set_xlim(-1.08, 1.08)
    axis.set_ylim(-1.08, 1.08)
    axis.set_aspect("equal")
    axis.axis("off")
    design = get_hierarchy_design(style)
    typography = design.typography
    node_lookup = tree.by_id
    branch_colors = _branch_colors(tree, style)
    patches: dict[Hashable, Wedge] = {}
    fills: dict[Hashable, tuple[float, float, float]] = {}

    for sector in layout.sectors:
        node = node_lookup[sector.node_id]
        base = branch_colors.get(sector.top_id, style.palette[0])
        amount = 0.04 if sector.ring == 0 else (0.31 if sector.ring == 1 else 0.58 + ((node.index % 3) - 1) * 0.025)
        fill = _mix(base, style.background, amount)
        fills[node.id] = fill
        angular_gap = min(0.24, abs(sector.span) * 0.018)
        radial_gap = min(0.0032, (sector.r1 - sector.r0) * 0.022)
        theta1, theta2 = sorted((sector.theta1, sector.theta2))
        wedge = Wedge(
            (0, 0), sector.r1 - radial_gap / 2,
            theta1 + angular_gap / 2, theta2 - angular_gap / 2,
            width=max(0.001, sector.r1 - sector.r0 - radial_gap),
            facecolor=fill,
            edgecolor=mcolors.to_rgba(style.background, 0.94), linewidth=0.75,
        )
        axis.add_patch(wedge)
        patches[node.id] = wedge

    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    origin = axis.transData.transform((0, 0))
    unit_pixels = abs(axis.transData.transform((1, 0))[0] - origin[0])

    # Keep the center quiet and paper-like; hierarchy color remains in the
    # rings while the total is anchored by display typography.
    center_fill = style.background
    center_ink = style.foreground
    center_radius = layout.inner_radius * 0.955
    axis.add_patch(Circle(
        (0, 0), center_radius, facecolor=center_fill,
        edgecolor=mcolors.to_rgba(style.foreground, 0.28), linewidth=0.8, zorder=4,
    ))
    center_label = center_text or (layout.center_node.label if layout.center_node is not None else None)
    if center_label and label_mode != "none":
        diameter = 2 * center_radius * unit_pixels
        label_prop = _font(style, typography.center_label, weight="bold")
        wrapped = _wrap_measured(renderer, center_label.upper(), label_prop, diameter * 0.72, max_lines=2)
        value_prop = _font(style, typography.center_value, weight="bold", display=True)
        value_label = formatter(layout.center_node.value) if show_values and layout.center_node is not None else None
        value_width, value_height = _measure(renderer, value_label or "", value_prop)
        label_width, label_height = _measure(renderer, wrapped or "", label_prop, linespacing=0.95)
        if wrapped and max(label_width, value_width) <= diameter * 0.82 and label_height + (value_height if value_label else 0) + 8 <= diameter * 0.78:
            if value_label:
                center_gap = renderer.points_to_pixels(7.0)
                lx, ly = _display_to_data(
                    axis, origin[0], origin[1] + (value_height + center_gap) * 0.5,
                )
                label_artist = axis.text(
                    lx, ly, wrapped, ha="center", va="center", fontproperties=label_prop,
                    linespacing=0.95, color=center_ink, alpha=0.72, zorder=5,
                )
                vx, vy = _display_to_data(
                    axis, origin[0], origin[1] - (label_height + center_gap) * 0.5,
                )
                value_artist = axis.text(
                    vx, vy, value_label, ha="center", va="center", fontproperties=value_prop,
                    color=center_ink, zorder=5,
                )
                _set_text_metadata(value_artist, role="center_value", node_id=layout.center_node.id, value=layout.center_node.value)
            else:
                label_artist = axis.text(0, 0, wrapped, ha="center", va="center", fontproperties=label_prop, linespacing=0.95, color=center_ink, zorder=5)
            _set_text_metadata(label_artist, role="center_label", node_id=layout.center_node.id if layout.center_node else None)
        elif value_label and value_width <= diameter * 0.82 and value_height <= diameter * 0.72:
            value_artist = axis.text(
                0, 0, value_label, ha="center", va="center", fontproperties=value_prop,
                color=center_ink, zorder=5,
            )
            _set_text_metadata(value_artist, role="center_value", node_id=layout.center_node.id, value=layout.center_node.value)

    selected_by_ring = {"minimal": (8, 8, 8), "balanced": (10, 12, 16), "detailed": (14, 20, 30)}[detail]
    candidates: list[tuple[float, object]] = []
    for sector in layout.sectors:
        node = node_lookup[sector.node_id]
        if label_mode == "none":
            continue
        priority = (layout.ring_count - sector.ring) * 2 + abs(sector.span) / 45 + node.value / (tree.display_root.value or 1.0)
        candidates.append((priority, sector))
    selected: set[Hashable] = set()
    for ring in range(layout.ring_count):
        ring_items = [item for item in candidates if item[1].ring == ring]
        cap = selected_by_ring[min(ring, len(selected_by_ring) - 1)]
        for _, sector in sorted(ring_items, key=lambda item: (-item[0], node_lookup[item[1].node_id].index))[:cap]:
            selected.add(sector.node_id)

    total = tree.display_root.value or 1.0
    occupied: list[Bbox] = []
    labeled_primary: set[Hashable] = set()
    for _, sector in candidates:
        if sector.node_id not in selected:
            continue
        node = node_lookup[sector.node_id]
        span = abs(sector.span)
        midpoint = (sector.theta1 + sector.theta2) / 2
        ring_pixels = (sector.r1 - sector.r0) * unit_pixels
        radius = sector.r0 + (0.60 if sector.ring == 0 else 0.50) * (sector.r1 - sector.r0)
        arc_pixels = math.radians(span) * radius * unit_pixels
        if sector.ring == 0:
            primary_scale = min(1.35, max(0.86, min(arc_pixels, ring_pixels) / 115.0))
            name_fit = _fit_measured_text(
                renderer, node.label, style,
                max_width=arc_pixels * 0.84, max_height=ring_pixels * 0.88,
                preferred=typography.primary_name * primary_scale,
                minimum=max(typography.minimum, 8.0), maximum=13.5,
                weight="bold", display=True, max_lines=2, linespacing=0.96,
            )
            if name_fit is None:
                continue
            name, name_prop, name_width, name_height = name_fit
            percentage = node.value / total * 100
            metric_single = formatter(node.value)
            if show_percentages:
                metric_single += f" · {percentage:.1f}%"
            metric_candidates: list[str] = [metric_single]
            if show_percentages:
                metric_candidates.append(f"{formatter(node.value)}\n{percentage:.1f}%")

            color = _text_color(fills[node.id], style)
            radians = math.radians(midpoint)
            metric_gap = renderer.points_to_pixels(5.5)
            base_pref_metric = typography.percentage * min(1.2, primary_scale)

            # Deterministic radial probe order: default 0.60 first, then wider outer positions,
            # then slightly inner positions. Keeps name+value paired strictly inside the wedge.
            radial_fractions = (0.60, 0.66, 0.72, 0.54, 0.48)
            placed_pair = False
            if show_values:
                for cand_metric in metric_candidates:
                    max_m_lines = 2 if "\n" in cand_metric else 1
                    cand_m_fit = _fit_measured_text(
                        renderer, cand_metric, style,
                        max_width=arc_pixels * 0.90, max_height=ring_pixels * 0.88,
                        preferred=base_pref_metric,
                        minimum=typography.minimum, maximum=10.0,
                        max_lines=max_m_lines, linespacing=0.98,
                    )
                    if cand_m_fit is None:
                        continue
                    m_text, value_prop, _, metric_height = cand_m_fit
                    if name_height + metric_height + metric_gap > ring_pixels * 0.90:
                        continue
                    for r_frac in radial_fractions:
                        probe_r = sector.r0 + r_frac * (sector.r1 - sector.r0)
                        probe_px = axis.transData.transform((probe_r * math.cos(radians), probe_r * math.sin(radians)))
                        name_y_px = probe_px[1] + (metric_height + metric_gap) * 0.5
                        metric_y_px = probe_px[1] - (name_height + metric_gap) * 0.5
                        nx, ny = _display_to_data(axis, probe_px[0], name_y_px)
                        mx, my = _display_to_data(axis, probe_px[0], metric_y_px)
                        name_artist = axis.text(
                            nx, ny, name, ha="center", va="center", fontproperties=name_prop,
                            linespacing=0.96, color=color, zorder=5,
                        )
                        _set_text_metadata(name_artist, role="primary_group", patch=patches[node.id], node_id=node.id)
                        metric_artist = axis.text(
                            mx, my, m_text, ha="center", va="center", fontproperties=value_prop,
                            linespacing=0.98, color=color, zorder=5,
                        )
                        _set_text_metadata(
                            metric_artist, role="primary_metric", patch=patches[node.id],
                            node_id=node.id, percentage=percentage if show_percentages else None, value=node.value,
                        )
                        figure.canvas.draw()
                        name_bounds = name_artist.get_window_extent(renderer)
                        metric_bounds = metric_artist.get_window_extent(renderer)
                        if (
                            _text_inside_wedge(axis, renderer, name_artist, patches[node.id], pad_px=2.2)
                            and _text_inside_wedge(axis, renderer, metric_artist, patches[node.id], pad_px=2.2)
                            and not _overlaps(name_bounds, metric_bounds, pad=1.0)
                            and not any(_overlaps(name_bounds, item, pad=1.0) for item in occupied)
                            and not any(_overlaps(metric_bounds, item, pad=1.0) for item in occupied)
                        ):
                            occupied.append(name_bounds)
                            occupied.append(metric_bounds)
                            labeled_primary.add(node.id)
                            placed_pair = True
                            break
                        name_artist.remove()
                        metric_artist.remove()
                    if placed_pair:
                        break

            if not placed_pair:
                # Safe fallback: place the primary name alone if no valid (name + metric) pair fits.
                for r_frac in radial_fractions:
                    probe_r = sector.r0 + r_frac * (sector.r1 - sector.r0)
                    probe_px = axis.transData.transform((probe_r * math.cos(radians), probe_r * math.sin(radians)))
                    nx, ny = _display_to_data(axis, probe_px[0], probe_px[1])
                    name_artist = axis.text(
                        nx, ny, name, ha="center", va="center", fontproperties=name_prop,
                        linespacing=0.96, color=color, zorder=5,
                    )
                    _set_text_metadata(name_artist, role="primary_group", patch=patches[node.id], node_id=node.id)
                    figure.canvas.draw()
                    name_bounds = name_artist.get_window_extent(renderer)
                    if _text_inside_wedge(axis, renderer, name_artist, patches[node.id], pad_px=2.2) and not any(
                        _overlaps(name_bounds, item, pad=1.0) for item in occupied
                    ):
                        occupied.append(name_bounds)
                        labeled_primary.add(node.id)
                        break
                    name_artist.remove()
            continue

        if span < 5.5:
            continue
        preferred = 7.0 + min(arc_pixels, ring_pixels) / (65.0 if sector.ring == 1 else 82.0)
        rotation_default = _upright_rotation(midpoint)
        # Allow radial/tangential fit AND check a clean 2-line wrap or upright rotation so wide
        # side wedges (e.g. near 0° or 180°) stay fully contained inside the curved annulus.
        placed_sector = False
        label_fit = _fit_measured_text(
            renderer, node.label, style,
            max_width=max(0.0, arc_pixels - 8), max_height=max(0.0, ring_pixels - 4),
            preferred=preferred, minimum=typography.minimum,
            maximum=11.5 if sector.ring == 1 else 10.5,
            weight="bold" if sector.ring == 1 else "normal", max_lines=2, linespacing=0.98,
        )
        if label_fit is None:
            continue
        label, prop, label_width, label_height = label_fit
        candidates_rot: list[tuple[str, float]] = [(label, rotation_default)]
        if abs(rotation_default) > 48:
            if span >= 25 and label_width < ring_pixels * 0.85:
                candidates_rot.insert(0, (label, 0.0))
            elif label_fit is not None:
                # Also try clean 2-line horizontal wrap for wide side sectors.
                wrap2 = _fit_measured_text(
                    renderer, node.label, style,
                    max_width=max(0.0, ring_pixels - 6), max_height=max(0.0, arc_pixels - 6),
                    preferred=min(preferred, 9.5), minimum=typography.minimum,
                    maximum=10.5, weight="bold" if sector.ring == 1 else "normal",
                    max_lines=2, linespacing=0.98,
                )
                if wrap2 is not None:
                    candidates_rot.insert(0, (wrap2[0], 0.0))
        radians = math.radians(midpoint)
        x = radius * math.cos(radians)
        y = radius * math.sin(radians)
        for cand_text, cand_rot in candidates_rot:
            cand_prop = prop
            if cand_text != label:
                cand_fit = _fit_measured_text(
                    renderer, node.label, style,
                    max_width=max(0.0, ring_pixels - 6), max_height=max(0.0, arc_pixels - 6),
                    preferred=min(preferred, 9.5), minimum=typography.minimum,
                    maximum=10.5, weight="bold" if sector.ring == 1 else "normal",
                    max_lines=2, linespacing=0.98,
                )
                if cand_fit is None:
                    continue
                cand_text, cand_prop, _, _ = cand_fit
            artist = axis.text(
                x, y, cand_text, ha="center", va="center", rotation=cand_rot,
                rotation_mode="anchor", fontproperties=cand_prop,
                linespacing=0.98, color=_text_color(fills[node.id], style), zorder=5,
            )
            _set_text_metadata(artist, role="secondary_group" if sector.ring == 1 else "sector", patch=patches[node.id], node_id=node.id)
            figure.canvas.draw()
            artist_bounds = artist.get_window_extent(renderer)
            if _text_inside_wedge(axis, renderer, artist, patches[node.id], pad_px=2.0) and not any(
                _overlaps(artist_bounds, item, pad=1.0) for item in occupied
            ):
                occupied.append(artist_bounds)
                placed_sector = True
                break
            artist.remove()
        if not placed_sector:
            continue

    # Very small primary divisions must remain identifiable. Editorial modes
    # use a restrained exterior fallback instead of shrinking type below the
    # readable floor or forcing text across sector boundaries.
    if use_callouts and label_mode != "none":
        missing_primary = [
            sector for sector in layout.sectors
            if sector.ring == 0 and sector.node_id not in labeled_primary
        ]
        callout_items: list[tuple[object, float, float]] = []
        for sector in missing_primary:
            midpoint = math.radians((sector.theta1 + sector.theta2) / 2)
            callout_items.append((sector, math.cos(midpoint), 1.02 * math.sin(midpoint)))
        resolved_y = _resolve_callout_y(callout_items, minimum_gap=0.14)
        for sector in missing_primary:
            node = node_lookup[sector.node_id]
            midpoint = math.radians((sector.theta1 + sector.theta2) / 2)
            side = 1 if math.cos(midpoint) >= 0 else -1
            anchor = (1.005 * math.cos(midpoint), 1.005 * math.sin(midpoint))
            elbow = (1.045 * side, resolved_y[sector.node_id])
            text_x = 1.075 * side
            metric = f"{node.value / total * 100:.1f}%" if show_percentages else formatter(node.value)
            text_anchor_px = axis.transData.transform((text_x, elbow[1]))[0]
            figure_inset = renderer.points_to_pixels(7.0)
            available_width = (
                figure.bbox.x1 - figure_inset - text_anchor_px
                if side > 0 else text_anchor_px - figure.bbox.x0 - figure_inset
            )
            callout_fit = _fit_measured_text(
                renderer, node.label, style,
                max_width=max(1.0, available_width),
                max_height=renderer.points_to_pixels(typography.percentage * 4.2),
                preferred=typography.percentage, minimum=typography.minimum,
                maximum=typography.percentage, weight="bold", max_lines=3,
                linespacing=1.02,
            )
            if callout_fit is None:
                continue
            wrapped_label, callout_prop, _, _ = callout_fit
            axis.plot(
                [anchor[0], elbow[0], text_x - 0.018 * side],
                [anchor[1], elbow[1], elbow[1]],
                color=mcolors.to_rgba(branch_colors[node.id], 0.72),
                linewidth=0.8, clip_on=False, zorder=6,
            )
            callout = axis.text(
                text_x, elbow[1], f"{wrapped_label}\n{metric}",
                ha="left" if side > 0 else "right", va="center",
                fontproperties=callout_prop, linespacing=1.08,
                color=style.foreground, clip_on=False, zorder=6,
            )
            callout._pix_external = True
            _set_text_metadata(
                callout, role="primary_callout", node_id=node.id,
                percentage=node.value / total * 100 if show_percentages else None,
                value=node.value,
            )

    _add_heading(figure, title, subtitle, style, story=True, compact=grid.compact)
    if show_summary:
        _add_editorial_summary(figure, tree, branch_colors, formatter, style, grid)
    _add_notes(figure, source, footer, style)
    figure.canvas.draw()
    return figure


def render_treemap(
    tree: HierarchyTree,
    layout: TreemapLayout,
    style: Theme,
    formatter: Callable[[float], str],
    *,
    title: str | None,
    subtitle: str | None,
    show_values: bool,
    label_mode: str,
    detail: str,
    presentation: str,
    show_summary: bool,
    show_percentages: bool,
    source: str | None,
    footer: str | None,
    figsize: tuple[float, float],
) -> Figure:
    if presentation in {"story", "minimal", "editorial", "detailed"}:
        return _render_story_treemap(
            tree, layout, style, formatter,
            title=title, subtitle=subtitle, show_values=show_values,
            label_mode=label_mode, detail=detail, show_summary=show_summary,
            show_percentages=show_percentages,
            source=source,
            footer=footer, figsize=figsize,
        )
    figure, axis = plt.subplots(figsize=figsize, facecolor=style.background)
    axis.set_facecolor(style.background)
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.axis("off")
    branch_colors = _branch_colors(tree, style)
    design = get_hierarchy_design(style)
    node_lookup = tree.by_id
    patches: dict[Hashable, FancyBboxPatch] = {}
    fills: dict[Hashable, tuple[float, float, float]] = {}
    tracked_text: list[tuple[object, FancyBboxPatch]] = []
    axis_width_points = figsize[0] * 72 * 0.89
    axis_height_points = figsize[1] * 72 * (0.77 if (title or subtitle) else 0.875)

    for rectangle in layout.rectangles:
        node = node_lookup[rectangle.node_id]
        base = branch_colors.get(rectangle.top_id, style.palette[0])
        sibling_offset = ((node.index % 5) - 2) * 0.018
        depth_tint = design.child_tint if node.children else design.leaf_tint
        amount = 0.025 + max(0, rectangle.depth - 1) * depth_tint + sibling_offset
        fill = _mix(base, style.background, amount)
        fills[node.id] = fill
        radius = min(0.005, rectangle.width * 0.025, rectangle.height * 0.025)
        edge = _mix(base, style.background, 0.48 if node.children else 0.34)
        patch = FancyBboxPatch(
            (rectangle.x, rectangle.y), rectangle.width, rectangle.height,
            boxstyle=f"round,pad=0,rounding_size={max(0.001, radius)}",
            facecolor=fill, edgecolor=mcolors.to_rgba(edge, design.separator_alpha),
            linewidth=0.62 if rectangle.depth <= 1 else (0.28 if node.children else 0.18),
            zorder=1 + rectangle.depth * 0.02,
        )
        axis.add_patch(patch)
        patches[node.id] = patch

    _add_heading(figure, title, subtitle, style)
    _add_notes(figure, source, footer, style)
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    top_edge = 0.94
    if title or subtitle:
        heading_min_y = min(
            t.get_window_extent(renderer).y0 for t in figure.texts if not t.get_text().startswith("Source:")
        ) / figure.bbox.height
        top_edge = min(0.835, max(0.62, heading_min_y - 0.025))
    figure.subplots_adjust(left=0.055, right=0.945, bottom=0.065, top=top_edge)
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()

    occupied_classic: list[Bbox] = []
    # Place parent group headers first so children can measure clearance against them.
    ordered_rects = sorted(layout.rectangles, key=lambda r: (0 if node_lookup[r.node_id].children else 1, r.depth, -r.area))
    for rectangle in ordered_rects:
        node = node_lookup[rectangle.node_id]
        if label_mode == "none":
            continue
        patch = patches[node.id]
        bounds = patch.get_window_extent(renderer)
        area = rectangle.area
        tile_width_points = bounds.width * 72.0 / figure.dpi
        tile_height_points = bounds.height * 72.0 / figure.dpi
        if tile_width_points < 34 or tile_height_points < 22 or area < 0.0025:
            continue
        is_group = bool(node.children)
        if is_group and (rectangle.width <= 0.11 or rectangle.height <= 0.09 or tile_width_points < 70 or tile_height_points < 31):
            continue
        if is_group and rectangle.depth > 1 and area < 0.045:
            continue
        parent = node_lookup.get(node.parent_id)
        share = node.value / parent.value if parent is not None and parent.value else 1.0
        density_threshold = design.label_density[{"minimal": 0, "balanced": 1, "detailed": 2}[detail]]
        if label_mode == "smart" and not is_group and share < density_threshold:
            continue

        pad_x_px = min(renderer.points_to_pixels(5.5), max(3.0, bounds.width * 0.06))
        pad_y_px = min(renderer.points_to_pixels(4.5), max(3.0, bounds.height * 0.08))
        max_width_px = max(0.0, bounds.width - 2 * pad_x_px)
        max_height_px = max(0.0, bounds.height - 2 * pad_y_px)
        if is_group:
            preferred = design.typography.branch if rectangle.depth <= 1 else design.typography.group
            minimum = max(design.typography.minimum, 7.0)
            maximum = preferred + 1.0
            weight = "bold"
        else:
            preferred = min(design.typography.leaf_max, max(design.typography.minimum, 7.1 + math.sqrt(area) * 6.7))
            minimum = design.typography.minimum
            maximum = design.typography.leaf_max
            weight = "normal"

        name_fit = _fit_measured_text(
            renderer, node.label, style,
            max_width=max_width_px, max_height=max_height_px,
            preferred=preferred, minimum=minimum, maximum=maximum,
            weight=weight, max_lines=2, linespacing=1.02,
        )
        if name_fit is None:
            continue
        label, name_prop, _, name_height_px = name_fit
        color = _text_color(fills[node.id], style)
        x_px = bounds.x0 + pad_x_px
        y_px = bounds.y1 - pad_y_px
        nx, ny = _display_to_data(axis, x_px, y_px)
        text = axis.text(
            nx, ny, label, ha="left", va="top", fontproperties=name_prop,
            color=color, linespacing=1.02, zorder=4, clip_on=True,
        )
        text.set_clip_path(patch)
        text._pix_region_patch = patch
        text._pix_role = "group" if is_group else "leaf"
        figure.canvas.draw()
        name_bounds = text.get_window_extent(renderer)
        if not _inside(bounds, name_bounds, pad=1.0) or any(_overlaps(name_bounds, item, pad=1.5) for item in occupied_classic):
            text.remove()
            continue

        block_bounds = name_bounds
        value_gap_px = renderer.points_to_pixels(2.6)
        if show_values and not is_group:
            value_label = formatter(node.value)
            rem_h_px = max(0.0, name_bounds.y0 - value_gap_px - (bounds.y0 + pad_y_px))
            value_fit = _fit_measured_text(
                renderer, value_label, style,
                max_width=max_width_px, max_height=rem_h_px,
                preferred=max(design.typography.minimum, name_prop.get_size_in_points() - 1.4),
                minimum=design.typography.minimum, maximum=design.typography.leaf_max - 1.0,
                max_lines=1, linespacing=1.0,
            )
            if value_fit is not None:
                _, value_prop, _, _ = value_fit
                vx, vy = _display_to_data(axis, x_px, name_bounds.y0 - value_gap_px)
                value_artist = axis.text(
                    vx, vy, value_label, ha="left", va="top", fontproperties=value_prop,
                    color=color, alpha=0.84, zorder=4, clip_on=True,
                )
                value_artist.set_clip_path(patch)
                value_artist._pix_region_patch = patch
                value_artist._pix_role = "value"
                figure.canvas.draw()
                value_bounds = value_artist.get_window_extent(renderer)
                if (
                    not _inside(bounds, value_bounds, pad=1.0)
                    or _overlaps(name_bounds, value_bounds, pad=1.0)
                    or any(_overlaps(value_bounds, item, pad=1.5) for item in occupied_classic)
                ):
                    value_artist.remove()
                else:
                    block_bounds = Bbox.union([block_bounds, value_bounds])
                    tracked_text.append((value_artist, patch))
        tracked_text.append((text, patch))
        occupied_classic.append(block_bounds)
    return figure


def render_sunburst(
    tree: HierarchyTree,
    layout: SunburstLayout,
    style: Theme,
    formatter: Callable[[float], str],
    *,
    title: str | None,
    subtitle: str | None,
    show_values: bool,
    center_text: str | None,
    exterior_labels: bool,
    label_mode: str,
    detail: str,
    legend: bool | str,
    presentation: str,
    show_summary: bool,
    show_percentages: bool,
    source: str | None,
    footer: str | None,
    figsize: tuple[float, float],
) -> Figure:
    if presentation in {"story", "minimal", "editorial", "detailed"}:
        return _render_story_sunburst(
            tree, layout, style, formatter,
            title=title, subtitle=subtitle, show_values=show_values,
            center_text=center_text, label_mode=label_mode, detail=detail,
            show_summary=show_summary,
            show_percentages=show_percentages,
            use_callouts=exterior_labels or presentation in {"editorial", "detailed"},
            source=source,
            footer=footer, figsize=figsize,
        )
    figure, axis = plt.subplots(figsize=figsize, facecolor=style.background)
    axis.set_facecolor(style.background)
    limit = 1.22 if exterior_labels else 1.06
    axis.set_xlim(-limit, limit)
    axis.set_ylim(-limit, limit)
    axis.set_aspect("equal")
    axis.axis("off")
    branch_colors = _branch_colors(tree, style)
    design = get_hierarchy_design(style)
    node_lookup = tree.by_id
    sector_patches: dict[Hashable, Wedge] = {}
    fills: dict[Hashable, tuple[float, float, float]] = {}
    tracked_text: list[tuple[object, Wedge]] = []
    width_fraction = 0.86
    height_fraction = 0.785 if (title or subtitle) else 0.895
    unit_points = min(
        figsize[0] * 72 * width_fraction / (2 * limit),
        figsize[1] * 72 * height_fraction / (2 * limit),
    )

    for sector in layout.sectors:
        node = node_lookup[sector.node_id]
        base = branch_colors.get(sector.top_id, style.palette[0])
        level_tint = design.child_tint if sector.ring == 1 else design.leaf_tint
        amount = 0.015 + max(0, sector.ring) * level_tint + ((node.index % 5) - 2) * 0.014
        fill = _mix(base, style.background, amount)
        fills[node.id] = fill
        angular_gap = min(0.32, sector.span * 0.025)
        radial_gap = min(0.0042, (sector.r1 - sector.r0) * 0.028)
        wedge = Wedge(
            (0, 0), sector.r1 - radial_gap / 2,
            sector.theta1 + angular_gap / 2,
            sector.theta2 - angular_gap / 2,
            width=max(0.001, sector.r1 - sector.r0 - radial_gap),
            facecolor=fill,
            edgecolor=mcolors.to_rgba(style.background, design.separator_alpha),
            linewidth=design.separator_width,
        )
        axis.add_patch(wedge)
        sector_patches[node.id] = wedge

    # Text viability is based on the active backend's glyph metrics. Convert
    # its pixel measurements to points so they can be compared with the
    # physical arc/ring budgets below.
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    pixels_to_points = 72.0 / figure.dpi

    ring_zero = [sector for sector in layout.sectors if sector.ring == 0 and sector.span >= 9]
    use_exterior = exterior_labels and len(ring_zero) <= 8

    # First collect physically viable labels, then spend a deterministic text
    # budget on the most informative sectors. Geometry is never filtered.
    candidates: list[tuple[float, object, float, float, float, float, str]] = []
    for sector in layout.sectors:
        node = node_lookup[sector.node_id]
        if label_mode == "none" or (use_exterior and sector.ring == 0 and sector.span >= 9):
            continue
        midpoint = (sector.theta1 + sector.theta2) / 2
        radius = (sector.r0 + sector.r1) / 2
        arc_length = math.radians(sector.span) * radius
        arc_points = arc_length * unit_points
        radial_points = (sector.r1 - sector.r0) * unit_points
        font_size = min(design.typography.group, max(design.typography.minimum, 7.1 + arc_length * 1.8))
        label_width = _measure(
            renderer,
            node.label,
            _font(style, font_size, weight="bold" if sector.ring == 0 else "normal"),
        )[0] * pixels_to_points
        if sector.span < 5.5 or radial_points < font_size * 1.45 or arc_points < label_width + 8:
            continue
        total = tree.display_root.value or 1.0
        hierarchy_bonus = (layout.ring_count - sector.ring) * 0.24
        priority = hierarchy_bonus + sector.span / 90 + node.value / total
        candidates.append((priority, sector, midpoint, radius, font_size, arc_points, node.label))

    if label_mode == "all":
        selected = {candidate[1].node_id for candidate in candidates}
    else:
        base_caps = {
            "minimal": (6, 7, 8, 10),
            "balanced": (8, 10, 14, 18),
            "detailed": (12, 18, 28, 36),
        }[detail]
        selected: set[Hashable] = set()
        for ring in range(layout.ring_count):
            ring_candidates = [candidate for candidate in candidates if candidate[1].ring == ring]
            cap = base_caps[min(ring, len(base_caps) - 1)]
            repeated: dict[str, int] = {}
            repeat_cap = 1 if detail == "minimal" else (2 if detail == "balanced" and ring >= 2 else cap)
            for candidate in sorted(ring_candidates, key=lambda item: (-item[0], node_lookup[item[1].node_id].index)):
                label_key = node_lookup[candidate[1].node_id].label.casefold()
                if repeated.get(label_key, 0) >= repeat_cap:
                    continue
                selected.add(candidate[1].node_id)
                repeated[label_key] = repeated.get(label_key, 0) + 1
                if len([item for item in ring_candidates if item[1].node_id in selected]) >= cap:
                    break

    for _, sector, midpoint, radius, font_size, arc_points, label in candidates:
        if sector.node_id not in selected:
            continue
        node = node_lookup[sector.node_id]
        value_text = formatter(node.value)
        if show_percentages:
            value_text += f" · {node.value / (tree.display_root.value or 1.0) * 100:.1f}%"
        radial_points = (sector.r1 - sector.r0) * unit_points
        weight = "bold" if sector.ring == 0 else "normal"
        properties = _font(style, font_size, weight=weight)
        label_width = _measure(renderer, node.label, properties)[0] * pixels_to_points
        value_width = _measure(renderer, value_text, properties)[0] * pixels_to_points
        include_metric = True
        if include_metric and show_values and sector.ring <= 1 and radial_points >= font_size * 2.65 and arc_points >= max(label_width, value_width) + 10:
            label += "\n" + value_text
        angle = midpoint % 360
        if sector.ring == 0 and sector.span >= 34:
            rotation = 0.0
        else:
            rotation = (angle - 90) % 360
            if rotation > 180:
                rotation -= 360
            if rotation > 90:
                rotation -= 180
            elif rotation < -90:
                rotation += 180
        if abs(rotation) > 68 and arc_points < label_width * 1.45:
            continue
        x = radius * math.cos(math.radians(midpoint))
        y = radius * math.sin(math.radians(midpoint))
        text = axis.text(
            x, y, label, ha="center", va="center",
            rotation=rotation, rotation_mode="anchor",
            fontsize=font_size,
            fontweight="bold" if sector.ring == 0 else "normal",
            color=_text_color(fills[node.id], style),
            linespacing=1.0, clip_on=True, zorder=4,
        )
        text.set_clip_path(sector_patches[node.id])
        text._pix_region_patch = sector_patches[node.id]
        text._pix_role = "sector"
        tracked_text.append((text, sector_patches[node.id]))

    if use_exterior and label_mode != "none":
        callout_items = []
        for sector in ring_zero:
            midpoint = (sector.theta1 + sector.theta2) / 2
            radians = math.radians(midpoint)
            callout_items.append((sector, math.cos(radians), 1.12 * math.sin(radians)))
        callout_y = _resolve_callout_y(callout_items)
        for sector in ring_zero:
            node = node_lookup[sector.node_id]
            midpoint = (sector.theta1 + sector.theta2) / 2
            radians = math.radians(midpoint)
            x, y = math.cos(radians), math.sin(radians)
            label_x, label_y = 1.13 * x, callout_y[sector.node_id]
            callout_width = max(12, min(20, int(figsize[0] * 2.5)))
            callout_label = "\n".join(textwrap.wrap(node.label, width=callout_width, break_long_words=True))
            annotation = axis.annotate(
                callout_label,
                xy=(0.98 * x, 0.98 * y), xytext=(label_x, label_y),
                ha="left" if x >= 0 else "right", va="center",
                fontsize=design.typography.group, fontweight="bold", color=style.foreground,
                multialignment="left" if x >= 0 else "right", linespacing=1.0,
                arrowprops={"arrowstyle": "-", "color": style.muted, "linewidth": 0.6, "alpha": 0.62},
                annotation_clip=False, zorder=5,
            )
            annotation._pix_external = True
            annotation._pix_role = "callout"

    center = center_text
    if center is None and layout.center_node is not None:
        center = layout.center_node.label
    if center:
        # Keep center copy inside the hole at compact sizes. A short, stable
        # character budget is more reliable than shrinking below the shared
        # readable type floor.
        center_width = 12 if layout.inner_radius < 0.30 else 15
        wrapped = "\n".join(textwrap.wrap(center, width=center_width, break_long_words=True))
        center_font = design.typography.center if len(center) <= 18 else design.typography.group + 1
        center_y = 0.018 if show_values and layout.center_node is not None else 0
        center_artist = axis.text(0, center_y, wrapped, ha="center", va="center", fontsize=center_font, fontweight="bold", color=style.foreground, linespacing=1.02)
        center_artist._pix_center = True
        if show_values and layout.center_node is not None:
            value_artist = axis.text(
                0, -0.065, formatter(layout.center_node.value), ha="center", va="center",
                fontsize=design.typography.minimum + 0.5, color=style.muted,
            )
            value_artist._pix_center = True

    show_legend = legend is True or (
        legend == "auto" and detail == "minimal" and not use_exterior
        and any(sector.node_id not in selected for sector in ring_zero)
    )
    if show_legend:
        if len(ring_zero) > 8:
            omitted = len(ring_zero) - 8
            warnings.warn(
                f"Sunburst legend displays at most 8 top-level categories; "
                f"{omitted} additional top-level {'category was' if omitted == 1 else 'categories were'} omitted.",
                UserWarning,
                stacklevel=3,
            )
        handles = [
            Patch(facecolor=fills[sector.node_id], edgecolor="none", label=node_lookup[sector.node_id].label)
            for sector in ring_zero[:8]
        ]
        figure.legend(
            handles=handles, loc="center right", bbox_to_anchor=(0.965, 0.48),
            frameon=False, fontsize=design.typography.legend, labelcolor=style.foreground,
            handlelength=0.9, handleheight=0.8, borderaxespad=0, labelspacing=0.75,
        )

    _add_heading(figure, title, subtitle, style)
    _add_notes(figure, source, footer, style)
    figure.subplots_adjust(
        left=0.055, right=0.79 if show_legend else 0.945,
        bottom=0.055, top=0.84 if (title or subtitle) else 0.95,
    )
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    for text, patch in tracked_text:
        if not _text_inside_wedge(axis, renderer, text, patch, pad_px=2.0):
            text.remove()
    return figure

