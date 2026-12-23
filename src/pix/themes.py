"""Curated visual themes for Pix."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    foreground: str
    muted: str
    node_edge: str
    palette: tuple[str, ...]
    ribbon_alpha: float
    node_alpha: float = 1.0
    label_box_alpha: float = 0.92


@dataclass(frozen=True)
class HierarchyTypography:
    """Role-based hierarchy typography scale, expressed in points.

    The ordered family tuple is passed directly to Matplotlib so exports use
    the first available face while retaining a deterministic fallback.
    """

    family: tuple[str, ...] = ("Avenir Next", "Helvetica Neue", "DejaVu Sans")
    display_family: tuple[str, ...] = ("Iowan Old Style", "Baskerville", "DejaVu Serif")
    title: float = 25.0
    subtitle: float = 10.5
    section: float = 7.6
    primary_name: float = 10.0
    primary_value: float = 18.0
    percentage: float = 8.5
    secondary_name: float = 8.5
    leaf: float = 8.0
    footnote: float = 7.2
    center_label: float = 8.0
    center_value: float = 18.0
    # Compatibility aliases used by the classic presentation.
    branch: float = 10.0
    group: float = 8.5
    leaf_max: float = 9.0
    minimum: float = 7.2
    center: float = 11.0
    legend: float = 8.0


@dataclass(frozen=True)
class HierarchyDesign:
    """Theme-aware visual tokens shared by treemaps and sunbursts."""

    typography: HierarchyTypography
    separator_alpha: float
    separator_width: float
    child_tint: float
    leaf_tint: float
    label_density: tuple[float, float, float]


EDITORIAL_HIERARCHY = HierarchyDesign(
    HierarchyTypography(), separator_alpha=0.52, separator_width=0.24,
    child_tint=0.13, leaf_tint=0.28, label_density=(0.18, 0.09, 0.035),
)

MIDNIGHT_HIERARCHY = HierarchyDesign(
    HierarchyTypography(subtitle=10.5, minimum=7.2),
    separator_alpha=0.48, separator_width=0.22,
    child_tint=0.10, leaf_tint=0.22, label_density=(0.18, 0.09, 0.035),
)


EDITORIAL = Theme(
    name="editorial",
    background="#FAF9F6",
    foreground="#202329",
    muted="#6E737B",
    node_edge="#FFFFFF",
    palette=("#315F78", "#C96F55", "#5C8F7B", "#D0A13A", "#7D6B91", "#B85F70", "#4D898C", "#687887"),
    ribbon_alpha=0.44,
    label_box_alpha=0.94,
)

# Hierarchy-specific color refinement. Keeping this separate from EDITORIAL
# prevents a hierarchy presentation pass from changing established Sankey
# output that uses the shared public theme name.
EDITORIAL_HIERARCHY_THEME = Theme(
    name="editorial",
    background="#F7F2E8",
    foreground="#1D2933",
    muted="#6F736F",
    node_edge="#F7F2E8",
    palette=("#315B70", "#4F8877", "#C49A3A", "#C97059", "#756886", "#A95F6D", "#4B8587", "#667783"),
    ribbon_alpha=0.44,
    label_box_alpha=0.94,
)

MIDNIGHT = Theme(
    name="midnight",
    background="#10141C",
    foreground="#F4F6FA",
    muted="#AAB3C2",
    node_edge="#10141C",
    palette=("#56B4E9", "#EF8354", "#63C29D", "#F2C14E", "#9B8AFB", "#E66D9A", "#4EC9D4", "#8EA9D1"),
    ribbon_alpha=0.52,
    label_box_alpha=0.91,
)

THEMES = {"editorial": EDITORIAL, "midnight": MIDNIGHT}


def get_theme(theme: str | Theme) -> Theme:
    if isinstance(theme, Theme):
        return theme
    try:
        return THEMES[theme]
    except KeyError as exc:
        choices = ", ".join(THEMES)
        raise ValueError(f"Unknown theme {theme!r}. Choose one of: {choices}.") from exc


def get_hierarchy_design(theme: Theme) -> HierarchyDesign:
    """Return hierarchy tokens for a built-in or compatible custom theme."""
    if theme.name == "midnight":
        return MIDNIGHT_HIERARCHY
    return EDITORIAL_HIERARCHY


def get_hierarchy_theme(theme: Theme) -> Theme:
    """Apply built-in hierarchy colors without mutating shared theme output."""
    return EDITORIAL_HIERARCHY_THEME if theme is EDITORIAL else theme

