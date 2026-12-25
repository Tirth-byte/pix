"""Regenerate ALL real-data Pix website charts purely via px.map, px.flow, and px.hierarchy."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pix as px

ROOT = Path("/Users/macbookair/Desktop/Main/Pix")
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "docs/assets/images"
FONT_DIR = Path("/Users/macbookair/.gemini/antigravity/brain/baf3b5cb-fe7a-4a53-9265-5cf4a9a77bed/scratch/gfonts")

# Register self-hosted Google Sans Flex if available (no serif / DejaVu fallback)
if FONT_DIR.exists():
    for ttf in ("GSF-400.ttf", "GSF-600.ttf", "GSF-700.ttf"):
        p = FONT_DIR / ttf
        if p.exists():
            font_manager.fontManager.addfont(str(p))
    gsf = font_manager.FontProperties(fname=str(FONT_DIR / "GSF-400.ttf")).get_name()
    mpl.rcParams["font.family"] = gsf
    mpl.rcParams["axes.unicode_minus"] = False

THEMES = [("editorial", "light"), ("midnight", "dark")]


def norm_state(name: str) -> str:
    return name.replace("&", "and").replace("NCT Delhi", "Delhi").strip()


def clean_country(name: str) -> str:
    return (
        name.replace("Russian Federation", "Russia")
        .replace("Korea, Rep.", "South Korea")
        .replace("United Kingdom", "UK")
        .replace("United States", "USA")
    )


def load_state_csv(filename: str) -> dict[str, float]:
    out: dict[str, float] = {}
    with (DATA_DIR / filename).open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[norm_state(row["state"])] = float(row["value"])
    assert len(out) == 36, f"{filename}: expected 36 states/UTs, got {len(out)}"
    return out


def load_wb_csv(filename: str) -> list[tuple[str, str, float]]:
    rows = []
    with (DATA_DIR / filename).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((clean_country(r["country"]), r["region"], float(r["value"])))
    return rows


def render_all():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Total Fertility Rate in India (NFHS-5, 2019–21) — px.map(style="poster")
    tfr = load_state_csv("nfhs5_tfr.csv")
    for theme, suffix in THEMES:
        chart = px.map(
            tfr,
            region="india",
            style="poster",
            theme=theme,
            title="Total Fertility Rate\nin India (2019–21)",
            subtitle="Children per woman · NFHS-5",
            source="Source: NFHS-5 (2019–21), MoHFW & IIPS, Gov. of India",
            headline="2.0",
            headline_label="India overall",
            unit="Births / woman",
            value_format=lambda v: f"{v:.1f}",
            cmap="YlGnBu",
            vmin=1.0,
            vmax=3.0,
            figsize=(10.0, 10.0),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_nfhs5_tfr_{suffix}.png", dpi=128, progress=False)
        plt.close(chart.figure)
        print(f"real_nfhs5_tfr_{suffix}.png ({len(chart.layout['labels'])}/36)")

    # 2. Women's Literacy Rate in India (NFHS-5, 2019–21) — px.map(style="poster")
    lit = load_state_csv("nfhs5_women_literacy.csv")
    for theme, suffix in THEMES:
        chart = px.map(
            lit,
            region="india",
            style="poster",
            theme=theme,
            title="Women's Literacy\nin India (2019–21)",
            subtitle="Percent literate · NFHS-5",
            source="Source: NFHS-5 (2019–21), MoHFW & IIPS, Gov. of India",
            headline="71.5%",
            headline_label="India overall",
            unit="Percent (%)",
            value_format=lambda v: f"{v:.0f}%",
            cmap="YlGn",
            vmin=50.0,
            vmax=100.0,
            figsize=(10.0, 10.0),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_nfhs5_literacy_{suffix}.png", dpi=128, progress=False)
        plt.close(chart.figure)
        print(f"real_nfhs5_literacy_{suffix}.png ({len(chart.layout['labels'])}/36)")

    # 3. Top 12 Economies by GDP (World Bank, 2024) — px.hierarchy(type="treemap")
    gdp_rows = load_wb_csv("wb_gdp_2024.csv")
    gdp_regions = sorted({reg for _, reg, _ in gdp_rows})
    tm_ids = ["world"] + [f"r_{i}" for i in range(len(gdp_regions))] + [f"c_{i}" for i in range(len(gdp_rows))]
    reg_id = {reg: f"r_{i}" for i, reg in enumerate(gdp_regions)}
    tm_labels = ["Top 12 Economies"] + gdp_regions + [c for c, _, _ in gdp_rows]
    tm_parents = [None] + ["world"] * len(gdp_regions) + [reg_id[reg] for _, reg, _ in gdp_rows]
    tm_values = [0] * (1 + len(gdp_regions)) + [round(v / 1e12, 2) for _, _, v in gdp_rows]
    for theme, suffix in THEMES:
        chart = px.hierarchy(
            ids=tm_ids,
            labels=tm_labels,
            parents=tm_parents,
            values=tm_values,
            type="treemap",
            presentation="editorial",
            value_format=lambda v: f"${v:.1f}T",
            title="Top 12 Economies by GDP (2024)",
            subtitle="Current US dollars · grouped by World Bank region",
            source="World Bank Open Data (NY.GDP.MKTP.CD, 2024), CC BY 4.0",
            theme=theme,
            figsize=(10.5, 8.2),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_wb_gdp_treemap_{suffix}.png", dpi=140, progress=False)
        plt.close(chart.figure)
        print(f"real_wb_gdp_treemap_{suffix}.png")

    # 4. Top 12 Countries by Population (World Bank, 2024) — px.hierarchy(type="sunburst")
    pop_rows = load_wb_csv("wb_pop_2024.csv")
    pop_regions = sorted({reg for _, reg, _ in pop_rows})
    sb_ids = ["world"] + [f"r_{i}" for i in range(len(pop_regions))] + [f"c_{i}" for i in range(len(pop_rows))]
    preg_id = {reg: f"r_{i}" for i, reg in enumerate(pop_regions)}
    sb_labels = ["Top 12"] + pop_regions + [c for c, _, _ in pop_rows]
    sb_parents = [None] + ["world"] * len(pop_regions) + [preg_id[reg] for _, reg, _ in pop_rows]
    sb_values = [0] * (1 + len(pop_regions)) + [round(v / 1e6, 1) for _, _, v in pop_rows]
    for theme, suffix in THEMES:
        chart = px.hierarchy(
            ids=sb_ids,
            labels=sb_labels,
            parents=sb_parents,
            values=sb_values,
            type="sunburst",
            presentation="editorial",
            value_format=lambda v: f"{v/1000:.2f}B" if v >= 1000 else f"{v:.0f}M",
            center_text="Top 12",
            title="World Population: Top 12 Countries (2024)",
            subtitle="Grouped by World Bank region · millions / billions",
            source="World Bank Open Data (SP.POP.TOTL, 2024), CC BY 4.0",
            theme=theme,
            figsize=(9.6, 8.6),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_wb_pop_sunburst_{suffix}.png", dpi=140, progress=False)
        plt.close(chart.figure)
        print(f"real_wb_pop_sunburst_{suffix}.png")

    # 5. India GDP Composition by Sector (World Bank, 2024) — px.flow(footer=...)
    sec_rows = []
    with (DATA_DIR / "wb_india_sectors_2024.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sec_rows.append((r["sector"], float(r["percent_of_gdp"])))
    for theme, suffix in THEMES:
        chart = px.flow(
            sources=[s for s, _ in sec_rows],
            targets=["India GDP (2024)"] * len(sec_rows),
            values=[v for _, v in sec_rows],
            title="India GDP Composition by Sector (2024)",
            subtitle="Percent of GDP at market prices · value-added + net taxes",
            footer="Source: World Bank Open Data (NV.AGR/IND/SRV.TOTL.ZS, 2024), CC BY 4.0",
            value_format=lambda v: f"{v:.1f}%",
            theme=theme,
            figsize=(10.2, 6.2),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_wb_india_gdp_flow_{suffix}.png", dpi=160, progress=False)
        plt.close(chart.figure)
        print(f"real_wb_india_gdp_flow_{suffix}.png")

    # 6. Top 12 Economies Flowing to World Bank Regions (2024) — px.flow(footer=...)
    for theme, suffix in THEMES:
        chart = px.flow(
            sources=[c for c, _, _ in gdp_rows],
            targets=[reg for _, reg, _ in gdp_rows],
            values=[round(v / 1e12, 2) for _, _, v in gdp_rows],
            title="Top 12 Economies by Region (2024)",
            subtitle="GDP in current US$ trillions",
            footer="Source: World Bank Open Data (NY.GDP.MKTP.CD, 2024), CC BY 4.0",
            value_format=lambda v: f"${v:.1f}T",
            theme=theme,
            figsize=(10.8, 8.0),
            progress=False,
        )
        chart.save(OUT_DIR / f"real_wb_world_gdp_flow_{suffix}.png", dpi=150, progress=False)
        plt.close(chart.figure)
        print(f"real_wb_world_gdp_flow_{suffix}.png")


if __name__ == "__main__":
    render_all()
