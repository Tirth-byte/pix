"""Responsive Matplotlib renderer for India-first geographic charts."""

from __future__ import annotations

from collections.abc import Mapping
from math import isfinite
from typing import Any
import warnings

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, TwoSlopeNorm
from matplotlib.patches import Patch, Polygon as MplPolygon
from matplotlib.collections import PatchCollection
from matplotlib.transforms import Bbox
from shapely.geometry import LineString, MultiPolygon, Polygon, box

from .geo_labels import place_map_labels
from .themes import Theme


FONT = ("Avenir Next", "Helvetica Neue", "DejaVu Sans")
DISPLAY = ("Iowan Old Style", "Baskerville", "DejaVu Serif")
MISSING_LIGHT = "#DEDCD5"
MISSING_DARK = "#303744"


def _parts(geometry):
    if isinstance(geometry, Polygon):
        yield geometry
    elif isinstance(geometry, MultiPolygon):
        yield from geometry.geoms
    else:
        for item in geometry.geoms:
            yield from _parts(item)


def _luminance(color: Any, background: Any = "#FFFFFF") -> float:
    r, g, b, a = mpl.colors.to_rgba(color)
    br, bg, bb, _ = mpl.colors.to_rgba(background)
    comp = (a * r + (1.0 - a) * br, a * g + (1.0 - a) * bg, a * b + (1.0 - a) * bb)
    values = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in comp]
    return .2126 * values[0] + .7152 * values[1] + .0722 * values[2]


def _fmt(value: Any) -> str:
    if isinstance(value, (int, float)) and isfinite(float(value)):
        return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}".rstrip("0").rstrip(".")
    return str(value)


def _layout(figsize: tuple[float, float], kind: str):
    width, height = figsize
    aspect = width / height
    compact = min(width, height) < 6.2
    if aspect >= 1.45:
        map_rect = (.025, .075, .78 if kind == "numeric" else .74, .82)
        guide_x = .825 if kind == "numeric" else .79
    elif aspect >= 1.15:
        map_rect = (.025, .075, .79 if kind == "numeric" else .75, .82)
        guide_x = .835 if kind == "numeric" else .80
    else:
        map_rect = (.015, .070, .84 if kind == "numeric" else .81, .82)
        guide_x = .875 if kind == "numeric" else .82
    return map_rect, guide_x, compact


def _measured_text(fig, x: float, y: float, text: str, *, fontsize: float,
                   minimum: float, max_right: float = .97, allow_wrap: bool = False, **kwargs):
    """Add figure text and fit it using active-renderer glyph bounds."""
    artist = fig.text(x, y, text, fontsize=fontsize, **kwargs)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    size = fontsize
    while artist.get_window_extent(renderer=renderer).x1 > fig.bbox.width * max_right and size > minimum:
        size = max(minimum, size - .5)
        artist.set_fontsize(size)
        fig.canvas.draw()
    if (allow_wrap and "\n" not in text
            and artist.get_window_extent(renderer=renderer).x1 > fig.bbox.width * max_right):
        words = text.split()
        best_text, best_width = text, float("inf")
        for index in range(1, len(words)):
            candidate = " ".join(words[:index]) + "\n" + " ".join(words[index:])
            artist.set_text(candidate)
            fig.canvas.draw()
            width = artist.get_window_extent(renderer=renderer).width
            if width < best_width:
                best_text, best_width = candidate, width
        artist.set_text(best_text)
        artist.set_linespacing(1.05)
        fig.canvas.draw()
    return artist


def _build_categorical_legend(fig, category_colors: Mapping[str, str], guide_x: float,
                              theme: Theme, compact: bool):
    handles = [Patch(facecolor=color, edgecolor="none", label=category)
               for category, color in category_colors.items()]
    legend = fig.legend(handles=handles, loc="center left", bbox_to_anchor=(guide_x, .52),
                        frameon=False, handlelength=1.6, handleheight=.8, labelspacing=.75,
                        prop={"family": FONT, "size": 7.4 if compact else 8.5},
                        labelcolor=theme.foreground, title="Category")
    legend.get_title().set_fontfamily(FONT)
    legend.get_title().set_fontsize(7.0 if compact else 8.0)
    legend.get_title().set_color(theme.muted)
    legend._legend_box.align = "left"
    return legend


