#!/usr/bin/env python3
"""Generate curated Pix documentation assets for README.md.

Every chart in ``assets/`` is rendered directly by the installed ``pix`` API
using explicitly labelled illustrative/synthetic datasets.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import matplotlib.image as mpimg
from PIL import Image

import pix as px
from pix.geo_data import load_india_adm1


ASSETS = Path(__file__).resolve().parents[1] / "assets"


def optimize_png(path: Path, *, max_width: int = 1600) -> None:
    """Downscale only if wider than max_width and losslessly optimize PNG size."""
    with Image.open(path) as img:
        if img.width > max_width:
            ratio = max_width / img.width
            img = img.resize((max_width, round(img.height * ratio)), Image.Resampling.LANCZOS)
        img.save(path, format="PNG", optimize=True)


def save_chart(chart, filename: str, *, dpi: int = 180, max_width: int = 1600) -> Path:
    path = ASSETS / filename
    chart.save(path, dpi=dpi)
    plt.close(chart.figure)
    optimize_png(path, max_width=max_width)
    return path


def build_banner() -> Path:
    fig = plt.figure(figsize=(10.0, 2.3), facecolor="#F7F2E8")
    ax = fig.add_axes((0, 0, 1, 1), facecolor="#F7F2E8")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2.3)
    ax.axis("off")

    # Subtle outer frame
    ax.add_patch(FancyBboxPatch(
        (0.14, 0.14), 9.72, 2.02,
        boxstyle="round,pad=0,rounding_size=0.06",
        facecolor="#FAF9F6", edgecolor="#DDD6C7", linewidth=1.1,
    ))

    # Minimal geometric mark representing Pix's three engines (no stock mockup)
    mark_colors = ("#315F78", "#5C8F7B", "#C96F55")
    ax.add_patch(Rectangle((0.68, 0.72), 0.16, 0.86, facecolor=mark_colors[0], edgecolor="none"))
    ax.add_patch(Rectangle((0.90, 1.12), 0.42, 0.46, facecolor=mark_colors[1], edgecolor="none"))
    ax.add_patch(Rectangle((0.90, 0.72), 0.24, 0.34, facecolor="#D0A13A", edgecolor="none"))
    ax.add_patch(Rectangle((1.20, 0.72), 0.12, 0.34, facecolor=mark_colors[2], edgecolor="none"))

    # Display wordmark & restrained editorial tagline
    ax.text(
        1.64, 1.24, "Pix",
        ha="left", va="center", fontsize=56, fontweight="bold",
        color="#1D2933", family=["Iowan Old Style", "Baskerville", "DejaVu Serif"],
    )
    ax.text(
        3.02, 1.28, "Beautiful data. Simply visualized.",
        ha="left", va="center", fontsize=17.5,
        color="#4A5258", family=["Avenir Next", "Helvetica Neue", "DejaVu Sans"],
    )
    ax.text(
        3.02, 0.86, "Expressive Sankey flows  ·  Treemaps & sunbursts  ·  Offline India choropleths",
        ha="left", va="center", fontsize=10.5,
        color="#6F736F", family=["Avenir Next", "Helvetica Neue", "DejaVu Sans"],
    )

    # Subtle bottom-right signature rule
    ax.plot([7.95, 9.30], [0.52, 0.52], color="#DDD6C7", linewidth=1.0)
    ax.text(
        9.30, 0.39, "pip install pixcharts  ·  import pix as px",
        ha="right", va="center", fontsize=8.4,
        color="#6F736F", family=["Menlo", "DejaVu Sans Mono"],
    )

    path = ASSETS / "pix-banner.png"
    fig.savefig(path, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    optimize_png(path, max_width=1600)
    return path


def build_flow_editorial() -> Path:
    chart = px.flow(
        sources=[
            "Solar", "Wind", "Hydro", "Natural Gas", "Nuclear",
            "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid",
            "Natural Gas",
        ],
        targets=[
            "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid", "Electricity Grid",
            "Industry", "Buildings", "Transport", "Grid Losses",
            "Direct Heat",
        ],
        values=[36, 30, 22, 42, 18, 54, 62, 24, 8, 28],
        title="Illustrative national energy balance",
        subtitle="Synthetic annual energy flow · terawatt-hours (TWh)",
        value_format=lambda v: f"{v:,.0f} TWh",
        theme="editorial",
        figsize=(11.6, 6.2),
    )
    return save_chart(chart, "gallery_energy_flow_editorial.png")


def build_flow_midnight() -> Path:
    chart = px.flow(
        sources=[
            "Annual Revenue", "Annual Revenue", "Annual Revenue",
            "Gross Margin", "Gross Margin", "Gross Margin", "Gross Margin",
        ],
        targets=[
            "Cost of Delivery", "Gross Margin", "Partner Share",
            "Engineering", "Go-to-Market", "Operations", "Operating Profit",
        ],
        values=[280, 640, 80, 230, 195, 90, 125],
        title="Illustrative SaaS revenue allocation",
        subtitle="Synthetic FY2026 financial flow · USD millions",
        value_format=lambda v: f"${v:,.0f}M",
        theme="midnight",
        figsize=(11.4, 6.0),
    )
    return save_chart(chart, "gallery_revenue_flow_midnight.png")


def build_treemap_editorial() -> Path:
    chart = px.hierarchy(
        ids=[
            "budget",
            "eng", "gtm", "ops",
            "platform", "ai", "security",
            "sales", "marketing", "support",
            "people", "finance", "facilities",
        ],
        labels=[
            "Operating Budget",
            "Product & Engineering", "Commercial", "Operations",
            "Platform Systems", "Applied Research", "Security & Trust",
            "Enterprise Sales", "Brand & Demand", "Customer Support",
            "People & Talent", "Finance & Legal", "Facilities",
        ],
        parents=[
            None,
            "budget", "budget", "budget",
            "eng", "eng", "eng",
            "gtm", "gtm", "gtm",
            "ops", "ops", "ops",
        ],
        values=[0, 0, 0, 0, 38, 22, 14, 24, 15, 11, 9, 8, 6],
        type="treemap",
        presentation="editorial",
        value_format=lambda v: f"${v:,.0f}M",
        title="Company operating budget",
        subtitle="Illustrative FY2026 allocation · synthetic USD millions",
        source="Illustrative synthetic dataset",
        figsize=(11.4, 6.8),
    )
    return save_chart(chart, "gallery_budget_treemap_editorial.png")


def build_sunburst_editorial() -> Path:
    chart = px.hierarchy(
        ids=[
            "uni",
            "eng", "sci", "hum", "bus",
            "cs", "mech", "elec",
            "bio", "phys",
            "econ", "hist",
            "fin", "mgmt",
        ],
        labels=[
            "University",
            "Engineering", "Sciences", "Humanities", "Business",
            "Computer Science", "Mechanical", "Electrical",
            "Biology", "Physics",
            "Economics", "History",
            "Finance", "Management",
        ],
        parents=[
            None,
            "uni", "uni", "uni", "uni",
            "eng", "eng", "eng",
            "sci", "sci",
            "hum", "hum",
            "bus", "bus",
        ],
        values=[0, 0, 0, 0, 0, 1420, 780, 640, 690, 410, 480, 320, 510, 390],
        type="sunburst",
        presentation="editorial",
        value_format=lambda v: f"{v:,.0f}",
        center_text="Students",
        title="Enrollment across academic divisions",
        subtitle="Illustrative undergraduate headcount · synthetic data",
        source="Illustrative synthetic dataset",
        figsize=(9.6, 8.2),
    )
    return save_chart(chart, "gallery_university_sunburst_editorial.png")


def build_sunburst_midnight() -> Path:
    chart = px.hierarchy(
        ids=[
            "portfolio",
            "cloud", "analytics", "devices",
            "compute", "storage", "security",
            "bi", "ml",
            "edge", "sensors",
        ],
        labels=[
            "Portfolio",
            "Cloud Platforms", "Analytics", "Connected Devices",
            "Core Compute", "Object Storage", "Cloud Security",
            "BI Studio", "Forecasting ML",
            "Edge Gateways", "Industrial Sensors",
        ],
        parents=[
            None,
            "portfolio", "portfolio", "portfolio",
            "cloud", "cloud", "cloud",
            "analytics", "analytics",
            "devices", "devices",
        ],
        values=[0, 0, 0, 0, 140, 72, 44, 128, 76, 62, 38],
        type="sunburst",
        presentation="editorial",
        theme="midnight",
        value_format=lambda v: f"${v:,.0f}M",
        center_text="Portfolio",
        title="Product portfolio revenue",
        subtitle="Illustrative trailing-twelve-month revenue · synthetic USD millions",
        source="Illustrative synthetic dataset",
        figsize=(9.6, 8.2),
    )
    return save_chart(chart, "gallery_portfolio_sunburst_midnight.png")


def build_presentation_comparison() -> Path:
    common = dict(
        ids=["root", "eng", "gtm", "ops", "p1", "p2", "g1", "g2", "o1", "o2"],
        labels=[
            "Budget", "Engineering", "Commercial", "Operations",
            "Platform", "Research", "Sales", "Marketing", "People", "Finance",
        ],
        parents=[None, "root", "root", "root", "eng", "eng", "gtm", "gtm", "ops", "ops"],
        values=[0, 0, 0, 0, 38, 22, 24, 15, 9, 8],
        type="treemap",
        value_format=lambda v: f"${v:,.0f}M",
    )
    configs = (
        ("classic", 'presentation="classic"', dict(presentation="classic", figsize=(6.8, 4.4))),
        ("editorial", 'presentation="editorial"', dict(presentation="editorial", figsize=(6.8, 4.4))),
        ("summary", 'presentation="editorial", summary=True', dict(presentation="editorial", summary=True, figsize=(9.6, 5.6))),
    )
    tmp_paths = []
    for key, label, opts in configs:
        c = px.hierarchy(**common, **opts)
        p = ASSETS / f"_tmp_mode_{key}.png"
        c.save(p, dpi=150)
        plt.close(c.figure)
        tmp_paths.append((label, p))

    fig, axes = plt.subplots(1, 3, figsize=(15.0, 3.85), facecolor="#FAF9F6",
                             gridspec_kw={"width_ratios": [1.0, 1.0, 1.18]})
    for ax, (label, path) in zip(axes, tmp_paths):
        ax.imshow(mpimg.imread(path))
        ax.set_title(label, fontsize=10.5, fontweight="bold", color="#1D2933", pad=8,
                     family=["Menlo", "DejaVu Sans Mono"])
        ax.axis("off")
    fig.subplots_adjust(left=0.015, right=0.985, top=0.87, bottom=0.02, wspace=0.03)
    out = ASSETS / "gallery_presentation_modes.png"
    fig.savefig(out, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    for _, path in tmp_paths:
        path.unlink(missing_ok=True)
    optimize_png(out, max_width=1600)
    return out


def build_india_numeric() -> Path:
    names = list(load_india_adm1()["name"])
    values = {name: 18 + ((index * 23) % 81) for index, name in enumerate(names)}
    chart = px.map(
        values,
        region="india",
        kind="numeric",
        label_mode="all",
        title="State-wise synthetic opportunity index",
        subtitle="All 36 states and union territories · illustrative index (0–100)",
        source="Illustrative synthetic data · not observed statistics",
        unit="index",
        theme="editorial",
        figsize=(14.0, 9.8),
    )
    return save_chart(chart, "gallery_india_numeric_editorial.png")


def build_india_categorical() -> Path:
    values = {
        "Andaman and Nicobar Islands": "Island network", "Andhra Pradesh": "Coastal network",
        "Arunachal Pradesh": "Mountain network", "Assam": "Eastern network", "Bihar": "Eastern network",
        "Chandigarh": "Metro network", "Chhattisgarh": "Central network",
        "Dadra and Nagar Haveli and Daman and Diu": "Coastal network", "Delhi": "Metro network",
        "Goa": "Coastal network", "Gujarat": "Coastal network", "Haryana": "Northern network",
        "Himachal Pradesh": "Mountain network", "Jammu and Kashmir": "Mountain network",
        "Jharkhand": "Eastern network", "Karnataka": "Southern network", "Kerala": "Southern network",
        "Ladakh": "Mountain network", "Lakshadweep": "Island network", "Madhya Pradesh": "Central network",
        "Maharashtra": "Western network", "Manipur": "Eastern network", "Meghalaya": "Eastern network",
        "Mizoram": "Eastern network", "Nagaland": "Eastern network", "Odisha": "Coastal network",
        "Puducherry": "Coastal network", "Punjab": "Northern network", "Rajasthan": "Northern network",
        "Sikkim": "Mountain network", "Tamil Nadu": "Southern network", "Telangana": "Southern network",
        "Tripura": "Eastern network", "Uttar Pradesh": "Northern network", "Uttarakhand": "Mountain network",
        "West Bengal": "Eastern network",
    }
    chart = px.map(
        values,
        region="india",
        kind="categorical",
        label_mode="all",
        title="Regional operating models",
        subtitle="Nine synthetic classifications across 36 states and union territories",
        source="Illustrative synthetic data · categories are fictional",
        theme="editorial",
        figsize=(14.8, 10.0),
    )
    return save_chart(chart, "gallery_india_categorical_editorial.png")


def build_india_sparse_midnight() -> Path:
    values = {
        "Delhi": 0, "Goa": 12, "Sikkim": 24, "Kerala": 38, "Gujarat": 56,
        "Rajasthan": 72, "Maharashtra": 84, "Karnataka": 91, "Tamil Nadu": 64,
        "Uttar Pradesh": 47, "West Bengal": 78,
    }
    chart = px.map(
        values,
        region="india",
        kind="numeric",
        label_mode="all",
        title="Sparse regional coverage (zeros vs. missing)",
        subtitle="Midnight theme · zero values stay on the color scale while missing regions remain neutral",
        source="Illustrative synthetic data · not observed statistics",
        unit="score",
        theme="midnight",
        figsize=(11.5, 9.2),
    )
    return save_chart(chart, "gallery_india_sparse_midnight.png")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    builders = (
        build_banner,
        build_flow_editorial,
        build_flow_midnight,
        build_treemap_editorial,
        build_presentation_comparison,
        build_sunburst_editorial,
        build_sunburst_midnight,
        build_india_numeric,
        build_india_categorical,
        build_india_sparse_midnight,
    )
    for builder in builders:
        path = builder()
        print(f"Generated {path.relative_to(ASSETS.parent)} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
