"""Public hierarchy API for treemap and sunburst charts."""

from __future__ import annotations

from typing import Any, Callable, Hashable, Iterable

from matplotlib.figure import Figure

from .chart import Chart
from .hierarchy_layout import HierarchyTree, SunburstLayout, TreemapLayout, build_hierarchy, sunburst_layout, treemap_layout
from .hierarchy_render import render_sunburst, render_treemap
from .progress import progress_scope
from .themes import Theme, get_hierarchy_theme, get_theme


def _default_formatter(value: float) -> str:
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2g}B"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2g}M"
    if abs(value) >= 10_000:
        return f"{value / 1_000:.3g}k"
    return f"{value:,.4g}"


class HierarchyChart(Chart):
    """A rendered hierarchy chart with its validated tree and layout."""

    def __init__(self, figure: Figure, tree: HierarchyTree, layout: TreemapLayout | SunburstLayout, chart_type: str):
        super().__init__(figure)
        self.tree = tree
        self.layout = layout
        self.type = chart_type


def _extract_dataframe(data: Any, id_column: str, parent_column: str, label_column: str, value_column: str):
    if not hasattr(data, "columns") or not hasattr(data, "__getitem__"):
        raise TypeError("data must be a pandas-like DataFrame with named columns.")
    columns = (id_column, parent_column, label_column, value_column)
    missing = [column for column in columns if column not in data.columns]
    if missing:
        raise ValueError("DataFrame is missing columns: " + ", ".join(map(str, missing)))
    return tuple(list(data[column]) for column in columns)


def hierarchy(
    data: Any = None,
    *,
    labels: Iterable[object] | None = None,
    parents: Iterable[Hashable | None] | None = None,
    values: Iterable[float] | None = None,
    ids: Iterable[Hashable] | None = None,
    id: str = "id",
    parent: str = "parent",
    label: str = "label",
    value: str = "value",
    type: str = "treemap",
    value_mode: str = "leaf",
    title: str | None = None,
    subtitle: str | None = None,
    theme: str | Theme = "editorial",
    value_format: Callable[[float], str] | str | None = None,
    show_values: bool = True,
    padding: float = 0.006,
    start_angle: float = 90,
    direction: str = "clockwise",
    inner_radius: float = 0.22,
    exterior_labels: bool = False,
    center_text: str | None = None,
    label_mode: str = "smart",
    detail: str | None = None,
    legend: bool | str = "auto",
    presentation: str = "classic",
    summary: bool | str = "auto",
    show_percentages: bool | None = None,
    source: str | None = None,
    footer: str | None = None,
    figsize: tuple[float, float] | None = None,
    progress: bool | str = "auto",
) -> HierarchyChart:
    """Create a treemap or sunburst from parent-child data.

    In ``value_mode='leaf'`` (the default), leaf values are aggregated and
    internal input values must be zero. In ``value_mode='total'``, every
    internal value is an explicit total and must equal its children's sum.
    When ``ids`` are omitted, labels become IDs and therefore must be unique.
    ``minimal``, ``editorial``, and ``detailed`` presentations share exact
    overlay geometry and differ only in their default label budgets. Set
    ``summary=True`` for optional supporting category statistics. ``classic``
    and the legacy ``story`` presentation remain available for compatibility.
    """
    chart_type = type.lower() if isinstance(type, str) else type
    if chart_type not in {"treemap", "sunburst"}:
        raise ValueError("type must be 'treemap' or 'sunburst'.")
    if direction not in {"clockwise", "counterclockwise"}:
        raise ValueError("direction must be 'clockwise' or 'counterclockwise'.")
    if label_mode not in {"smart", "all", "none"}:
        raise ValueError("label_mode must be 'smart', 'all', or 'none'.")
    if presentation not in {"classic", "story", "minimal", "editorial", "detailed"}:
        raise ValueError("presentation must be 'classic', 'story', 'minimal', 'editorial', or 'detailed'.")
    if detail is None:
        detail = {"minimal": "minimal", "detailed": "detailed"}.get(presentation, "balanced")
    if detail not in {"minimal", "balanced", "detailed"}:
        raise ValueError("detail must be 'minimal', 'balanced', or 'detailed'.")
    if legend not in {True, False, "auto"}:
        raise ValueError("legend must be True, False, or 'auto'.")
    if summary not in {True, False, "auto"}:
        raise ValueError("summary must be True, False, or 'auto'.")
    show_summary = presentation == "story" if summary == "auto" else bool(summary)
    if show_percentages not in {True, False, None}:
        raise ValueError("show_percentages must be True, False, or None.")
    if show_percentages is None:
        show_percentages = presentation in {"editorial", "detailed"}

    if data is not None:
        if any(item is not None for item in (labels, parents, values, ids)):
            raise ValueError("Pass either data or labels/parents/values/ids, not both.")
        ids_list, parents_list, labels_list, values_list = _extract_dataframe(data, id, parent, label, value)
    else:
        if any(item is None for item in (labels, parents, values)):
            raise ValueError("labels, parents, and values are required when data is not provided.")
        labels_list, parents_list, values_list = list(labels), list(parents), list(values)  # type: ignore[arg-type]
        ids_list = list(ids) if ids is not None else list(labels_list)
        if ids is None and len(set(ids_list)) != len(ids_list):
            raise ValueError("Duplicate labels require explicit unique ids.")

    with progress_scope(f"Rendered {chart_type}", progress=progress) as status:
        status.stage("Validating hierarchy")
        tree = build_hierarchy(ids_list, labels_list, parents_list, values_list, value_mode=value_mode)
        style = get_hierarchy_theme(get_theme(theme))
        if value_format is None:
            formatter = _default_formatter
        elif isinstance(value_format, str):
            formatter = lambda number: value_format.format(number)
        elif callable(value_format):
            formatter = value_format
        else:
            raise TypeError("value_format must be a format string, callable, or None.")

        if figsize is None:
            if presentation != "classic":
                if show_summary:
                    figsize = (12.0, 7.6) if chart_type == "treemap" else (11.4, 7.6)
                else:
                    figsize = (11.2, 6.8) if chart_type == "treemap" else (9.2, 8.0)
            elif chart_type == "treemap":
                figsize = (11.2, max(6.4, min(8.2, 5.8 + len(tree.nodes) * 0.025)))
            else:
                figsize = (9.0, 8.0)
        if chart_type == "treemap":
            status.stage("Computing treemap layout")
            layout = treemap_layout(
                tree, padding=padding,
                presentation="classic" if presentation == "classic" else "story",
            )
            status.stage("Rendering treemap")
            figure = render_treemap(
                tree, layout, style, formatter, title=title, subtitle=subtitle,
                show_values=show_values, label_mode=label_mode, detail=detail,
                presentation=presentation, show_summary=show_summary,
                show_percentages=show_percentages,
                source=source, footer=footer, figsize=figsize,
            )
        else:
            status.stage("Computing sunburst layout")
            layout = sunburst_layout(tree, start_angle=start_angle, clockwise=direction == "clockwise", inner_radius=inner_radius)
            status.stage("Rendering sunburst")
            figure = render_sunburst(
                tree, layout, style, formatter, title=title, subtitle=subtitle,
                show_values=show_values, center_text=center_text,
                exterior_labels=exterior_labels, label_mode=label_mode,
                detail=detail, legend=legend, presentation=presentation,
                show_summary=show_summary,
                show_percentages=show_percentages, source=source, footer=footer,
                figsize=figsize,
            )
        return HierarchyChart(figure, tree, layout, chart_type)

