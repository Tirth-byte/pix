"""Measured, deterministic label placement for geographic charts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence
import warnings

from matplotlib import colors as mcolors, patheffects
from matplotlib.transforms import Bbox, offset_copy
from shapely.geometry import LineString, Point, box


FONT = ("Avenir Next", "Helvetica Neue", "DejaVu Sans")
LIGHT_INK = "#FFFFFF"
DARK_INK = "#18222B"


@dataclass(frozen=True)
class PlacedLabel:
    """Inspectable display-space bounds for a placed map label."""

    name: str
    placement: str
    bounds: tuple[float, float, float, float]
    name_bounds: tuple[float, float, float, float]
    value_bounds: tuple[float, float, float, float] | None
    anchor: tuple[float, float]
    leader: tuple[tuple[float, float], ...] | None = None


def _overlaps(candidate: Bbox, occupied: list[Bbox], padding: float = 1.04) -> bool:
    padded = candidate.expanded(padding, padding)
    return any(padded.overlaps(other) for other in occupied)


def _hits_obstacle(candidate: Bbox, leader_px: list[tuple[float, float]] | None,
                   obstacles: Sequence[Bbox]) -> bool:
    """Return True if a label box or its leader polyline intersects any obstacle."""
    if not obstacles:
        return False
    for obstacle in obstacles:
        if candidate.overlaps(obstacle):
            return True
        if leader_px is not None:
            obstacle_poly = box(obstacle.x0, obstacle.y0, obstacle.x1, obstacle.y1)
            if LineString(leader_px).intersects(obstacle_poly):
                return True
    return False


def _composite_rgb(color: Any, background: Any = "#FFFFFF") -> tuple[float, float, float]:
    """Composite a foreground color over background using sRGB source-over."""
    r, g, b, alpha = mcolors.to_rgba(color)
    br, bg, bb, _ = mcolors.to_rgba(background)
    return (
        alpha * r + (1.0 - alpha) * br,
        alpha * g + (1.0 - alpha) * bg,
        alpha * b + (1.0 - alpha) * bb,
    )


def _relative_luminance(rgb: tuple[float, float, float]) -> float:
    """Compute WCAG 2.x relative luminance for an opaque sRGB triplet."""
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in rgb
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first: Any, second: Any) -> float:
    """Compute the WCAG 2.x contrast ratio between two opaque colors."""
    lum_first = _relative_luminance(mcolors.to_rgb(first))
    lum_second = _relative_luminance(mcolors.to_rgb(second))
    lighter, darker = (lum_first, lum_second) if lum_first >= lum_second else (lum_second, lum_first)
    return (lighter + 0.05) / (darker + 0.05)


def _contrast(color: Any, background: Any = "#FFFFFF") -> str:
    """Choose the existing light or dark ink with higher WCAG contrast ratio."""
    fill = _composite_rgb(color, background)
    light_ratio = _contrast_ratio(fill, LIGHT_INK)
    dark_ratio = _contrast_ratio(fill, DARK_INK)
    return LIGHT_INK if light_ratio >= dark_ratio else DARK_INK


def place_map_labels(fig, ax, boundaries, values: Mapping[str, Any], colors: Mapping[str, Any], *,
                     value_text, luminance, foreground: str, muted: str,
                     unit: str | None, compact: bool, external_values: bool = True,
                     obstacle_boxes: Sequence[Bbox] = (),
                     background: Any = "#FFFFFF") -> list[PlacedLabel]:
    """Place measured internal labels and relaxed exterior callouts."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    minx, miny, maxx, maxy = boundaries.total_bounds
    width, height = maxx - minx, maxy - miny
    map_area = float(boundaries.geometry.area.sum())
    occupied: list[Bbox] = []
    placed: list[PlacedLabel] = []
    blocked_by_obstacle: list[str] = []
    external = []
    candidates = sorted(boundaries.itertuples(), key=lambda row: (-row.geometry.area, row.name))

    for row in candidates:
        value = values.get(row.name)
        if value is None:
            continue
        share = row.geometry.area / map_area
        point = row.geometry.representative_point()
        formatted = value_text(value) + ((" " + unit) if unit else "")
        if share < (.0040 if compact else .0030):
            external.append((row, point, formatted))
            continue

        name_size = (7.2 if compact else 8.2) if share > .018 else (6.8 if compact else 7.5)
        value_size = max(6.4, name_size - .35)
        fill_rgb = _composite_rgb(colors[row.name], background)
        color = _contrast(fill_rgb)
        stroke = [patheffects.withStroke(linewidth=.9, foreground=fill_rgb)]
        name_artist = ax.text(point.x, point.y, row.name, ha="center", va="bottom",
                              transform=offset_copy(ax.transData, fig=fig, y=1.5, units="points"),
                              family=FONT, fontsize=name_size, fontweight="bold", color=color,
                              clip_on=True, zorder=4, path_effects=stroke)
        value_artist = ax.text(point.x, point.y, formatted, ha="center", va="top",
                               transform=offset_copy(ax.transData, fig=fig, y=-1.5, units="points"),
                               family=FONT, fontsize=value_size, color=color,
                               clip_on=True, zorder=4, path_effects=stroke)
        name_bounds = name_artist.get_window_extent(renderer=renderer)
        value_bounds = value_artist.get_window_extent(renderer=renderer)
        bounds = Bbox.union([name_bounds, value_bounds]).expanded(1.08, 1.12)
        data_bounds = bounds.transformed(ax.transData.inverted())
        measured = box(data_bounds.x0, data_bounds.y0, data_bounds.x1, data_bounds.y1)
        coverage = row.geometry.intersection(measured).area / max(measured.area, 1.0)
        if coverage < .80 or _overlaps(bounds, occupied) or _hits_obstacle(bounds, None, obstacle_boxes):
            name_artist.remove()
            value_artist.remove()
            if (share < .014 and not compact) or share < .009:
                external.append((row, point, formatted))
            continue
        occupied.append(bounds)
        placed.append(PlacedLabel(row.name, "internal", tuple(bounds.bounds),
                                  tuple(name_bounds.bounds), tuple(value_bounds.bounds),
                                  (point.x, point.y)))

    capacity = 0 if compact else max(7, min(11, int(fig.get_figheight() * 1.15)))
    external = sorted(external, key=lambda item: (-item[0].geometry.area, item[0].name))[:capacity]
    midx = (minx + maxx) / 2
    groups = {-1: [], 1: []}
    for item in external:
        groups[-1 if item[1].x < midx else 1].append(item)

    map_union = boundaries.geometry.union_all()
    dense_input = sum(value is not None for value in values.values()) > 12
    gap_px = renderer.points_to_pixels(24 if compact else 27)
    inv = ax.transData.inverted()
    gap_data = abs(inv.transform((0, gap_px))[1] - inv.transform((0, 0))[1])
    for side, items in groups.items():
        items.sort(key=lambda item: (item[1].y, item[0].name))
        if not items:
            continue
        low, high = miny + .02 * height, maxy - .02 * height
        ys: list[float] = []
        for _, point, _ in items:
            y = min(max(point.y, low), high)
            if ys:
                y = max(y, ys[-1] + gap_data)
            ys.append(y)
        if ys[-1] > high:
            shift = ys[-1] - high
            ys = [y - shift for y in ys]
        if ys[0] < low:
            shift = low - ys[0]
            ys = [y + shift for y in ys]

        align = "right" if side < 0 else "left"
        for (row, point, formatted), y in zip(items, ys):
            # The northeast and island groups use a shared outer lane. Small
            # western/central regions use a nearer local lane to avoid leaders
            # traversing half the country.
            if side < 0:
                x_text = max(minx - .035 * width, point.x - .075 * width)
                x_knee = point.x - .025 * width
                if map_union.covers(Point(x_text, y)):
                    if dense_input:
                        continue
                    x_text = minx - .105 * width
                    x_knee = minx - .025 * width
            else:
                x_text = maxx + .105 * width
                x_knee = maxx + .025 * width
            leader_data = ((point.x, point.y), (x_knee, y), (x_text, y))
            leader_px = [tuple(ax.transData.transform(vertex)) for vertex in leader_data]
            ax.plot([point.x, x_knee, x_text], [point.y, y, y], color=muted,
                    lw=.52, solid_capstyle="round", clip_on=False, zorder=3)
            name_artist = ax.text(x_text, y, row.name, ha=align, va="bottom",
                                  transform=offset_copy(ax.transData, fig=fig, y=1.2, units="points"),
                                  family=FONT, fontsize=6.8 if compact else 7.4,
                                  fontweight="bold", color=foreground, clip_on=False, zorder=5)
            value_artist = None
            name_bounds = name_artist.get_window_extent(renderer=renderer)
            boxes = [name_bounds]
            value_bounds = None
            if external_values:
                value_artist = ax.text(x_text, y, formatted, ha=align, va="top",
                                       transform=offset_copy(ax.transData, fig=fig, y=-1.2, units="points"),
                                       family=FONT, fontsize=6.4 if compact else 7.0,
                                       color=foreground, clip_on=False, zorder=5)
                value_bounds = value_artist.get_window_extent(renderer=renderer)
                boxes.append(value_bounds)
            bounds = Bbox.union(boxes).expanded(1.03, 1.08)
            label_overlap = _overlaps(bounds, occupied, 1.02)
            obstacle_overlap = not label_overlap and _hits_obstacle(bounds, leader_px, obstacle_boxes)
            if label_overlap or obstacle_overlap:
                name_artist.remove()
                if value_artist is not None:
                    value_artist.remove()
                ax.lines[-1].remove()
                if obstacle_overlap:
                    blocked_by_obstacle.append(row.name)
                continue
            occupied.append(bounds)
            placed.append(PlacedLabel(row.name, "callout", tuple(bounds.bounds),
                                      tuple(name_bounds.bounds),
                                      tuple(value_bounds.bounds) if value_bounds is not None else None,
                                      (point.x, point.y),
                                      leader_data))
    if blocked_by_obstacle:
        sample = ", ".join(blocked_by_obstacle[:4])
        suffix = f" (+{len(blocked_by_obstacle) - 4} more)" if len(blocked_by_obstacle) > 4 else ""
        warnings.warn(
            f"Omitted {len(blocked_by_obstacle)} geographic callout label(s) that could not clear "
            f"the legend at the current figure dimensions: {sample}{suffix}. "
            "Use a larger figsize or shorter category labels to display all callouts.",
            UserWarning,
            stacklevel=3,
        )
    return placed