def _position_categorical_legend(fig, legend, guide_x: float, *, right_margin: float = 0.97):
    """Right-anchor the legend inside the figure if it would otherwise clip."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    to_figure = fig.transFigure.inverted()
    bbox = legend.get_window_extent(renderer).transformed(to_figure)
    if bbox.x1 > right_margin:
        shifted_x = max(0.02, guide_x - (bbox.x1 - right_margin))
        legend.set_bbox_to_anchor((shifted_x, .52), transform=fig.transFigure)
        fig.canvas.draw()
        bbox = legend.get_window_extent(renderer).transformed(to_figure)
    if bbox.width > right_margin - 0.02:
        warnings.warn(
            "Categorical legend exceeds the available figure width; "
            "use shorter category labels or a wider figsize.",
            UserWarning,
            stacklevel=3,
        )
    if bbox.y0 < 0.015 or bbox.y1 > 0.985:
        warnings.warn(
            "Categorical legend exceeds the vertical figure bounds; "
            "use fewer categories or a taller figsize.",
            UserWarning,
            stacklevel=3,
        )
    return bbox


def _build_numeric_colorbar(fig, norm, cmap: str, guide_x: float, theme: Theme,
                            compact: bool, unit: str | None):
    cax = fig.add_axes((guide_x, .285 if compact else .27, .020 if compact else .018,
                        .40 if compact else .45))
    colorbar = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
    colorbar.outline.set_visible(False)
    colorbar.ax.tick_params(labelsize=7.0 if compact else 8.0, length=2.5,
                            color=theme.muted, labelcolor=theme.foreground, pad=4)
    if unit:
        colorbar.ax.set_title(unit, family=FONT, fontsize=7.0 if compact else 8.0,
                              color=theme.foreground, pad=9, loc="left")
    return cax, colorbar


def _colorbar_footprint_px(fig, cax) -> Bbox:
    """Measure the full colorbar footprint including ticks, labels, title, and offset text."""
    renderer = fig.canvas.get_renderer()
    boxes = [cax.get_window_extent(renderer), cax.get_tightbbox(renderer)]
    for artist in cax.texts:
        if artist.get_visible() and artist.get_text().strip():
            boxes.append(artist.get_window_extent(renderer))
    return Bbox.union([box_item for box_item in boxes if box_item is not None])


def _position_numeric_colorbar(fig, cax, guide_x: float, *, right_margin: float = 0.97) -> Bbox:
    """Right-anchor the numeric colorbar inside the figure if its full footprint clips."""
    fig.canvas.draw()
    to_figure = fig.transFigure.inverted()
    bbox = _colorbar_footprint_px(fig, cax).transformed(to_figure)
    if bbox.x1 > right_margin:
        pos = cax.get_position()
        shifted_x = max(0.02, pos.x0 - (bbox.x1 - right_margin))
        cax.set_position((shifted_x, pos.y0, pos.width, pos.height))
        fig.canvas.draw()
        bbox = _colorbar_footprint_px(fig, cax).transformed(to_figure)
    if bbox.width > right_margin - 0.02:
        warnings.warn(
            "Numeric colorbar exceeds the available figure width; "
            "use a shorter unit label or a wider figsize.",
            UserWarning,
            stacklevel=3,
        )
    if bbox.y0 < 0.015 or bbox.y1 > 0.985:
        warnings.warn(
            "Numeric colorbar exceeds the vertical figure bounds; "
            "use a taller figsize.",
            UserWarning,
            stacklevel=3,
        )
    return bbox


def _measure_reflow_width_px(fig, ax, labels, obstacle_px: Bbox, *, min_width_px: float,
                             warn_min_width: bool = True) -> float | None:
    """Return the required axes width in pixels to clear obstacle_px, or None if clear."""
    renderer = fig.canvas.get_renderer()
    slack_px = renderer.points_to_pixels(1.5)
    eff_ax_px = ax.get_window_extent(renderer)
    obstacle_poly = box(obstacle_px.x0, obstacle_px.y0, obstacle_px.x1, obstacle_px.y1)
    required_width_px: float | None = None

    if eff_ax_px.x1 > obstacle_px.x0 and eff_ax_px.y1 >= obstacle_px.y0 and eff_ax_px.y0 <= obstacle_px.y1:
        required_width_px = obstacle_px.x0 - eff_ax_px.x0 - slack_px

    for label in labels:
        if label.placement != "callout" or label.leader is None:
            continue
        leader_px = [tuple(ax.transData.transform(vertex)) for vertex in label.leader]
        label_bbox = Bbox.from_bounds(*label.bounds)
        if leader_px[-1][0] <= eff_ax_px.x0 + eff_ax_px.width * 0.5:
            continue
        if not (label_bbox.overlaps(obstacle_px) or LineString(leader_px).intersects(obstacle_poly)):
            continue
        anchor_x_px = leader_px[-1][0]
        text_right_px = max(label_bbox.x1, anchor_x_px)
        text_width_px = max(0.0, text_right_px - anchor_x_px)
        fraction = (anchor_x_px - eff_ax_px.x0) / max(eff_ax_px.width, 1.0)
        if fraction <= 0.0:
            continue
        needed = (obstacle_px.x0 - eff_ax_px.x0 - text_width_px - slack_px) / fraction
        if required_width_px is None or needed < required_width_px:
            required_width_px = needed

    if required_width_px is None:
        return None
    if required_width_px < min_width_px:
        if warn_min_width:
            warnings.warn(
                "Figure dimensions are too tight to allocate full space for both the map "
                "and side guide without shrinking below the minimum map width.",
                UserWarning,
                stacklevel=3,
            )
        return min_width_px
    return required_width_px


def render_map(boundaries, values: Mapping[str, Any], *, kind: str, theme: Theme,
               title: str | None, subtitle: str | None, source: str | None,
               unit: str | None, figsize: tuple[float, float], cmap: str,
               vmin: float | None, vmax: float | None, center: float | None,
               category_colors: Mapping[str, str], show_labels: bool,
               label_mode: str = "smart"):
    numeric = [float(value) for value in values.values() if value is not None] if kind == "numeric" else []
    norm = None
    colorizer = None
    if kind == "numeric":
        lo = (min(numeric) if numeric else 0.0) if vmin is None else float(vmin)
        hi = (max(numeric) if numeric else 1.0) if vmax is None else float(vmax)
        if lo > hi:
            raise ValueError("vmin must not exceed vmax.")
        if lo == hi:
            pad = max(abs(lo) * .05, .5)
            lo, hi = lo - pad, hi + pad
        if center is not None and not lo < float(center) < hi:
            raise ValueError("center must fall strictly between the effective vmin and vmax.")
        norm = TwoSlopeNorm(vmin=lo, vcenter=float(center), vmax=hi) if center is not None else Normalize(lo, hi)
        colorizer = mpl.colormaps[cmap]

    fig = plt.figure(figsize=figsize, facecolor=theme.background)
    map_rect, guide_x, compact = _layout(figsize, kind)
    ax = fig.add_axes(map_rect, facecolor=theme.background)
    ax.set_axis_off()

    patches, colors, row_color = [], [], {}
    for row in boundaries.itertuples():
        value = values.get(row.name)
        if value is None:
            color = MISSING_DARK if theme.name == "midnight" else MISSING_LIGHT
        elif kind == "numeric":
            color = colorizer(norm(float(value)))
        else:
            color = category_colors[str(value)]
        row_color[row.name] = color
        for part in _parts(row.geometry):
            patches.append(MplPolygon(list(part.exterior.coords), closed=True))
            colors.append(color)
    # Subtle hairline border so pale numeric fills and tiny islands remain clearly
    # delineated against the light Editorial paper background or dark Midnight ground.
    border_color = "#1B2230" if theme.name == "midnight" else "#C9C4B8"
    collection = PatchCollection(patches, facecolors=colors, edgecolors=border_color,
                                  linewidths=.58 if compact else .68, antialiased=True, zorder=1)
    ax.add_collection(collection)
    minx, miny, maxx, maxy = boundaries.total_bounds
    width, height = maxx - minx, maxy - miny
    if label_mode == "all":
        lane = 0.26 if not compact else 0.20
    elif label_mode == "smart" and not compact:
        lane = 0.20
    elif label_mode == "smart":
        lane = 0.12
    else:
        lane = 0.025
    ax.set_xlim(minx - lane * width, maxx + lane * width)
    ax.set_ylim(miny - .035 * height, maxy + .035 * height)
    ax.set_aspect("equal")

    legend_obj = None
    legend_bbox_fig = None
    cax = None
    if kind == "categorical":
        legend_obj = _build_categorical_legend(fig, category_colors, guide_x, theme, compact)
        legend_bbox_fig = _position_categorical_legend(fig, legend_obj, guide_x)
        guide_footprint_fig = legend_bbox_fig
    else:
        cax, _ = _build_numeric_colorbar(fig, norm, cmap, guide_x, theme, compact, unit)
        guide_footprint_fig = _position_numeric_colorbar(fig, cax, guide_x)

    renderer = fig.canvas.get_renderer()
    gutter_px = renderer.points_to_pixels(10.0)
    guide_px = guide_footprint_fig.transformed(fig.transFigure)
    obstacle_px = Bbox.from_extents(
        guide_px.x0 - gutter_px,
        guide_px.y0 - gutter_px * 0.6,
        guide_px.x1 + gutter_px * 0.5,
        guide_px.y1 + gutter_px * 0.6,
    )

    title_size = 17 if compact else (21 if figsize[0] / figsize[1] > 1.3 else 22)
    subtitle_size = 8.2 if compact else 9.5
    title_artist = None
    subtitle_artist = None
    if title:
        title_artist = _measured_text(fig, .055, .957, title, fontsize=title_size,
                                      minimum=15 if compact else 17, ha="left", va="top",
                                      family=DISPLAY, fontweight="bold", color=theme.foreground,
                                      allow_wrap=True)
    if subtitle:
        subtitle_y = .904
        if title_artist is not None:
            title_bottom = title_artist.get_window_extent(fig.canvas.get_renderer()).transformed(
                fig.transFigure.inverted()).y0
            subtitle_y = min(subtitle_y, title_bottom - .012)
        subtitle_artist = _measured_text(fig, .055, subtitle_y, subtitle, fontsize=subtitle_size,
                                         minimum=7.5 if compact else 8.2, ha="left", va="top",
                                         family=FONT, color=theme.muted)

    missing = sum(1 for region_name in boundaries["name"] if values.get(region_name) is None)
    missing_handle = Patch(facecolor=MISSING_DARK if theme.name == "midnight" else MISSING_LIGHT,
                           edgecolor=theme.muted, linewidth=.45)
    missing_legend = fig.legend([missing_handle], [f"No data · {missing}"], loc="lower left",
                                bbox_to_anchor=(.05, .090 if compact else .055), frameon=False,
                                handlelength=1.35,
                                prop={"family": FONT, "size": 6.8 if compact else 7.6},
                                labelcolor=theme.muted)

    note_size = 5.8 if compact else 6.7
    source_artist = None
    if source:
        source_artist = _measured_text(fig, .055, .068 if compact else .040, source,
                                       fontsize=note_size, minimum=5.8 if compact else 6.2,
                                       family=FONT, color=theme.muted, va="bottom")
    boundary_note = ("Boundaries: geoBoundaries IND ADM1 (source updated 2023-01-19; build 2023-12-12), CC BY 2.5 IN. "
                     + ("\n" if compact else "")
                     + "Not verified as Survey of India official boundary data.")
    boundary_artist = _measured_text(
        fig, .055, .012 if compact else .018, boundary_note,
        fontsize=max(5.8 if compact else 5.4, note_size - .25),
        minimum=5.8 if compact else 6.0, family=FONT, linespacing=1.25,
        color=theme.muted, va="bottom",
    )

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    header_boxes = [
        artist.get_window_extent(renderer)
        for artist in (title_artist, subtitle_artist)
        if artist is not None
    ]
    footer_boxes = [
        artist.get_window_extent(renderer)
        for artist in (missing_legend, source_artist, boundary_artist)
        if artist is not None
    ]
    top_limit_px = min((b.y0 for b in header_boxes), default=fig.bbox.y1)
    bottom_limit_px = max((b.y1 for b in footer_boxes), default=fig.bbox.y0)
    text_pad_px = renderer.points_to_pixels(4.0)
    text_obstacles = tuple(
        Bbox.from_extents(b.x0 - text_pad_px, b.y0 - text_pad_px, b.x1 + text_pad_px, b.y1 + text_pad_px)
        for b in (*header_boxes, *footer_boxes)
    )

    label_layout = []
    if label_mode != "none":
        label_layout = place_map_labels(
            fig, ax, boundaries, values, row_color, value_text=_fmt, luminance=_luminance,
            foreground=theme.foreground, muted=theme.muted, unit=unit, compact=compact,
            external_values=True, obstacle_boxes=text_obstacles,
            top_limit_px=top_limit_px, bottom_limit_px=bottom_limit_px,
            background=theme.background,
            label_mode=label_mode, warn_unplaced=False,
        )

    min_width_px = fig.bbox.width * 0.28
    did_reflow = False
    for attempt in range(2):
        fig.canvas.draw()
        required_width_px = _measure_reflow_width_px(
            fig, ax, label_layout, obstacle_px, min_width_px=min_width_px,
            warn_min_width=(attempt == 1 or label_mode == "none"),
        )
        if required_width_px is None:
            break
        did_reflow = True
        eff_ax_fig = ax.get_position()
        new_width_fig = required_width_px / fig.bbox.width
        ax.set_position((eff_ax_fig.x0, map_rect[1], new_width_fig, map_rect[3]))
        for artist in list(ax.texts):
            artist.remove()
        for line in list(ax.lines):
            line.remove()
        fig.canvas.draw()
        if label_mode == "none":
            break
        pass_obstacles = (obstacle_px, *text_obstacles) if attempt == 1 else text_obstacles
        label_layout = place_map_labels(
            fig, ax, boundaries, values, row_color, value_text=_fmt, luminance=_luminance,
            foreground=theme.foreground, muted=theme.muted, unit=unit, compact=compact,
            external_values=True, obstacle_boxes=pass_obstacles,
            top_limit_px=top_limit_px, bottom_limit_px=bottom_limit_px,
            background=theme.background, label_mode=label_mode,
            warn_unplaced=(attempt == 1 and label_mode != "all"),
        )
    if label_mode == "all":
        placed_names = {item.name for item in label_layout}
        supplied_names = [
            region_name for region_name in boundaries["name"]
            if values.get(region_name) is not None
        ]
        missing_names = sorted(name for name in supplied_names if name not in placed_names)
        if missing_names:
            sample = ", ".join(missing_names[:6])
            suffix = f" (+{len(missing_names) - 6} more)" if len(missing_names) > 6 else ""
            rec = "(14.8, 10.0)" if kind == "categorical" else "(13.5, 9.8)"
            warnings.warn(
                f"label_mode='all' could not place {len(missing_names)} region label(s) without "
                f"overlap or clipping at figsize={tuple(round(v, 1) for v in figsize)}: "
                f"{sample}{suffix}. Use a larger figsize (recommended: {rec} or larger).",
                UserWarning,
                stacklevel=3,
            )

    # In complete-label mode, tighten any excess horizontal gap between the rightmost
    # placed callout and the side guide so the map, callout lanes, and guide read as one
    # cohesive composition (never pulling the guide left past the callout lane).
    if label_mode == "all" and not compact and label_layout:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        to_figure = fig.transFigure.inverted()
        right_edge_px = max(
            max(Bbox.from_bounds(*lb.name_bounds).x1,
                Bbox.from_bounds(*lb.value_bounds).x1 if lb.value_bounds else 0.0)
            for lb in label_layout
        )
        map_right_px = ax.transData.transform((maxx, 0.0))[0]
        content_right_fig = max(right_edge_px, map_right_px) / fig.bbox.width
        desired_guide_x = min(0.86, content_right_fig + 0.036)
        if kind == "numeric" and cax is not None:
            pos = cax.get_position()
            cur_left = guide_footprint_fig.x0
            delta = desired_guide_x - cur_left
            if delta < -0.02:
                cax.set_position((pos.x0 + delta, pos.y0, pos.width, pos.height))
                fig.canvas.draw()
                guide_footprint_fig = _colorbar_footprint_px(fig, cax).transformed(to_figure)
        elif kind == "categorical" and legend_obj is not None:
            cur_left = legend_bbox_fig.x0
            delta = desired_guide_x - cur_left
            if delta < -0.02:
                new_anchor_x = max(0.02, guide_x + delta)
                legend_obj.set_bbox_to_anchor((new_anchor_x, .52), transform=fig.transFigure)
                fig.canvas.draw()
                legend_bbox_fig = legend_obj.get_window_extent(renderer).transformed(to_figure)
                guide_footprint_fig = legend_bbox_fig

    guide_bounds = None
    if kind == "numeric":
        assert cax is not None
        guide_bounds = cax.get_position().bounds
    else:
        assert legend_bbox_fig is not None
        guide_bounds = legend_bbox_fig.bounds
    fig.canvas.draw()
    to_figure = fig.transFigure.inverted()
    renderer = fig.canvas.get_renderer()
    footer_bounds = {
        "missing": tuple(missing_legend.get_window_extent(renderer).transformed(to_figure).bounds),
        "source": (tuple(source_artist.get_window_extent(renderer).transformed(to_figure).bounds)
                   if source_artist is not None else None),
        "boundary": tuple(boundary_artist.get_window_extent(renderer).transformed(to_figure).bounds),
    }
    header_bounds = {
        "title": (tuple(title_artist.get_window_extent(renderer).transformed(to_figure).bounds)
                  if title_artist is not None else None),
        "subtitle": (tuple(subtitle_artist.get_window_extent(renderer).transformed(to_figure).bounds)
                     if subtitle_artist is not None else None),
    }
    layout = {"map_bounds": ax.get_position().bounds, "guide_bounds": guide_bounds,
              "labels": label_layout, "compact": compact,
              "header_bounds": header_bounds, "footer_bounds": footer_bounds}
    return fig, norm, layout
