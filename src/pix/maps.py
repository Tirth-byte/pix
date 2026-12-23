"""Public India-first geographic visualization API."""

from __future__ import annotations

from collections.abc import Mapping
import colorsys
import math
from pathlib import Path
import numbers
import warnings

from matplotlib import colors as mcolors
import pandas as pd

from .chart import Chart
from .geo_data import canonical_name, load_india_adm1
from .geo_render import MISSING_DARK, MISSING_LIGHT, render_map
from .progress import progress_scope
from .themes import EDITORIAL, MIDNIGHT, Theme, get_theme


_EDITORIAL_OVERFLOW = ("#8E8C3B", "#8C583A", "#6E425F", "#3D73A8")
_MIDNIGHT_OVERFLOW = ("#A8D86A", "#B97D52", "#9E5280", "#4A6DB8")


def _canonical_hex(color: object, *, index: int | None = None) -> str:
    if isinstance(color, bool):
        label = f" at index {index}" if index is not None else ""
        raise ValueError(f"Invalid palette color{label}: {color!r}.")
    try:
        rgb = mcolors.to_rgb(color)
    except (TypeError, ValueError) as exc:
        label = f" at index {index}" if index is not None else ""
        raise ValueError(f"Invalid palette color{label}: {color!r}.") from exc
    if not all(math.isfinite(channel) and 0.0 <= channel <= 1.0 for channel in rgb):
        label = f" at index {index}" if index is not None else ""
        raise ValueError(f"Invalid palette color{label}: {color!r}.")
    return mcolors.to_hex(rgb, keep_alpha=False).upper()


def _srgb_to_linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _relative_luminance(hex_color: str) -> float:
    r, g, b = (_srgb_to_linear(c) for c in mcolors.to_rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hex_to_lab(hex_color: str) -> tuple[float, float, float]:
    r, g, b = (_srgb_to_linear(c) for c in mcolors.to_rgb(hex_color))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def transfer(value: float) -> float:
        return value ** (1.0 / 3.0) if value > 0.008856 else 7.787 * value + 16.0 / 116.0

    fx, fy, fz = transfer(x), transfer(y), transfer(z)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def _lab_distance(left: tuple[float, float, float], right: tuple[float, float, float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right)))


def _normalize_custom_palette(palette: object) -> list[str]:
    entries = list(palette)  # type: ignore[arg-type]
    if not entries:
        raise ValueError("Custom theme palette must not be empty.")
    unique: list[str] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        hex_color = _canonical_hex(entry, index=index)
        if hex_color not in seen:
            seen.add(hex_color)
            unique.append(hex_color)
    return unique


def _generate_overflow_colors(
    count: int,
    *,
    existing_hex: list[str],
    background_hex: str,
    missing_hex: str,
    dark_theme: bool,
) -> list[str]:
    if count <= 0:
        return []
    lightness_steps = (0.50, 0.60, 0.70, 0.78) if dark_theme else (0.30, 0.40, 0.50, 0.60)
    saturation_steps = (0.45, 0.65, 0.85) if dark_theme else (0.28, 0.45, 0.62)
    excluded = {c.upper() for c in existing_hex} | {background_hex, missing_hex}
    candidates: list[tuple[str, tuple[float, float, float]]] = []
    candidate_seen: set[str] = set()
    for hue_step in range(36):
        hue = hue_step / 36.0
        for lightness in lightness_steps:
            for saturation in saturation_steps:
                rgb = colorsys.hls_to_rgb(hue, lightness, saturation)
                hex_color = mcolors.to_hex(rgb, keep_alpha=False).upper()
                if hex_color in excluded or hex_color in candidate_seen:
                    continue
                candidate_seen.add(hex_color)
                candidates.append((hex_color, _hex_to_lab(hex_color)))

    avoid_labs = [_hex_to_lab(background_hex), _hex_to_lab(missing_hex)]
    avoid_labs.extend(_hex_to_lab(color) for color in existing_hex)
    selected: list[str] = []
    selected_indices: set[int] = set()
    for _ in range(count):
        best_index = -1
        best_score = -1.0
        for index, (_, cand_lab) in enumerate(candidates):
            if index in selected_indices:
                continue
            distance = min(_lab_distance(cand_lab, other) for other in avoid_labs)
            if distance > best_score:
                best_score = distance
                best_index = index
        if best_index < 0:
            raise RuntimeError("Exhausted deterministic overflow color candidates.")
        selected_indices.add(best_index)
        hex_color, cand_lab = candidates[best_index]
        selected.append(hex_color)
        avoid_labs.append(cand_lab)
    return selected


def _assign_category_colors(categories: list[str], theme: Theme) -> dict[str, str]:
    background_hex = _canonical_hex(theme.background)
    missing_hex = MISSING_DARK if theme.name == "midnight" else MISSING_LIGHT
    is_editorial = theme is EDITORIAL
    is_midnight = theme is MIDNIGHT
    if is_editorial or is_midnight:
        base = list(theme.palette)
        curated = list(_EDITORIAL_OVERFLOW if is_editorial else _MIDNIGHT_OVERFLOW)
        available = base + curated
        overflow_needed = len(categories) - len(available)
        if overflow_needed > 0:
            warnings.warn(
                f"Categorical map has {len(categories)} categories, exceeding the "
                f"{len(available)} curated colors for the {theme.name!r} theme; "
                "generating deterministic overflow colors. Color alone may not "
                "reliably distinguish all categories.",
                UserWarning,
                stacklevel=3,
            )
            generated = _generate_overflow_colors(
                overflow_needed,
                existing_hex=available,
                background_hex=background_hex,
                missing_hex=missing_hex,
                dark_theme=is_midnight,
            )
            colors = available + generated
        else:
            colors = available[:len(categories)]
        return dict(zip(categories, colors))

    base = _normalize_custom_palette(theme.palette)
    overflow_needed = len(categories) - len(base)
    if overflow_needed > 0:
        warnings.warn(
            f"Categorical map has {len(categories)} categories, exceeding the "
            f"{len(base)} unique colors in the custom theme palette; "
            "generating deterministic overflow colors. Color alone may not "
            "reliably distinguish all categories.",
            UserWarning,
            stacklevel=3,
        )
        generated = _generate_overflow_colors(
            overflow_needed,
            existing_hex=base,
            background_hex=background_hex,
            missing_hex=missing_hex,
            dark_theme=_relative_luminance(background_hex) < 0.25,
        )
        colors = base + generated
    else:
        colors = base[:len(categories)]
    return dict(zip(categories, colors))


