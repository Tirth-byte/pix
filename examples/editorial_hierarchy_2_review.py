"""Concept-review renders for Pix Editorial Hierarchy 2.0.

This file deliberately lives outside the production renderers.  It proves a
new composition against Pix's existing hierarchy model and geometry,
without changing the public API before the visual direction is approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.colors as mcolors
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Wedge

import pix as px
from pix.hierarchy_layout import (
    HierarchyNode,
    HierarchyTree,
    _squarify,
    build_hierarchy,
    ordered_children,
    sunburst_layout,
)


OUTPUT = Path(__file__).parents[1] / "outputs" / "editorial_hierarchy_2_review"
OUTPUT.mkdir(parents=True, exist_ok=True)

PAPER = "#F3F0E9"
INK = "#142331"
MUTED = "#65717A"
HAIRLINE = "#D7D3CA"
WHITE = "#FBFAF7"
PALETTE = ("#173F5F", "#147D78", "#C89532", "#D0644D")
FONT = "Helvetica Neue"


ROWS = [
    ("company", None, "Northstar Group", 0),
    ("platforms", "company", "Digital Platforms", 0),
    ("consulting", "company", "Business Services", 0),
    ("consumer", "company", "Consumer Products", 0),
    ("cloud", "platforms", "Cloud Infrastructure", 0),
    ("data", "platforms", "Data Products", 0),
    ("advisory", "consulting", "Advisory", 0),
    ("delivery", "consulting", "Managed Delivery", 0),
    ("home", "consumer", "Connected Home", 0),
    ("personal", "consumer", "Personal Devices", 0),
    ("cloud_core", "cloud", "Core Cloud", 128),
    ("cloud_edge", "cloud", "Edge Services", 76),
    ("analytics", "data", "Analytics Suite", 94),
    ("security", "data", "Security Tools", 52),
    ("strategy", "advisory", "Strategy", 68),
    ("operations", "advisory", "Operations", 44),
    ("implementation", "delivery", "Implementation", 86),
    ("support", "delivery", "Customer Support", 37),
    ("smart_home", "home", "Smart Home", 58),
    ("appliances", "home", "Appliances", 41),
    ("wearables", "personal", "Wearables", 49),
    ("audio", "personal", "Audio", 32),
]


def tree() -> HierarchyTree:
    return build_hierarchy(
        [row[0] for row in ROWS],
        [row[2] for row in ROWS],
        [row[1] for row in ROWS],
        [row[3] for row in ROWS],
    )


def money(value: float) -> str:
    return f"${value:,.0f}M"


def mix(color: str, amount: float) -> tuple[float, float, float]:
    foreground = mcolors.to_rgb(color)
    background = mcolors.to_rgb(PAPER)
    return tuple((1 - amount) * channel + amount * base for channel, base in zip(foreground, background))


def branch_nodes(model: HierarchyTree) -> list[HierarchyNode]:
    return ordered_children(model.display_root)


def branch_colors(model: HierarchyTree) -> dict[object, str]:
    return {node.id: PALETTE[index] for index, node in enumerate(branch_nodes(model))}


def descendants(node: HierarchyNode):
    for child in node.children:
        yield child
        yield from descendants(child)


def branch_for(model: HierarchyTree, node: HierarchyNode) -> HierarchyNode:
    current = node
    while current.parent_id != model.display_root.id:
        current = model.by_id[current.parent_id]
    return current


@dataclass(frozen=True)
class Box:
    node: HierarchyNode
    x: float
    y: float
    w: float
    h: float


def exact_boxes(model: HierarchyTree) -> list[Box]:
    """Return nested boxes without headers, padding, or geometry shrinkage."""
    result: list[Box] = []

    def descend(parent: HierarchyNode, x: float, y: float, w: float, h: float) -> None:
        for child, cx, cy, cw, ch in _squarify(ordered_children(parent), x, y, w, h):
            result.append(Box(child, cx, cy, cw, ch))
            if child.children:
                descend(child, cx, cy, cw, ch)

    descend(model.display_root, 0, 0, 1, 1)
    return result


def base_figure(*, show_total: bool = True) -> plt.Figure:
    figure = plt.figure(figsize=(14, 8.5), facecolor=PAPER)
    figure.text(0.055, 0.934, "NORTHSTAR GROUP  /  FY2026", color=MUTED, fontsize=8.5,
                fontfamily=FONT, fontweight="bold", va="top")
    figure.text(0.055, 0.885, "Revenue architecture", color=INK, fontsize=30,
                fontfamily=FONT, fontweight="bold", va="top")
    figure.text(0.055, 0.823, "How 12 product lines build the portfolio", color=MUTED,
                fontsize=12.5, fontfamily=FONT, va="top")
    if show_total:
        figure.text(0.945, 0.925, "$765M", color=INK, fontsize=28, fontfamily=FONT,
                    fontweight="bold", ha="right", va="top")
        figure.text(0.945, 0.872, "TOTAL REVENUE", color=MUTED, fontsize=8.5,
                    fontfamily=FONT, fontweight="bold", ha="right", va="top")
    return figure


def add_footer(figure: plt.Figure, note: str) -> None:
    figure.add_artist(Rectangle((0.055, 0.050), 0.89, 0.0012, transform=figure.transFigure,
                                facecolor=HAIRLINE, edgecolor="none"))
    figure.text(0.055, 0.027, "Source: Illustrative FY2026 company revenue", color=MUTED,
                fontsize=7.6, fontfamily=FONT, va="bottom")
    figure.text(0.945, 0.027, note, color=MUTED, fontsize=7.6, fontfamily=FONT,
                ha="right", va="bottom")


def add_summary(figure: plt.Figure, model: HierarchyTree, colors: dict[object, str], *, x: float = 0.755) -> None:
    total = model.display_root.value
    figure.text(x, 0.735, "PORTFOLIO LEADERS", color=MUTED, fontsize=8.2,
                fontfamily=FONT, fontweight="bold", va="top")
    figure.text(x, 0.700, "Three businesses.\nDigital leads.", color=INK, fontsize=16,
                fontfamily=FONT, fontweight="bold", linespacing=1.08, va="top")
    for index, node in enumerate(branch_nodes(model)):
        y = 0.515 - index * 0.137
        share = node.value / total * 100
        figure.add_artist(Rectangle((x, y + 0.057), 0.190, 0.0045, transform=figure.transFigure,
                                    facecolor=colors[node.id], edgecolor="none"))
        figure.text(x, y + 0.041, node.label, color=INK, fontsize=10.2,
                    fontfamily=FONT, fontweight="bold", va="top")
        figure.text(x, y - 0.002, money(node.value), color=INK, fontsize=21,
                    fontfamily=FONT, fontweight="bold", va="top")
        figure.text(x + 0.190, y + 0.005, f"{share:.1f}%", color=MUTED, fontsize=10.5,
                    fontfamily=FONT, ha="right", va="top")
    leader = max((node for node in model.nodes if node.is_leaf), key=lambda node: node.value)
    figure.text(x, 0.125, "LARGEST PRODUCT LINE", color=MUTED, fontsize=7.8,
                fontfamily=FONT, fontweight="bold", va="top")
    figure.text(x, 0.098, leader.label, color=INK, fontsize=10.2,
                fontfamily=FONT, fontweight="bold", va="top")
    figure.text(x + 0.190, 0.098, money(leader.value), color=INK, fontsize=10.2,
                fontfamily=FONT, fontweight="bold", ha="right", va="top")


def render_treemap_concept(model: HierarchyTree) -> Path:
    colors = branch_colors(model)
    boxes = exact_boxes(model)
    figure = base_figure()
    axis = figure.add_axes((0.055, 0.085, 0.655, 0.655))
    axis.set_xlim(0, 1)
    axis.set_ylim(0, 1)
    axis.axis("off")

    # Leaves carry the data texture; parents are expressed by strong outlines
    # and type. No header or gutter is subtracted from any encoded rectangle.
    for box in boxes:
        if not box.node.is_leaf:
            continue
        branch = branch_for(model, box.node)
        parent = model.by_id[box.node.parent_id]
        siblings = ordered_children(parent)
        leaf_index = siblings.index(box.node)
        fill = mix(colors[branch.id], 0.58 + leaf_index * 0.055)
        axis.add_patch(Rectangle((box.x, box.y), box.w, box.h, facecolor=fill,
                                 edgecolor=mcolors.to_rgba(PAPER, 0.96), linewidth=1.1))

    top_boxes = {box.node.id: box for box in boxes if box.node.parent_id == model.display_root.id}
    for node in branch_nodes(model):
        box = top_boxes[node.id]
        axis.add_patch(Rectangle((box.x, box.y), box.w, box.h, facecolor="none",
                                 edgecolor=colors[node.id], linewidth=3.0))
        share = node.value / model.display_root.value * 100
        tx = box.x + min(0.018, box.w * 0.05)
        ty = box.y + box.h - min(0.020, box.h * 0.06)
        axis.text(tx, ty, node.label.upper(), color=colors[node.id], fontsize=8.5,
                  fontfamily=FONT, fontweight="bold", va="top", zorder=6,
                  bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 2.5, "alpha": 0.94})
        axis.text(tx, ty - 0.055, money(node.value), color=INK,
                  fontsize=16.5, fontfamily=FONT, fontweight="bold", va="top", zorder=6,
                  bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 2.0, "alpha": 0.94})
        axis.text(tx, ty - 0.100, f"{share:.1f}% of total", color=MUTED,
                  fontsize=8.5, fontfamily=FONT, va="top", zorder=6,
                  bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 2.0, "alpha": 0.94})

    # Label only leaves with enough room, and keep the branch metric zone clear.
    for box in boxes:
        if not box.node.is_leaf or box.w * box.h < 0.028 or min(box.w, box.h) < 0.085:
            continue
        branch = branch_for(model, box.node)
        top = top_boxes[branch.id]
        in_metric_zone = box.x < top.x + min(0.24, top.w * 0.44) and box.y + box.h > top.y + top.h * 0.70
        if in_metric_zone:
            continue
        cx, cy = box.x + box.w / 2, box.y + box.h / 2
        axis.text(cx, cy + 0.012, box.node.label, color=INK, fontsize=8.7,
                  fontfamily=FONT, fontweight="bold", ha="center", va="center", wrap=True)
        axis.text(cx, cy - 0.026, money(box.node.value), color=MUTED, fontsize=8.0,
                  fontfamily=FONT, ha="center", va="center")

    add_summary(figure, model, colors)
    add_footer(figure, "Exact rectangles · separators and labels overlay geometry")
    output = OUTPUT / "concept_a_editorial_treemap.png"
    figure.savefig(output, dpi=220, facecolor=PAPER)
    plt.close(figure)
    return output


def upright_rotation(angle: float) -> float:
    rotation = angle - 90
    if rotation < -90:
        rotation += 180
    if rotation > 90:
        rotation -= 180
    return rotation


def render_sunburst_concept(model: HierarchyTree) -> Path:
    colors = branch_colors(model)
    layout = sunburst_layout(model, inner_radius=0.27, start_angle=90, clockwise=True)
    figure = base_figure(show_total=False)
    axis = figure.add_axes((0.045, 0.075, 0.660, 0.690))
    axis.set_xlim(-1.08, 1.08)
    axis.set_ylim(-1.08, 1.08)
    axis.set_aspect("equal")
    axis.axis("off")

    for sector in layout.sectors:
        node = model.by_id[sector.node_id]
        branch = branch_for(model, node)
        if sector.ring == 0:
            fill = colors[branch.id]
        elif sector.ring == 1:
            fill = mix(colors[branch.id], 0.31)
        else:
            fill = mix(colors[branch.id], 0.61)
        # Matplotlib Wedge is counterclockwise; swap the clockwise layout bounds.
        theta1, theta2 = sorted((sector.theta1, sector.theta2))
        axis.add_patch(Wedge((0, 0), sector.r1, theta1, theta2,
                             width=sector.r1 - sector.r0, facecolor=fill,
                             edgecolor=PAPER, linewidth=1.45 if sector.ring <= 2 else 1.0))

    axis.add_patch(Circle((0, 0), layout.inner_radius * 0.965, facecolor=INK,
                          edgecolor=PAPER, linewidth=1.5, zorder=4))
    axis.text(0, 0.070, "NORTHSTAR", color="#B9C1C6", fontsize=7.3,
              fontfamily=FONT, fontweight="bold", ha="center", va="center", zorder=5)
    axis.text(0, -0.006, money(model.display_root.value), color=WHITE, fontsize=19.5,
              fontfamily=FONT, fontweight="bold", ha="center", va="center", zorder=5)
    axis.text(0, -0.085, "TOTAL REVENUE", color="#B9C1C6", fontsize=7.1,
              fontfamily=FONT, fontweight="bold", ha="center", va="center", zorder=5)

    for sector in layout.sectors:
        node = model.by_id[sector.node_id]
        span = abs(sector.span)
        mid = (sector.theta1 + sector.theta2) / 2
        # The patch is drawn between the sorted sector bounds, so its visual
        # centroid is the ordinary midpoint even when the source layout is
        # clockwise.
        angle = mid
        radians = angle * 3.141592653589793 / 180
        radius = sector.r0 + (0.72 if sector.ring == 0 else 0.50) * (sector.r1 - sector.r0)
        x, y = radius * __import__("math").cos(radians), radius * __import__("math").sin(radians)
        if sector.ring == 0:
            share = node.value / model.display_root.value * 100
            label = node.label.replace(" ", "\n", 1)
            axis.text(x, y + 0.030, label, color=WHITE, fontsize=8.4,
                      fontfamily=FONT, fontweight="bold", ha="center", va="center",
                      linespacing=0.95, zorder=5)
            axis.text(x, y - 0.065, f"{money(node.value)}  ·  {share:.1f}%", color=WHITE,
                      fontsize=7.8, fontfamily=FONT, ha="center", va="center", zorder=5)
        elif sector.ring == 1 and span >= 22:
            axis.text(x, y, node.label, color=INK, fontsize=7.4, fontfamily=FONT,
                      fontweight="bold", ha="center", va="center", rotation=upright_rotation(angle),
                      rotation_mode="anchor", zorder=5)
        elif sector.ring >= 2 and span >= 18:
            axis.text(x, y, node.label, color=INK, fontsize=7.0,
                      fontfamily=FONT, ha="center", va="center",
                      rotation=upright_rotation(angle), rotation_mode="anchor", zorder=5)

    add_summary(figure, model, colors)
    add_footer(figure, "Exact sector angles · outer detail is selectively labeled")
    output = OUTPUT / "concept_b_editorial_sunburst.png"
    figure.savefig(output, dpi=220, facecolor=PAPER)
    plt.close(figure)
    return output


def render_classic_references() -> tuple[Path, Path]:
    common = dict(
        ids=[row[0] for row in ROWS],
        parents=[row[1] for row in ROWS],
        labels=[row[2] for row in ROWS],
        values=[row[3] for row in ROWS],
        title="Revenue mix across the business",
        subtitle="Illustrative FY2026 revenue · USD millions",
        value_format=money,
        theme="editorial",
        presentation="classic",
    )
    treemap_path = OUTPUT / "before_classic_treemap.png"
    sunburst_path = OUTPUT / "before_classic_sunburst.png"
    px.hierarchy(**common, type="treemap", figsize=(10.5, 6.2)).save(treemap_path, dpi=180)
    px.hierarchy(**common, type="sunburst", figsize=(8.2, 7.2), inner_radius=0.23).save(sunburst_path, dpi=180)
    plt.close("all")
    return treemap_path, sunburst_path


def render_comparison(before: tuple[Path, Path], after: tuple[Path, Path]) -> Path:
    figure, axes = plt.subplots(2, 2, figsize=(15, 10), facecolor="#E7E3DB")
    for column, heading in enumerate(("CURRENT CLASSIC", "EDITORIAL HIERARCHY 2.0")):
        axes[0, column].set_title(heading, color=INK, fontsize=14, fontfamily=FONT,
                                  fontweight="bold", pad=13)
    for row, (left, right) in enumerate(zip(before, after)):
        axes[row, 0].imshow(mpimg.imread(left))
        axes[row, 1].imshow(mpimg.imread(right))
        for column in range(2):
            axes[row, column].axis("off")
    figure.subplots_adjust(left=0.018, right=0.982, bottom=0.025, top=0.94, wspace=0.025, hspace=0.10)
    output = OUTPUT / "before_after_review.png"
    figure.savefig(output, dpi=170, facecolor=figure.get_facecolor())
    plt.close(figure)
    return output


def main() -> None:
    model = tree()
    before = render_classic_references()
    after = (render_treemap_concept(model), render_sunburst_concept(model))
    render_comparison(before, after)


if __name__ == "__main__":
    main()
