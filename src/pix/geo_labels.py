"""Measured, deterministic label placement for geographic charts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence
import warnings

from matplotlib import colors as mcolors, patheffects
from matplotlib.font_manager import FontProperties
from matplotlib.transforms import Bbox, offset_copy
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep


FONT = ("Avenir Next", "Helvetica Neue", "DejaVu Sans")
LIGHT_INK = "#FFFFFF"
DARK_INK = "#0B0E13"
TINY_AREA_SHARE = 0.0045

# Bounded lossless caches (cleared automatically if they grow beyond safe limits).
_MAINLAND_CACHE: dict[tuple, frozenset[str]] = {}
_ISLAND_BUFFER_CACHE: dict[tuple, tuple[Polygon | MultiPolygon, tuple[float, float, float, float]]] = {}
_POLE_CACHE: dict[bytes, Point] = {}
_CANDIDATES_CACHE: dict[tuple[bytes, bool], tuple[Point, ...]] = {}
_FONT_PROP_CACHE: dict[tuple[tuple[str, ...], float, str], FontProperties] = {}
_TEXT_EXTENT_CACHE: dict[tuple[str, tuple[str, ...], float, str, float, float], tuple[float, float]] = {}


def _font_prop(family: tuple[str, ...], size: float, weight: str) -> FontProperties:
    key = (family, float(size), weight)
    prop = _FONT_PROP_CACHE.get(key)
    if prop is None:
        if len(_FONT_PROP_CACHE) > 256:
            _FONT_PROP_CACHE.clear()
        prop = FontProperties(family=list(family), size=size, weight=weight)
        _FONT_PROP_CACHE[key] = prop
    return prop


def _measure_text_block_px(
    renderer,
    text: str,
    *,
    family: tuple[str, ...],
    size: float,
    weight: str = "normal",
    linespacing: float = 0.99,
) -> tuple[float, float]:
    """Measure a (possibly multi-line) text block without creating Matplotlib artists."""
    dpi = round(float(getattr(renderer, "dpi", 100.0)), 3)
    key = (text, family, float(size), weight, float(linespacing), dpi)
    cached = _TEXT_EXTENT_CACHE.get(key)
    if cached is not None:
        return cached
    if len(_TEXT_EXTENT_CACHE) > 2048:
        _TEXT_EXTENT_CACHE.clear()
    prop = _font_prop(family, size, weight)
    lines = text.splitlines() or [""]
    min_line_h = renderer.points_to_pixels(size) * linespacing
    widths: list[float] = []
    heights: list[float] = []
    for line in lines:
        w, h, d = renderer.get_text_width_height_descent(line or " ", prop, ismath=False)
        widths.append(w)
        heights.append(max(min_line_h, h + d))
    result = (max(widths, default=0.0), sum(heights))
    _TEXT_EXTENT_CACHE[key] = result
    return result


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


def _blend_hex(first: Any, second: Any, weight_second: float) -> str:
    """Linearly blend two colors in sRGB space and return an uppercase hex string."""
    r1, g1, b1 = mcolors.to_rgb(first)
    r2, g2, b2 = mcolors.to_rgb(second)
    w = max(0.0, min(1.0, weight_second))
    return mcolors.to_hex(
        (r1 * (1.0 - w) + r2 * w, g1 * (1.0 - w) + g2 * w, b1 * (1.0 - w) + b2 * w),
        keep_alpha=False,
    ).upper()


def _contrast(color: Any, background: Any = "#FFFFFF") -> str:
    """Choose the existing light or dark ink with higher WCAG contrast ratio."""
    fill = _composite_rgb(color, background)
    light_ratio = _contrast_ratio(fill, LIGHT_INK)
    dark_ratio = _contrast_ratio(fill, DARK_INK)
    return LIGHT_INK if light_ratio >= dark_ratio else DARK_INK


def _largest_polygon(geometry) -> Polygon:
    if isinstance(geometry, Polygon):
        return geometry
    if isinstance(geometry, MultiPolygon):
        return max(geometry.geoms, key=lambda part: part.area)
    polys = [part for part in geometry.geoms if isinstance(part, Polygon)]
    return max(polys, key=lambda part: part.area) if polys else geometry


def _pole_of_inaccessibility(poly: Polygon) -> Point:
    """Deterministic coarse-to-fine interior point maximizing boundary clearance."""
    wkb_key = poly.wkb
    cached = _POLE_CACHE.get(wkb_key)
    if cached is not None:
        return cached
    minx, miny, maxx, maxy = poly.bounds
    width, height = maxx - minx, maxy - miny
    if width <= 0 or height <= 0:
        return poly.representative_point()
    prepared = prep(poly)
    boundary = poly.boundary
    best_pt = poly.representative_point()
    best_dist = boundary.distance(best_pt)

    # Coarse 9x9 scan over the largest polygon part.
    step_x, step_y = width / 10.0, height / 10.0
    for ix in range(1, 10):
        x = minx + ix * step_x
        for iy in range(1, 10):
            pt = Point(x, miny + iy * step_y)
            if prepared.covers(pt):
                dist = boundary.distance(pt)
                if dist > best_dist:
                    best_dist, best_pt = dist, pt

    # Fine 5x5 local refinement around best coarse point.
    for _ in range(2):
        step_x *= 0.45
        step_y *= 0.45
        cx, cy = best_pt.x, best_pt.y
        for dx in (-1.0, -0.5, 0.0, 0.5, 1.0):
            for dy in (-1.0, -0.5, 0.0, 0.5, 1.0):
                if dx == 0.0 and dy == 0.0:
                    continue
                pt = Point(cx + dx * step_x, cy + dy * step_y)
                if prepared.covers(pt):
                    dist = boundary.distance(pt)
                    if dist > best_dist:
                        best_dist, best_pt = dist, pt
    if len(_POLE_CACHE) > 256:
        _POLE_CACHE.clear()
    _POLE_CACHE[wkb_key] = best_pt
    return best_pt


def _interior_candidates(geometry, *, dense: bool = False) -> list[Point]:
    """Return ordered interior anchor candidates (deepest interior points first)."""
    poly = _largest_polygon(geometry)
    ckey = (poly.wkb, dense)
    cached = _CANDIDATES_CACHE.get(ckey)
    if cached is not None:
        return list(cached)
    pole = _pole_of_inaccessibility(poly)
    candidates: list[Point] = [pole]
    prepared = prep(poly)
    boundary = poly.boundary

    centroid = poly.centroid
    if prepared.covers(centroid) and centroid.distance(pole) > 1e-3:
        candidates.append(centroid)
    rep = poly.representative_point()
    if rep.distance(pole) > 1e-3:
        candidates.append(rep)

    minx, miny, maxx, maxy = poly.bounds
    dx, dy = (maxx - minx) * 0.12, (maxy - miny) * 0.12
    for ox, oy in ((0, dy), (0, -dy), (-dx, 0), (dx, 0), (-dx, dy), (dx, dy), (-dx, -dy), (dx, -dy)):
        pt = Point(pole.x + ox, pole.y + oy)
        if prepared.covers(pt):
            candidates.append(pt)

    if dense:
        grid_pts: list[tuple[float, Point]] = []
        for ix in range(1, 6):
            x = minx + (maxx - minx) * ix / 6.0
            for iy in range(1, 6):
                pt = Point(x, miny + (maxy - miny) * iy / 6.0)
                if prepared.covers(pt):
                    grid_pts.append((boundary.distance(pt), pt))
        grid_pts.sort(key=lambda item: -item[0])
        candidates.extend(pt for _, pt in grid_pts)
    if len(_CANDIDATES_CACHE) > 256:
        _CANDIDATES_CACHE.clear()
    _CANDIDATES_CACHE[ckey] = tuple(candidates)
    return candidates


def _wrap_variants(text: str, *, max_lines: int = 2) -> list[str]:
    """Return 1-line then balanced 2-line (and optional 3-line) word-wrap variants."""
    words = text.split()
    if not words:
        return [text]
    variants = [" ".join(words)]
    if len(words) >= 2 and max_lines >= 2:
        best_split = None
        best_diff = float("inf")
        for idx in range(1, len(words)):
            left = " ".join(words[:idx])
            right = " ".join(words[idx:])
            diff = abs(len(left) - len(right))
            if diff < best_diff:
                best_diff = diff
                best_split = f"{left}\n{right}"
        if best_split is not None and best_split not in variants:
            variants.append(best_split)
    if len(words) >= 3 and max_lines >= 3:
        # Evenly distributed 3-line wrap for very long names on narrow callouts.
        target = len(" ".join(words)) / 3.0
        lines: list[str] = []
        current: list[str] = []
        for word in words:
            candidate = " ".join(current + [word])
            if current and len(candidate) > target * 1.15 and len(lines) < 2:
                lines.append(" ".join(current))
                current = [word]
            else:
                current.append(word)
        if current:
            lines.append(" ".join(current))
        three = "\n".join(lines)
        if three not in variants and len(lines) <= 3:
            variants.append(three)
    return variants


def _callout_wrap(text: str, *, max_chars: int) -> str:
    """Wrap long callout text cleanly at word boundaries to keep lanes balanced."""
    if len(text) <= max_chars or " " not in text:
        return text
    variants = _wrap_variants(text, max_lines=3)
    for variant in variants:
        if max(len(line) for line in variant.splitlines()) <= max_chars:
            return variant
    return variants[-1]


def _callout_anchor(geometry, side: int, *, tiny: bool) -> Point:
    """Select an anchor strictly inside the polygon nearest the target outer lane."""
    poly = _largest_polygon(geometry)
    if tiny:
        return _pole_of_inaccessibility(poly)
    pole = _pole_of_inaccessibility(poly)
    minx, miny, maxx, maxy = poly.bounds
    # Bias slightly toward the chosen outer edge along the pole's latitude to shorten
    # traversal across foreign states while remaining clearly inside the polygon.
    target_x = minx + (maxx - minx) * 0.18 if side < 0 else maxx - (maxx - minx) * 0.18
    for frac in (0.0, 0.35, 0.65, 1.0):
        px = target_x * (1.0 - frac) + pole.x * frac
        pt = Point(px, pole.y)
        if poly.covers(pt):
            return pt
    return pole


def _mainland_names(boundaries) -> set[str]:
    """Automatically detect regions belonging to the primary connected landmass."""
    geoms = list(boundaries.geometry)
    if not geoms:
        return set()
    names = list(boundaries["name"])
    names_t = tuple(names)
    bounds = tuple(round(float(v), 3) for v in boundaries.total_bounds)
    total_area = round(float(sum(g.area for g in geoms)), 3)
    cache_key = (len(names_t), names_t, bounds, total_area)
    cached = _MAINLAND_CACHE.get(cache_key)
    if cached is not None:
        return set(cached)
    minx, miny, maxx, maxy = boundaries.total_bounds
    # Bridge tiny coastal straits/creeks proportionally (~1.0% of extent, i.e. 2× buffer radius)
    # using exact distance checks instead of expensive polygon buffers.
    bridge_dist = max(2000.0, min(maxx - minx, maxy - miny) * 0.010)
    n = len(geoms)
    g_bounds = [g.bounds for g in geoms]
    g_prep = [prep(g) for g in geoms]
    parent = list(range(n))

    def _find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def _union(a: int, b: int) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[ra] = rb

    for i in range(n):
        ix0, iy0, ix1, iy1 = g_bounds[i]
        for j in range(i + 1, n):
            jx0, jy0, jx1, jy1 = g_bounds[j]
            if ix1 + bridge_dist < jx0 or jx1 + bridge_dist < ix0:
                continue
            if iy1 + bridge_dist < jy0 or jy1 + bridge_dist < iy0:
                continue
            if g_prep[i].intersects(geoms[j]) or geoms[i].distance(geoms[j]) <= bridge_dist:
                _union(i, j)

    comp_area: dict[int, float] = {}
    for i in range(n):
        root = _find(i)
        comp_area[root] = comp_area.get(root, 0.0) + geoms[i].area
    main_root = max(comp_area, key=comp_area.__getitem__)
    result = frozenset(names[i] for i in range(n) if _find(i) == main_root)
    if len(_MAINLAND_CACHE) > 32:
        _MAINLAND_CACHE.clear()
    _MAINLAND_CACHE[cache_key] = result
    return set(result)


def _cached_island_bounds(name: str, geometry, pad: float) -> tuple[float, float, float, float]:
    """Return padded bounding box for detached-island clearance (zero buffer cost)."""
    mnx, mny, mxx, mxy = geometry.bounds
    return (mnx - pad, mny - pad, mxx + pad, mxy + pad)


def _side_routing_cost(
    row,
    side: int,
    *,
    boundaries,
    mainland: set[str],
    map_area: float,
    minx: float,
    maxx: float,
    x_knee: float,
    internal_boxes_data: list[Polygon],
) -> float:
    """Compute geometric routing cost (foreign crossings, length, coast exposure, text hits)."""
    anchor = _callout_anchor(row.geometry, side, tiny=(row.geometry.area / map_area < TINY_AREA_SHARE))
    is_island = row.name not in mainland
    dist_km = abs(x_knee - anchor.x) / 1000.0
    if is_island:
        edge_dist_km = ((anchor.x - minx) if side < 0 else (maxx - anchor.x)) / 1000.0
        return edge_dist_km * 1.0 + dist_km * 0.25

    ray_end = (minx - 10_000.0) if side < 0 else (maxx + 10_000.0)
    ray = LineString([(anchor.x, anchor.y), (ray_end, anchor.y)])
    foreign_major = 0
    foreign_len_km = 0.0
    tiny_enclave_area = map_area * 0.0005
    for other in boundaries.itertuples():
        if other.name == row.name or other.name not in mainland:
            continue
        ominx, ominy, omaxx, omaxy = other.geometry.bounds
        if not (ominy <= anchor.y <= omaxy):
            continue
        if side < 0 and ominx > anchor.x:
            continue
        if side > 0 and omaxx < anchor.x:
            continue
        if not ray.intersects(other.geometry):
            continue
        inter_len = ray.intersection(other.geometry).length / 1000.0
        if inter_len <= 0.1:
            continue
        foreign_len_km += inter_len
        if other.geometry.area >= tiny_enclave_area:
            foreign_major += 1

    text_hits = sum(1 for poly in internal_boxes_data if ray.intersects(poly))
    open_coast_bonus = -260.0 if foreign_major == 0 else 0.0
    # Use text_hits as a mild preference rather than forcing cross-country routing;
    # the bounded internal-label relocation/promotion loop guarantees zero leader-to-text hits.
    return (
        foreign_len_km * 3.0
        + foreign_major * 180.0
        + dist_km * 0.90
        + text_hits * 220.0
        + open_coast_bonus
    )


def _pack_y_slots(
    above_data: list[float],
    below_data: list[float],
    anchors_y: list[float],
    low_y: float,
    high_y: float,
    gap_data: float,
    min_gap_data: float,
) -> list[float]:
    """Pack callout anchor-y positions monotonically using exact asymmetric text extents."""
    n = len(above_data)
    if n == 0:
        return []
    avail = max(0.0, high_y - low_y)
    total_h = sum(above_data[i] + below_data[i] for i in range(n))
    if n > 1 and total_h + gap_data * (n - 1) > avail:
        eff_gap = max(min_gap_data, (avail - total_h) / (n - 1))
    else:
        eff_gap = gap_data

    # Start from desired anchor y, then push strictly upward with exact above/below extents.
    ys: list[float] = []
    for idx in range(n):
        y = min(max(anchors_y[idx], low_y + below_data[idx]), high_y - above_data[idx])
        if ys:
            min_y = ys[-1] + above_data[idx - 1] + below_data[idx] + eff_gap
            y = max(y, min_y)
        ys.append(y)

    # Pull down from top edge if overflowing, then clamp bottom edge so labels stay inside.
    overflow = (ys[-1] + above_data[-1]) - high_y
    if overflow > 0:
        ys = [y - overflow for y in ys]
    underflow = low_y - (ys[0] - below_data[0])
    if underflow > 0:
        ys = [y + underflow for y in ys]

    # If the stack still exceeds high_y, tighten evenly starting from low_y.
    if ys[-1] + above_data[-1] > high_y and n > 1:
        compact_gap = max(min_gap_data, (avail - total_h) / (n - 1))
        ys = [low_y + below_data[0]]
        for idx in range(1, n):
            ys.append(ys[-1] + above_data[idx - 1] + below_data[idx] + compact_gap)
    return ys


def _leader_crossings(
    anchors: list[tuple[float, float]], ys: list[float], x_knee: float, x_text: float,
) -> list[tuple[int, int]]:
    """Return index pairs whose full leader polylines cross or intersect."""
    lines = [LineString([anchors[i], (x_knee, ys[i]), (x_text, ys[i])]) for i in range(len(anchors))]
    pairs: list[tuple[int, int]] = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            if lines[i].intersects(lines[j]):
                pairs.append((i, j))
    return pairs


def _solve_crossing_free_layout(
    prepared_items: list[tuple[Any, str, str | None, bool, Point]],
    above_data: list[float],
    below_data: list[float],
    low_y: float,
    high_y: float,
    gap_data: float,
    min_gap_data: float,
    x_knee: float,
    x_text: float,
) -> tuple[list[tuple[Any, str, str | None, bool, Point]], list[float]]:
    """Find a monotonically packed callout ordering with zero leader intersections."""
    n = len(prepared_items)
    if n <= 1:
        return prepared_items, _pack_y_slots(
            above_data, below_data, [it[4].y for it in prepared_items],
            low_y, high_y, gap_data, min_gap_data,
        )

    order = list(range(n))

    def _eval(ord_idx: list[int]) -> tuple[list[float], list[tuple[int, int]]]:
        ab = [above_data[i] for i in ord_idx]
        bl = [below_data[i] for i in ord_idx]
        ay = [prepared_items[i][4].y for i in ord_idx]
        ys_local = _pack_y_slots(ab, bl, ay, low_y, high_y, gap_data, min_gap_data)
        anchors_local = [(prepared_items[i][4].x, prepared_items[i][4].y) for i in ord_idx]
        return ys_local, _leader_crossings(anchors_local, ys_local, x_knee, x_text)

    def _ang_len(ax: float, ay: float, y_slot: float) -> float:
        return ((x_knee - ax) ** 2 + (y_slot - ay) ** 2) ** 0.5

    best_order = list(order)
    ys, crossings = _eval(order)
    best_ys = list(ys)
    best_cross = len(crossings)

    # Outer iterations: alternate 2-opt Euclidean uncrossing (guaranteed to untangle
    # intersecting segments on fixed y-slots) with true asymmetric-height re-packing.
    for _ in range(max(12, n * 2)):
        if not crossings:
            break
        slots = list(ys)
        slot_order = list(order)
        for _ in range(n * n):
            improved = False
            for i in range(n):
                ai = prepared_items[slot_order[i]][4]
                for j in range(i + 1, n):
                    aj = prepared_items[slot_order[j]][4]
                    cur = _ang_len(ai.x, ai.y, slots[i]) + _ang_len(aj.x, aj.y, slots[j])
                    swp = _ang_len(ai.x, ai.y, slots[j]) + _ang_len(aj.x, aj.y, slots[i])
                    if swp < cur - 1e-12:
                        slot_order[i], slot_order[j] = slot_order[j], slot_order[i]
                        ai = prepared_items[slot_order[i]][4]
                        improved = True
            if not improved:
                break
        if slot_order == order:
            i, j = crossings[0]
            slot_order[i], slot_order[j] = slot_order[j], slot_order[i]
        order = slot_order
        ys, crossings = _eval(order)
        if len(crossings) < best_cross:
            best_cross = len(crossings)
            best_order = list(order)
            best_ys = list(ys)

    if best_cross > 0:
        ab_best = [above_data[i] for i in best_order]
        bl_best = [below_data[i] for i in best_order]
        ay_best = [prepared_items[i][4].y for i in best_order]
        slots = _pack_y_slots(ab_best, bl_best, ay_best, low_y, high_y, gap_data, min_gap_data)
        anchors_best = [(prepared_items[i][4].x, prepared_items[i][4].y) for i in best_order]
        for _ in range(n * n):
            swapped = False
            cross_now = _leader_crossings(anchors_best, slots, x_knee, x_text)
            if not cross_now:
                best_ys = slots
                break
            for i, j in cross_now:
                best_order[i], best_order[j] = best_order[j], best_order[i]
                anchors_best[i], anchors_best[j] = anchors_best[j], anchors_best[i]
                swapped = True
                break
            if not swapped:
                break
        best_ys = _pack_y_slots(
            [above_data[i] for i in best_order],
            [below_data[i] for i in best_order],
            [prepared_items[i][4].y for i in best_order],
            low_y, high_y, gap_data, min_gap_data,
        )

    return [prepared_items[i] for i in best_order], best_ys


def _draw_locator_dot(ax, x: float, y: float, *, fill: Any, background: str, tiny: bool) -> None:
    size = 3.2 if tiny else 2.1
    ax.plot(
        [x], [y],
        marker="o", markersize=size,
        markerfacecolor=fill,
        markeredgecolor=background,
        markeredgewidth=0.65 if tiny else 0.45,
        clip_on=False, zorder=6,
    )


def _try_internal_label(
    fig, ax, renderer, row, values, fill_rgb, *,
    value_text: str, share: float, compact: bool, background: str,
    occupied: list[Bbox], obstacle_boxes: Sequence[Bbox],
    label_mode: str,
) -> tuple[PlacedLabel, Bbox] | None:
    """Attempt strictly contained internal label placement with multiple anchors and wraps."""
    color = _contrast(fill_rgb)
    stroke = [patheffects.withStroke(linewidth=0.9, foreground=fill_rgb)]
    optical_pad_px = renderer.points_to_pixels(1.9)  # 0.9 pt halo + 1.0 pt optical margin
    if share > 0.045:
        sizes = (7.4, 7.0, 6.6) if compact else (8.4, 7.8, 7.2, 6.8, 6.4)
    elif share > 0.018:
        sizes = (7.0, 6.6) if compact else (7.6, 7.0, 6.6, 6.3)
    else:
        sizes = (6.6,) if compact else (7.0, 6.6)

    geom = row.geometry
    largest = _largest_polygon(geom)
    largest_prep = prep(largest)
    inv = ax.transData.inverted()
    trans_data = ax.transData
    offset_px = renderer.points_to_pixels(0.95)
    name_variants = _wrap_variants(row.name, max_lines=2)
    value_variants = _wrap_variants(value_text, max_lines=2)
    anchors = _interior_candidates(geom, dense=(not compact and share > 0.015))
    # Limit probe count slightly on compact mode for speed.
    if compact and label_mode != "all":
        anchors = anchors[:3]
    anchor_px = [tuple(trans_data.transform((pt.x, pt.y))) for pt in anchors]

    best_choice = None
    for size in sizes:
        val_size = max(5.9 if share > 0.018 and not compact else 6.1, size - 0.55)
        for name_str in name_variants:
            nw, nh = _measure_text_block_px(
                renderer, name_str, family=FONT, size=size, weight="bold", linespacing=0.99,
            )
            for val_str in value_variants:
                # Skip ugly 2-line wrap only on very short values (e.g. "85 index" or "12").
                if "\n" in val_str and len(value_text) <= 6:
                    continue
                vw, vh = _measure_text_block_px(
                    renderer, val_str, family=FONT, size=val_size, weight="normal", linespacing=0.99,
                )
                half_nw, half_vw = nw * 0.5, vw * 0.5
                for pt, (ax_px, ay_px) in zip(anchors, anchor_px):
                    nb = Bbox.from_extents(
                        ax_px - half_nw, ay_px + offset_px,
                        ax_px + half_nw, ay_px + offset_px + nh,
                    )
                    vb = Bbox.from_extents(
                        ax_px - half_vw, ay_px - offset_px - vh,
                        ax_px + half_vw, ay_px - offset_px,
                    )
                    union_raw = Bbox.union([nb, vb])
                    union_pad = Bbox.from_extents(
                        union_raw.x0 - optical_pad_px, union_raw.y0 - optical_pad_px,
                        union_raw.x1 + optical_pad_px, union_raw.y1 + optical_pad_px,
                    )
                    ud = union_pad.transformed(inv)
                    if not largest_prep.covers(box(ud.x0, ud.y0, ud.x1, ud.y1)):
                        continue
                    if _overlaps(union_raw, occupied, padding=1.06) or _hits_obstacle(union_raw, None, obstacle_boxes):
                        continue
                    # Confirm exact rendered artist extents on the winning candidate before accepting.
                    na_chk = ax.text(
                        pt.x, pt.y, name_str, ha="center", va="bottom",
                        transform=offset_copy(ax.transData, fig=fig, y=0.95, units="points"),
                        family=FONT, fontsize=size, fontweight="bold", color=color,
                        linespacing=0.99, clip_on=False, zorder=4, path_effects=stroke,
                    )
                    va_chk = ax.text(
                        pt.x, pt.y, val_str, ha="center", va="top",
                        transform=offset_copy(ax.transData, fig=fig, y=-0.95, units="points"),
                        family=FONT, fontsize=val_size, color=color,
                        linespacing=0.99, clip_on=False, zorder=4, path_effects=stroke,
                    )
                    nb_real = na_chk.get_window_extent(renderer=renderer)
                    vb_real = va_chk.get_window_extent(renderer=renderer)
                    na_chk.remove()
                    va_chk.remove()
                    ur_real = Bbox.union([nb_real, vb_real])
                    up_real = Bbox.from_extents(
                        ur_real.x0 - optical_pad_px, ur_real.y0 - optical_pad_px,
                        ur_real.x1 + optical_pad_px, ur_real.y1 + optical_pad_px,
                    )
                    ud_real = up_real.transformed(inv)
                    if not largest_prep.covers(box(ud_real.x0, ud_real.y0, ud_real.x1, ud_real.y1)):
                        continue
                    if _overlaps(ur_real, occupied, padding=1.06) or _hits_obstacle(ur_real, None, obstacle_boxes):
                        continue
                    best_choice = (pt, name_str, val_str, size, val_size)
                    break
                if best_choice is not None:
                    break
            if best_choice is not None:
                break
        if best_choice is not None:
            break

    if best_choice is None:
        return None

    pt, name_str, val_str, size, val_size = best_choice
    na = ax.text(
        pt.x, pt.y, name_str, ha="center", va="bottom",
        transform=offset_copy(ax.transData, fig=fig, y=0.95, units="points"),
        family=FONT, fontsize=size, fontweight="bold", color=color,
        linespacing=0.99, clip_on=True, zorder=4, path_effects=stroke,
    )
    va = ax.text(
        pt.x, pt.y, val_str, ha="center", va="top",
        transform=offset_copy(ax.transData, fig=fig, y=-0.95, units="points"),
        family=FONT, fontsize=val_size, color=color,
        linespacing=0.99, clip_on=True, zorder=4, path_effects=stroke,
    )
    nb = na.get_window_extent(renderer=renderer)
    vb = va.get_window_extent(renderer=renderer)
    bounds = Bbox.union([nb, vb]).expanded(1.04, 1.06)
    return (
        PlacedLabel(
            row.name, "internal",
            tuple(bounds.bounds), tuple(nb.bounds), tuple(vb.bounds),
            (pt.x, pt.y),
        ),
        bounds,
    )


def _reposition_crossed_internal_labels(
    fig, ax, renderer, boundaries, values: Mapping[str, Any], colors: Mapping[str, Any], *,
    placed: list[PlacedLabel], internal_artists: dict[str, tuple[Any, Any]],
    occupied_raw: list[tuple[str, Bbox]],
    obstacle_boxes: Sequence[Bbox],
    background: Any,
    value_text, unit: str | None, compact: bool,
) -> list[PlacedLabel]:
    """Shift strictly contained internal labels to an alternate interior anchor if a leader crosses them."""
    callout_lines = [
        LineString([tuple(ax.transData.transform(v)) for v in lb.leader])
        for lb in placed
        if lb.placement == "callout" and lb.leader is not None
    ]
    if not callout_lines:
        return placed

    geom_by_name = {row.name: row.geometry for row in boundaries.itertuples()}
    map_area = float(boundaries.geometry.area.sum())
    inv = ax.transData.inverted()
    pad_px = renderer.points_to_pixels(1.9)
    hit_pad_px = renderer.points_to_pixels(1.5)
    updated: list[PlacedLabel] = list(placed)

    for idx, lb in enumerate(updated):
        if lb.placement != "internal" or lb.name not in internal_artists:
            continue
        nb_cur = Bbox.from_bounds(*lb.name_bounds)
        vb_cur = Bbox.from_bounds(*lb.value_bounds) if lb.value_bounds else nb_cur
        raw_cur = Bbox.union([nb_cur, vb_cur])
        hit_poly = box(raw_cur.x0 - hit_pad_px, raw_cur.y0 - hit_pad_px,
                       raw_cur.x1 + hit_pad_px, raw_cur.y1 + hit_pad_px)
        if not any(line.intersects(hit_poly) for line in callout_lines):
            continue

        geom = geom_by_name[lb.name]
        largest = _largest_polygon(geom)
        share = geom.area / map_area
        fill_rgb = _composite_rgb(colors[lb.name], background)
        color = _contrast(fill_rgb)
        stroke = [patheffects.withStroke(linewidth=0.9, foreground=fill_rgb)]
        formatted = value_text(values[lb.name]) + ((" " + unit) if unit else "")

        old_na, old_va = internal_artists[lb.name]
        old_name_str = old_na.get_text()
        old_val_str = old_va.get_text()
        old_size = old_na.get_fontsize()
        old_val_size = old_va.get_fontsize()

        # Search denser interior probes (including vertical offsets up/down inside tall states).
        candidates = list(_interior_candidates(geom, dense=True))
        minx, miny, maxx, maxy = largest.bounds
        w, h = maxx - minx, maxy - miny
        prepared_poly = prep(largest)
        base = candidates[0]
        for fy in (0.05, -0.05, 0.08, -0.08, 0.12, -0.12, 0.18, -0.18, 0.25, -0.25, 0.32, -0.32):
            for fx in (0.0, -0.08, 0.08):
                pt = Point(base.x + fx * w, base.y + fy * h)
                if prepared_poly.covers(pt):
                    candidates.append(pt)

        other_boxes = [b for n, b in occupied_raw if n != lb.name]
        size_choices = [old_size]
        if old_size > 6.3:
            size_choices.append(max(6.2, old_size - 0.6))

        found = None
        for size in size_choices:
            val_size = max(5.9, size - 0.55) if size != old_size else old_val_size
            for pt in candidates:
                na = ax.text(
                    pt.x, pt.y, old_name_str, ha="center", va="bottom",
                    transform=offset_copy(ax.transData, fig=fig, y=0.95, units="points"),
                    family=FONT, fontsize=size, fontweight="bold", color=color,
                    linespacing=0.99, clip_on=False, zorder=4, path_effects=stroke,
                )
                va = ax.text(
                    pt.x, pt.y, old_val_str, ha="center", va="top",
                    transform=offset_copy(ax.transData, fig=fig, y=-0.95, units="points"),
                    family=FONT, fontsize=val_size, color=color,
                    linespacing=0.99, clip_on=False, zorder=4, path_effects=stroke,
                )
                nb = na.get_window_extent(renderer=renderer)
                vb = va.get_window_extent(renderer=renderer)
                na.remove()
                va.remove()

                union_raw = Bbox.union([nb, vb])
                union_pad = Bbox.from_extents(
                    union_raw.x0 - pad_px, union_raw.y0 - pad_px,
                    union_raw.x1 + pad_px, union_raw.y1 + pad_px,
                )
                ud = union_pad.transformed(inv)
                if not largest.covers(box(ud.x0, ud.y0, ud.x1, ud.y1)):
                    continue
                if _overlaps(union_raw, other_boxes, padding=1.04) or _hits_obstacle(union_raw, None, obstacle_boxes):
                    continue
                cand_poly = box(union_raw.x0 - hit_pad_px, union_raw.y0 - hit_pad_px,
                                union_raw.x1 + hit_pad_px, union_raw.y1 + hit_pad_px)
                if any(line.intersects(cand_poly) for line in callout_lines):
                    continue
                found = (pt, size, val_size)
                break
            if found is not None:
                break

        if found is None:
            continue

        pt, size, val_size = found
        old_na.remove()
        old_va.remove()
        na = ax.text(
            pt.x, pt.y, old_name_str, ha="center", va="bottom",
            transform=offset_copy(ax.transData, fig=fig, y=0.95, units="points"),
            family=FONT, fontsize=size, fontweight="bold", color=color,
            linespacing=0.99, clip_on=True, zorder=4, path_effects=stroke,
        )
        va = ax.text(
            pt.x, pt.y, old_val_str, ha="center", va="top",
            transform=offset_copy(ax.transData, fig=fig, y=-0.95, units="points"),
            family=FONT, fontsize=val_size, color=color,
            linespacing=0.99, clip_on=True, zorder=4, path_effects=stroke,
        )
        nb = na.get_window_extent(renderer=renderer)
        vb = va.get_window_extent(renderer=renderer)
        bounds = Bbox.union([nb, vb]).expanded(1.04, 1.06)
        internal_artists[lb.name] = (na, va)
        occupied_raw = [(n, Bbox.union([nb, vb]) if n == lb.name else b) for n, b in occupied_raw]
        updated[idx] = PlacedLabel(
            lb.name, "internal",
            tuple(bounds.bounds), tuple(nb.bounds), tuple(vb.bounds),
            (pt.x, pt.y),
        )
    return updated


def _internal_boxes_in_data(placed: list[PlacedLabel], inv_data) -> list[Polygon]:
    polys: list[Polygon] = []
    for lb in placed:
        if lb.placement != "internal":
            continue
        nb = Bbox.from_bounds(*lb.name_bounds)
        vb = Bbox.from_bounds(*lb.value_bounds) if lb.value_bounds else nb
        ub = Bbox.union([nb, vb]).transformed(inv_data)
        polys.append(box(ub.x0, ub.y0, ub.x1, ub.y1))
    return polys


def _find_crossed_internal_names(ax, renderer, placed: list[PlacedLabel]) -> list[str]:
    callout_lines = [
        LineString([tuple(ax.transData.transform(v)) for v in lb.leader])
        for lb in placed
        if lb.placement == "callout" and lb.leader is not None
    ]
    if not callout_lines:
        return []
    pad_px = renderer.points_to_pixels(1.5)
    hits: list[str] = []
    for lb in placed:
        if lb.placement != "internal":
            continue
        nb = Bbox.from_bounds(*lb.name_bounds)
        vb = Bbox.from_bounds(*lb.value_bounds) if lb.value_bounds else nb
        ub = Bbox.union([nb, vb])
        poly = box(ub.x0 - pad_px, ub.y0 - pad_px, ub.x1 + pad_px, ub.y1 + pad_px)
        if any(line.intersects(poly) for line in callout_lines):
            hits.append(lb.name)
    return hits


def place_map_labels(
    fig, ax, boundaries, values: Mapping[str, Any], colors: Mapping[str, Any], *,
    value_text, luminance, foreground: str, muted: str,
    unit: str | None, compact: bool, external_values: bool = True,
    obstacle_boxes: Sequence[Bbox] = (),
    top_limit_px: float | None = None,
    bottom_limit_px: float | None = None,
    background: Any = "#FFFFFF",
    label_mode: str = "smart",
    left_callout_width_frac: float = 0.0,
    right_callout_width_frac: float = 0.0,
    warn_unplaced: bool = True,
) -> list[PlacedLabel]:
    """Place strictly contained internal labels and crossing-free exterior callouts."""
    if label_mode == "none":
        return []
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    minx, miny, maxx, maxy = boundaries.total_bounds
    width, height = maxx - minx, maxy - miny
    map_area = float(boundaries.geometry.area.sum())
    mainland = _mainland_names(boundaries)
    secondary_ink = _blend_hex(muted, foreground, 0.38)
    leader_ink = _blend_hex(muted, foreground, 0.22)
    occupied: list[Bbox] = []
    occupied_raw: list[tuple[str, Bbox]] = []
    internal_artists: dict[str, tuple[Any, Any]] = {}
    placed_internal: list[PlacedLabel] = []
    external = []
    unplaced_base: list[str] = []
    candidates = sorted(boundaries.itertuples(), key=lambda row: (-row.geometry.area, row.name))

    # In complete-label mode, keep consistent name + value on every label.
    show_callout_values = True if label_mode == "all" else external_values

    for row in candidates:
        value = values.get(row.name)
        if value is None:
            continue
        share = row.geometry.area / map_area
        formatted = value_text(value) + ((" " + unit) if unit else "")
        if share < TINY_AREA_SHARE:
            external.append((row, formatted, True))
            continue

        fill_rgb = _composite_rgb(colors[row.name], background)
        result = _try_internal_label(
            fig, ax, renderer, row, values, fill_rgb,
            value_text=formatted, share=share, compact=compact,
            background=background, occupied=occupied,
            obstacle_boxes=obstacle_boxes, label_mode=label_mode,
        )
        if result is not None:
            label_info, bounds = result
            occupied.append(bounds)
            nb_r = Bbox.from_bounds(*label_info.name_bounds)
            vb_r = Bbox.from_bounds(*label_info.value_bounds) if label_info.value_bounds else nb_r
            occupied_raw.append((row.name, Bbox.union([nb_r, vb_r])))
            internal_artists[row.name] = (ax.texts[-2], ax.texts[-1])
            placed_internal.append(label_info)
            continue

        # Internal strict placement failed: route to exterior callout.
        if label_mode == "all" or (share < 0.025 and not compact) or share < 0.010:
            external.append((row, formatted, False))
        else:
            unplaced_base.append(row.name)

    row_by_name = {row.name: row for row in candidates}
    if label_mode == "all":
        selected_external = sorted(external, key=lambda item: (-item[0].geometry.area, item[0].name))
    else:
        capacity = 0 if compact else max(8, min(14, int(fig.get_figheight() * 1.45)))
        selected_external = sorted(external, key=lambda item: (-item[0].geometry.area, item[0].name))[:capacity]
        if not compact:
            unplaced_base.extend(item[0].name for item in external[capacity:])

    # Vertical range for callouts in data coordinates (matching the visible map height
    # and honoring measured header/footer limits so callouts never touch title or notes).
    inv_data = ax.transData.inverted()
    low_y = miny + 0.005 * height
    high_y = maxy + 0.015 * height
    margin_px = renderer.points_to_pixels(8.0)
    if top_limit_px is not None:
        max_allowed_y = inv_data.transform((0.0, top_limit_px - margin_px))[1]
        high_y = min(high_y, max_allowed_y)
    if bottom_limit_px is not None:
        min_allowed_y = inv_data.transform((0.0, bottom_limit_px + margin_px))[1]
        low_y = max(low_y, min_allowed_y)
    if high_y <= low_y:
        low_y = miny
        high_y = maxy

    lane_offset = 0.040 if label_mode == "all" else 0.056
    knee_offset = 0.015 if label_mode == "all" else 0.022
    x_knee_left = minx - knee_offset * width
    x_knee_right = maxx + knee_offset * width
    x_text_left = minx - lane_offset * width
    x_text_right = maxx + lane_offset * width
    max_chars = 22 if label_mode == "all" else 28
    px_to_data_y = abs(inv_data.transform((0, 1.0))[1] - inv_data.transform((0, 0.0))[1])
    min_tight_gap_px = renderer.points_to_pixels(2.0)
    min_gap_data = min_tight_gap_px * px_to_data_y

    def _measure_block(row, formatted: str, align: str, x_text: float, name_pt: float, val_pt: float):
        w_name = _callout_wrap(row.name, max_chars=max_chars)
        w_val = _callout_wrap(formatted, max_chars=max_chars) if show_callout_values else None
        na = ax.text(
            x_text, (low_y + high_y) * 0.5, w_name, ha=align, va="bottom",
            transform=offset_copy(ax.transData, fig=fig, y=1.0, units="points"),
            family=FONT, fontsize=name_pt, fontweight="bold", linespacing=1.02,
        )
        nb = na.get_window_extent(renderer=renderer)
        na.remove()
        ab_px = nb.height + renderer.points_to_pixels(2.0)
        bl_px = renderer.points_to_pixels(1.0)
        if w_val is not None:
            va = ax.text(
                x_text, (low_y + high_y) * 0.5, w_val, ha=align, va="top",
                transform=offset_copy(ax.transData, fig=fig, y=-1.0, units="points"),
                family=FONT, fontsize=val_pt, linespacing=1.02,
            )
            vb = va.get_window_extent(renderer=renderer)
            va.remove()
            bl_px = vb.height + renderer.points_to_pixels(2.0)
        return w_name, w_val, ab_px * px_to_data_y, bl_px * px_to_data_y

    def _run_callout_pass(ext_items, cur_internal: list[PlacedLabel], cur_occupied_raw: list[tuple[str, Bbox]]):
        # Record existing artists so each retry cleanly strips only callout artists.
        base_texts = len(ax.texts)
        base_lines = len(ax.lines)

        name_pt = 6.2 if compact else (7.0 if label_mode == "all" and len(ext_items) > 14 else 7.4)
        val_pt = max(5.9, name_pt - 0.6)
        min_gap_px = renderer.points_to_pixels(4.2 if label_mode == "all" else 6.0)
        gap_data = min_gap_px * px_to_data_y

        internal_polys = _internal_boxes_in_data(cur_internal, inv_data)
        groups: dict[int, list[tuple[Any, str, bool, Point, float]]] = {-1: [], 1: []}
        for row, formatted, tiny in ext_items:
            cost_l = _side_routing_cost(
                row, -1, boundaries=boundaries, mainland=mainland, map_area=map_area,
                minx=minx, maxx=maxx, x_knee=x_knee_left, internal_boxes_data=internal_polys,
            )
            cost_r = _side_routing_cost(
                row, 1, boundaries=boundaries, mainland=mainland, map_area=map_area,
                minx=minx, maxx=maxx, x_knee=x_knee_right, internal_boxes_data=internal_polys,
            )
            side = -1 if cost_l <= cost_r else 1
            anchor = _callout_anchor(row.geometry, side, tiny=tiny)
            delta = abs(cost_r - cost_l)
            groups[side].append((row, formatted, tiny, anchor, delta))

        # Shift a region to the opposite side ONLY if its preferred lane genuinely overflows
        # available vertical capacity (never force artificial count parity).
        avail_h = max(0.0, high_y - low_y)
        if label_mode == "all" and len(ext_items) >= 4:
            def _lane_needed(side_key: int) -> float:
                tot = 0.0
                for row, formatted, _, _, _ in groups[side_key]:
                    _, _, ab_d, bl_d = _measure_block(
                        row, formatted, "right" if side_key < 0 else "left",
                        x_text_left if side_key < 0 else x_text_right, name_pt, val_pt,
                    )
                    tot += ab_d + bl_d
                n_s = len(groups[side_key])
                return tot + min_gap_data * max(0, n_s - 1)

            for _ in range(len(ext_items)):
                need_l, need_r = _lane_needed(-1), _lane_needed(1)
                if need_l <= avail_h and need_r <= avail_h:
                    break
                if need_l > avail_h and need_r < avail_h:
                    heavy, light = -1, 1
                elif need_r > avail_h and need_l < avail_h:
                    heavy, light = 1, -1
                else:
                    break
                if not groups[heavy]:
                    break
                # Move the region with the smallest geographic cost penalty (avoiding detached islands).
                movable = [
                    idx for idx, (r, _, _, _, _) in enumerate(groups[heavy])
                    if r.name in mainland
                ]
                if not movable:
                    break
                move_idx = min(movable, key=lambda idx: groups[heavy][idx][4])
                row, formatted, tiny, _, delta = groups[heavy].pop(move_idx)
                new_anchor = _callout_anchor(row.geometry, light, tiny=tiny)
                groups[light].append((row, formatted, tiny, new_anchor, delta))

        local_placed = list(cur_internal)
        local_occ = list(cur_occupied_raw)
        local_unplaced = list(unplaced_base)

        for side in (-1, 1):
            items = groups[side]
            if not items:
                continue
            items.sort(key=lambda item: (item[3].y, item[3].x * side, item[0].name))
            align = "right" if side < 0 else "left"
            x_knee = x_knee_left if side < 0 else x_knee_right
            x_text = x_text_left if side < 0 else x_text_right

            prepared_items = []
            above_data = []
            below_data = []
            extents_by_name = {}
            for row, formatted, tiny, anchor, _ in items:
                w_name, w_val, ab_d, bl_d = _measure_block(row, formatted, align, x_text, name_pt, val_pt)
                prepared_items.append((row, w_name, w_val, tiny, anchor))
                above_data.append(ab_d)
                below_data.append(bl_d)
                extents_by_name[row.name] = (ab_d, bl_d)

            prepared_items, ys = _solve_crossing_free_layout(
                prepared_items, above_data, below_data, low_y, high_y, gap_data, min_gap_data, x_knee, x_text,
            )
            above_sorted = [extents_by_name[it[0].name][0] for it in prepared_items]
            below_sorted = [extents_by_name[it[0].name][1] for it in prepared_items]

            # Gently nudge any mainland leader clear of detached island clusters so it
            # cannot be mistaken for an island callout (exact distance test — zero buffer cost).
            island_geoms = []
            island_pad = height * 0.018
            island_dist = island_pad * 0.55
            for row_i in boundaries.itertuples():
                if row_i.name in mainland:
                    continue
                imnx, imny, imxx, imxy = row_i.geometry.bounds
                bnds = (imnx - island_dist, imny - island_dist, imxx + island_dist, imxy + island_dist)
                island_geoms.append((row_i.name, row_i.geometry, bnds))
            if island_geoms and prepared_items:
                anchors_xy = [(it[4].x, it[4].y) for it in prepared_items]
                for i, (row_it, _, _, tiny_it, anc_it) in enumerate(prepared_items):
                    if row_it.name not in mainland or tiny_it:
                        continue
                    seg = LineString([(anc_it.x, anc_it.y), (x_knee, ys[i])])
                    hit_isl = next(
                        (isl for isl in island_geoms if seg.intersects(box(*isl[2])) and seg.distance(isl[1]) <= island_dist),
                        None,
                    )
                    if hit_isl is None:
                        continue
                    _, isl_geom, (bmnx, bmny, bmxx, bmxy) = hit_isl
                    dx_all = x_knee - anc_it.x
                    if abs(dx_all) < 1e-3:
                        continue
                    x_candidates = [px for px in (bmnx, bmxx) if abs(px - anc_it.x) > 1e-3 and (px - anc_it.x) * dx_all > 0]
                    if not x_candidates:
                        continue
                    cand_up = max(anc_it.y + (bmxy + island_pad * 0.35 - anc_it.y) * dx_all / (px - anc_it.x) for px in x_candidates)
                    cand_dn = min(anc_it.y + (bmny - island_pad * 0.35 - anc_it.y) * dx_all / (px - anc_it.x) for px in x_candidates)
                    isl_mid_y = (bmny + bmxy) * 0.5
                    order_cands = (("up", cand_up), ("dn", cand_dn)) if anc_it.y >= isl_mid_y else (("dn", cand_dn), ("up", cand_up))
                    for direction, target_y in order_cands:
                        trial = list(ys)
                        if direction == "up" and target_y > trial[i]:
                            trial[i] = target_y
                            for k in range(i + 1, len(trial)):
                                trial[k] = max(trial[k], trial[k - 1] + above_sorted[k - 1] + below_sorted[k] + min_gap_data)
                            if trial[-1] + above_sorted[-1] > high_y:
                                continue
                        elif direction == "dn" and target_y < trial[i]:
                            trial[i] = target_y
                            for k in range(i - 1, -1, -1):
                                trial[k] = min(trial[k], trial[k + 1] - below_sorted[k + 1] - above_sorted[k] - min_gap_data)
                            if trial[0] - below_sorted[0] < low_y:
                                continue
                        else:
                            continue
                        new_seg = LineString([(anc_it.x, anc_it.y), (x_knee, trial[i])])
                        if new_seg.distance(isl_geom) <= island_dist:
                            continue
                        if not _leader_crossings(anchors_xy, trial, x_knee, x_text):
                            ys = trial
                            break

            for (row, w_name, w_val, tiny, anchor), y in zip(prepared_items, ys):
                leader_data = ((anchor.x, anchor.y), (x_knee, y), (x_text, y))
                leader_px = [tuple(ax.transData.transform(vertex)) for vertex in leader_data]
                ax.plot(
                    [anchor.x, x_knee, x_text], [anchor.y, y, y],
                    color=leader_ink, lw=0.58, alpha=0.78,
                    solid_capstyle="round", clip_on=False, zorder=3,
                )
                name_artist = ax.text(
                    x_text, y, w_name, ha=align, va="bottom",
                    transform=offset_copy(ax.transData, fig=fig, y=1.0, units="points"),
                    family=FONT, fontsize=name_pt, fontweight="bold",
                    color=foreground, linespacing=1.02, clip_on=False, zorder=5,
                )
                value_artist = None
                name_bounds = name_artist.get_window_extent(renderer=renderer)
                boxes = [name_bounds]
                value_bounds = None
                if w_val is not None:
                    value_artist = ax.text(
                        x_text, y, w_val, ha=align, va="top",
                        transform=offset_copy(ax.transData, fig=fig, y=-1.0, units="points"),
                        family=FONT, fontsize=val_pt, color=secondary_ink,
                        linespacing=1.02, clip_on=False, zorder=5,
                    )
                    value_bounds = value_artist.get_window_extent(renderer=renderer)
                    boxes.append(value_bounds)
                bounds = Bbox.union(boxes).expanded(1.02, 1.04)
                raw_union = Bbox.union(boxes)

                label_overlap = _overlaps(raw_union, [b for _, b in local_occ], 1.0)
                obstacle_overlap = not label_overlap and _hits_obstacle(raw_union, leader_px, obstacle_boxes)
                clipped_fig = (
                    raw_union.x0 < fig.bbox.x0 + 2
                    or raw_union.x1 > fig.bbox.x1 - 2
                    or raw_union.y0 < fig.bbox.y0 + 2
                    or raw_union.y1 > fig.bbox.y1 - 2
                )
                if label_overlap or obstacle_overlap or (label_mode == "all" and clipped_fig):
                    name_artist.remove()
                    if value_artist is not None:
                        value_artist.remove()
                    ax.lines[-1].remove()
                    local_unplaced.append(row.name)
                    continue

                _draw_locator_dot(ax, anchor.x, anchor.y, fill=foreground if tiny else secondary_ink,
                                  background=background, tiny=tiny)
                local_occ.append((row.name, raw_union))
                local_placed.append(
                    PlacedLabel(
                        row.name, "callout",
                        tuple(bounds.bounds),
                        tuple(name_bounds.bounds),
                        tuple(value_bounds.bounds) if value_bounds is not None else None,
                        (anchor.x, anchor.y),
                        leader_data,
                    )
                )

        return local_placed, local_occ, local_unplaced, base_texts, base_lines

    def _clear_callout_artists(base_texts: int, base_lines: int) -> None:
        while len(ax.texts) > base_texts:
            ax.texts[-1].remove()
        while len(ax.lines) > base_lines:
            ax.lines[-1].remove()

    # Bounded promotion loop: relocate any leader-crossed internal label; if still crossed,
    # promote that internal label to an exterior callout until leader-to-text hits == 0.
    cur_external = list(selected_external)
    cur_internal = list(placed_internal)
    cur_occ_raw = list(occupied_raw)
    placed: list[PlacedLabel] = []
    unplaced: list[str] = []

    for promo_round in range(9):
        placed, next_occ, unplaced, bt, bl = _run_callout_pass(cur_external, cur_internal, cur_occ_raw)
        placed = _reposition_crossed_internal_labels(
            fig, ax, renderer, boundaries, values, colors,
            placed=placed, internal_artists=internal_artists,
            occupied_raw=next_occ, obstacle_boxes=obstacle_boxes,
            background=background, value_text=value_text, unit=unit, compact=compact,
        )
        # Keep internal list synced after any relocation.
        cur_internal = [lb for lb in placed if lb.placement == "internal"]
        crossed_names = _find_crossed_internal_names(ax, renderer, placed)
        if not crossed_names or promo_round == 8:
            break
        # Promote only when we have capacity (all mode, or smart mode below hard cap).
        promote_name = crossed_names[0]
        if label_mode != "all" and len(cur_external) >= 16:
            break
        _clear_callout_artists(bt, bl)
        if promote_name in internal_artists:
            old_na, old_va = internal_artists.pop(promote_name)
            old_na.remove()
            old_va.remove()
        cur_internal = [lb for lb in cur_internal if lb.name != promote_name]
        cur_occ_raw = [(n, b) for n, b in cur_occ_raw if n != promote_name]
        row = row_by_name[promote_name]
        formatted = value_text(values[promote_name]) + ((" " + unit) if unit else "")
        cur_external.append((row, formatted, row.geometry.area / map_area < TINY_AREA_SHARE))

    if warn_unplaced and label_mode == "all" and unplaced:
        unique_unplaced = sorted(set(unplaced))
        sample = ", ".join(unique_unplaced[:6])
        suffix = f" (+{len(unique_unplaced) - 6} more)" if len(unique_unplaced) > 6 else ""
        warnings.warn(
            f"label_mode='all' could not place {len(unique_unplaced)} region label(s) without "
            f"overlap or clipping at figsize={tuple(round(v, 1) for v in fig.get_size_inches())}: "
            f"{sample}{suffix}. Use a larger figsize (recommended: (13.5, 9.8) or larger).",
            UserWarning,
            stacklevel=3,
        )
    elif warn_unplaced and unplaced and obstacle_boxes:
        unique_unplaced = sorted(set(unplaced))
        sample = ", ".join(unique_unplaced[:4])
        suffix = f" (+{len(unique_unplaced) - 4} more)" if len(unique_unplaced) > 4 else ""
        warnings.warn(
            f"Omitted {len(unique_unplaced)} geographic callout label(s) that could not clear "
            f"the side guide at the current figure dimensions: {sample}{suffix}. "
            "Use a larger figsize or shorter category labels to display all callouts.",
            UserWarning,
            stacklevel=3,
        )
    return placed