class MapChart(Chart):
    """A rendered Pix geographic chart with inspectable normalized data."""
    def __init__(self, figure, *, data, boundaries, kind, norm, category_colors, layout):
        super().__init__(figure)
        self.data = data
        self.boundaries = boundaries
        self.kind = kind
        self.norm = norm
        self.category_colors = category_colors
        self.layout = layout


def _records(data, name: str, value: str):
    if isinstance(data, Mapping):
        return list(data.items())
    if isinstance(data, (str, Path)):
        data = pd.read_csv(data)
    if isinstance(data, pd.DataFrame):
        missing = [column for column in (name, value) if column not in data.columns]
        if missing:
            raise ValueError(f"Missing DataFrame column(s): {', '.join(missing)}.")
        return list(data[[name, value]].itertuples(index=False, name=None))
    raise TypeError("data must be a mapping, pandas DataFrame, or CSV path.")


def _missing(value) -> bool:
    try:
        return value is None or bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def map(data, *, region: str = "india", name: str = "state", value: str = "value", kind: str | None = None,
        theme: str | Theme = "editorial", title: str | None = None,
        subtitle: str | None = None, source: str | None = None, unit: str | None = None,
        figsize: tuple[float, float] = (9.5, 9.5), cmap: str = "YlGnBu",
        vmin: float | None = None, vmax: float | None = None, center: float | None = None,
        show_labels: bool = True, label_mode: str = "smart", unknown: str = "error",
        progress: bool | str = "auto") -> MapChart:
    """Create an offline India state/UT choropleth.

    ``data`` may be a mapping, DataFrame, or CSV path. Region names are
    case/punctuation insensitive and common historical aliases are supported.
    Use ``label_mode="smart"`` (default) for selective readable labels,
    ``label_mode="all"`` to label all supplied regions (with an actionable
    warning if the figure is too small), or ``label_mode="none"`` to hide labels.
    """
    if str(region).casefold() != "india":
        raise ValueError("Only region='india' is currently supported.")
    if label_mode not in {"smart", "all", "none"}:
        raise ValueError("label_mode must be 'smart', 'all', or 'none'.")
    effective_label_mode = "none" if not show_labels else label_mode
    if unknown not in {"error", "warn"}:
        raise ValueError("unknown must be 'error' or 'warn'.")
    normalized = {}
    unknown_names = []
    for raw_name, raw_value in _records(data, name, value):
        region = canonical_name(raw_name)
        if region is None:
            unknown_names.append(str(raw_name))
            continue
        if region in normalized:
            raise ValueError(f"Duplicate region after normalization: {region!r}.")
        normalized[region] = None if _missing(raw_value) else raw_value
    if unknown_names:
        message = "Unknown India state/UT name(s): " + ", ".join(sorted(unknown_names))
        if unknown == "error":
            raise ValueError(message)
        warnings.warn(message, UserWarning, stacklevel=2)

    with progress_scope("Rendered India map", progress=progress) as status:
        status.stage("Validating map data")
        nonmissing = [v for v in normalized.values() if v is not None]
        if any(isinstance(v, bool) or type(v).__name__ == "bool_" for v in nonmissing):
            raise TypeError("Map values must not be boolean.")
        if kind is None:
            kind = "numeric" if nonmissing and all(isinstance(v, numbers.Real) for v in nonmissing) else "categorical"
        if kind not in {"numeric", "categorical"}:
            raise ValueError("kind must be 'numeric' or 'categorical'.")
        resolved_theme = get_theme(theme)
        if kind == "numeric":
            bad = [v for v in nonmissing if not isinstance(v, numbers.Real) or isinstance(v, bool) or not math.isfinite(float(v))]
            if bad:
                raise ValueError("Numeric map values must all be finite real numbers.")
            normalized = {k: (None if v is None else float(v)) for k, v in normalized.items()}
            category_colors = {}
        else:
            if any(not isinstance(v, (str, int, float)) for v in nonmissing):
                raise ValueError("Categorical values must be strings or scalar labels.")
            categories = sorted({str(v) for v in nonmissing}, key=lambda s: s.casefold())
            category_colors = _assign_category_colors(categories, resolved_theme)
            normalized = {k: (None if v is None else str(v)) for k, v in normalized.items()}

        status.stage("Loading India boundaries")
        boundaries = load_india_adm1()
        status.stage("Rendering map and placing labels")
        figure, norm, layout = render_map(boundaries, normalized, kind=kind, theme=resolved_theme,
                                  title=title, subtitle=subtitle, source=source, unit=unit,
                                  figsize=figsize, cmap=cmap, vmin=vmin, vmax=vmax,
                                  center=center, category_colors=category_colors,
                                  show_labels=show_labels, label_mode=effective_label_mode)
        return MapChart(figure, data=normalized, boundaries=boundaries, kind=kind,
                        norm=norm, category_colors=category_colors, layout=layout)

