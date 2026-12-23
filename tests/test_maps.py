import json
from pathlib import Path
import warnings

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
from shapely.geometry import LineString, Point, box
import pandas as pd
import pytest

import pix as px
from pix.geo_data import canonical_name, load_india_adm1
from pix.geo_labels import DARK_INK, LIGHT_INK, _composite_rgb, _contrast, _contrast_ratio, _relative_luminance
from pix.geo_render import MISSING_DARK, MISSING_LIGHT, _colorbar_footprint_px
from pix.maps import _EDITORIAL_OVERFLOW, _MIDNIGHT_OVERFLOW, _hex_to_lab, _lab_distance
from pix.themes import EDITORIAL, MIDNIGHT, Theme


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def test_boundary_has_all_valid_units_and_multipart_geometry():
    frame = load_india_adm1()
    assert len(frame) == 36
    assert frame["shapeISO"].is_unique
    assert frame.geometry.is_valid.all()
    assert any(g.geom_type == "MultiPolygon" for g in frame.geometry)


@pytest.mark.parametrize(("raw", "expected"), [
    ("  maharashtra ", "Maharashtra"), ("ORISSA", "Odisha"),
    ("Arunāchal Pradesh", "Arunachal Pradesh"), ("Pondicherry", "Puducherry"),
    ("IN-DL", "Delhi"), ("Jammu & Kashmir", "Jammu and Kashmir"),
])
def test_name_normalization_and_aliases(raw, expected):
    assert canonical_name(raw) == expected


def test_duplicate_after_normalization_is_rejected():
    with pytest.raises(ValueError, match="Duplicate region"):
        px.map({"Odisha": 1, "Orissa": 2}, show_labels=False)


def test_unknown_can_error_or_warn():
    with pytest.raises(ValueError, match="Unknown"):
        px.map({"Atlantis": 1}, show_labels=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map({"Atlantis": 1, "Goa": 2}, unknown="warn", show_labels=False)
    assert caught and chart.data == {"Goa": 2.0}


def test_sparse_zero_is_distinct_from_missing():
    chart = px.map({"Delhi": 0, "Kerala": 5}, show_labels=False)
    assert chart.data["Delhi"] == 0
    assert "Goa" not in chart.data
    assert chart.norm(0) != chart.norm(5)


def test_numeric_normalization_respects_bounds_and_constant_data():
    chart = px.map({"Goa": 2, "Kerala": 8}, vmin=0, vmax=10, show_labels=False)
    assert chart.norm.vmin == 0 and chart.norm.vmax == 10
    constant = px.map({"Goa": 3}, show_labels=False)
    assert constant.norm.vmin < 3 < constant.norm.vmax


def test_categorical_assignment_is_deterministic():
    a = px.map({"Goa": "West", "Kerala": "South"}, show_labels=False)
    b = px.map({"Kerala": "South", "Goa": "West"}, show_labels=False)
    assert a.kind == "categorical"
    assert a.category_colors == b.category_colors


def test_dataframe_and_csv_inputs(tmp_path):
    frame = pd.DataFrame({"region_name": ["Goa", "Kerala"], "metric": [1, 2]})
    chart = px.map(frame, name="region_name", value="metric", show_labels=False)
    assert chart.data == {"Goa": 1.0, "Kerala": 2.0}
    path = tmp_path / "values.csv"
    frame.to_csv(path, index=False)
    csv_chart = px.map(path, name="region_name", value="metric", show_labels=False)
    assert csv_chart.data == chart.data


def test_labels_are_clipped_or_annotated_safely():
    chart = px.map({"Maharashtra": 9, "Goa": 2, "Delhi": 1})
    axes = chart.figure.axes[0]
    assert axes.texts
    chart.figure.canvas.draw()
    figure_box = chart.figure.bbox
    for text in axes.texts:
        assert text.get_window_extent().overlaps(figure_box)


def test_label_bounds_and_callouts_do_not_collide():
    values = {name: index for index, name in enumerate(load_india_adm1()["name"])}
    chart = px.map(values)
    labels = chart.layout["labels"]
    boxes = [Bbox.from_bounds(*label.bounds) for label in labels]
    assert any(label.placement == "callout" for label in labels)
    for index, first in enumerate(boxes):
        assert all(not first.overlaps(second) for second in boxes[index + 1:])


def test_internal_label_anchors_and_line_spacing_are_consistent():
    chart = px.map({"Rajasthan": 40, "Maharashtra": 65, "Madhya Pradesh": 55})
    internal = [label for label in chart.layout["labels"] if label.placement == "internal"]
    assert internal
    gaps = []
    for label in internal:
        name = Bbox.from_bounds(*label.name_bounds)
        value = Bbox.from_bounds(*label.value_bounds)
        assert abs((name.x0 + name.x1) / 2 - (value.x0 + value.x1) / 2) < 1.0
        gaps.append(name.y0 - value.y1)
        geometry = chart.boundaries.loc[chart.boundaries["name"] == label.name, "geometry"].iloc[0]
        assert geometry.covers(Point(label.anchor))
    assert min(gaps) > 0
    assert max(gaps) - min(gaps) < 1.0


def test_callout_leaders_start_at_their_region_anchor():
    chart = px.map({name: index for index, name in enumerate(load_india_adm1()["name"])})
    callouts = [label for label in chart.layout["labels"] if label.placement == "callout"]
    assert callouts
    for label in callouts:
        assert label.leader is not None and label.leader[0] == label.anchor
        geometry = chart.boundaries.loc[chart.boundaries["name"] == label.name, "geometry"].iloc[0]
        assert geometry.covers(Point(label.anchor))


@pytest.mark.parametrize("figsize", [(5.4, 5.4), (10, 7.5), (12.8, 7.2)])
def test_responsive_map_and_guide_alignment(figsize):
    chart = px.map({"Delhi": 0, "Kerala": 5, "Maharashtra": 8}, figsize=figsize)
    map_x, _, map_width, _ = chart.layout["map_bounds"]
    guide_x, _, guide_width, _ = chart.layout["guide_bounds"]
    assert map_x + map_width <= guide_x
    assert guide_x + guide_width <= 1.0
    assert chart.layout["compact"] is (min(figsize) < 6.2)


def test_header_and_footer_text_stays_inside_figure_without_collisions():
    chart = px.map({"Delhi": 0, "Kerala": 5}, figsize=(5.4, 5.4),
                   title="A deliberately long state-level geographic comparison title",
                   subtitle="Long subtitle used to verify measured fitting",
                   source="Synthetic demonstration data")
    for bounds in chart.layout["header_bounds"].values():
        if bounds is not None:
            x, y, width, height = bounds
            assert 0 <= x and x + width <= 1
            assert 0 <= y and y + height <= 1
    footer = [Bbox.from_bounds(*bounds) for bounds in chart.layout["footer_bounds"].values()
              if bounds is not None]
    for index, first in enumerate(footer):
        assert first.x0 >= 0 and first.x1 <= 1 and first.y0 >= 0 and first.y1 <= 1
        assert all(not first.overlaps(second) for second in footer[index + 1:])


@pytest.mark.parametrize("extension", ["png", "svg", "pdf"])
def test_exports(extension, tmp_path):
    chart = px.map({"Gujarat": 1, "Kerala": 2}, show_labels=False)
    path = chart.save(tmp_path / f"map.{extension}", dpi=72)
    assert path.stat().st_size > 500


def test_region_guard_and_numeric_validation():
    with pytest.raises(ValueError, match="india"):
        px.map({"Goa": 1}, region="world")
    with pytest.raises(ValueError, match="finite"):
        px.map({"Goa": float("inf")}, kind="numeric")


def _categorical_input(count: int, *, reverse: bool = False) -> dict[str, str]:
    names = list(load_india_adm1()["name"])
    assert count <= len(names)
    items = [(names[index], f"Category {index:02d}") for index in range(count)]
    if reverse:
        items.reverse()
    return dict(items)


@pytest.mark.parametrize(("theme_name", "base_theme"), [("editorial", EDITORIAL), ("midnight", MIDNIGHT)])
@pytest.mark.parametrize("count", [1, 5, 8])
def test_builtin_palette_preserved_up_to_eight_categories(theme_name, base_theme, count):
    data = _categorical_input(count)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(data, theme=theme_name, kind="categorical", show_labels=False)
    assert not caught
    expected = {f"Category {i:02d}": base_theme.palette[i] for i in range(count)}
    assert chart.category_colors == expected


@pytest.mark.parametrize(("theme_name", "base_theme", "missing_hex"), [
    ("editorial", EDITORIAL, MISSING_LIGHT),
    ("midnight", MIDNIGHT, MISSING_DARK),
])
def test_curated_overflow_categories_are_unique_distinct_and_silent(theme_name, base_theme, missing_hex):
    data = _categorical_input(12)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(data, theme=theme_name, kind="categorical", show_labels=False)
    assert not caught
    colors = list(chart.category_colors.values())
    assert len(set(colors)) == 12
    assert colors[:8] == list(base_theme.palette)
    missing_lab = _hex_to_lab(missing_hex)
    for overflow_index in range(8, 12):
        overflow_lab = _hex_to_lab(colors[overflow_index])
        assert _lab_distance(overflow_lab, missing_lab) >= 40.0
        for other_index, other_hex in enumerate(colors):
            if other_index == overflow_index:
                continue
            assert _lab_distance(overflow_lab, _hex_to_lab(other_hex)) >= 18.0


@pytest.mark.parametrize(("theme_name", "missing_hex"), [
    ("editorial", MISSING_LIGHT),
    ("midnight", MISSING_DARK),
])
@pytest.mark.parametrize("count", [16, 36])
def test_high_cardinality_warns_and_generates_unique_deterministic_colors(theme_name, missing_hex, count):
    data = _categorical_input(count)
    reversed_data = _categorical_input(count, reverse=True)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(data, theme=theme_name, kind="categorical", show_labels=False)
    with warnings.catch_warnings(record=True) as caught_rev:
        warnings.simplefilter("always")
        chart_rev = px.map(reversed_data, theme=theme_name, kind="categorical", show_labels=False)
    assert any(issubclass(item.category, UserWarning) and "12 curated" in str(item.message) for item in caught)
    assert any(issubclass(item.category, UserWarning) and "12 curated" in str(item.message) for item in caught_rev)
    assert chart.category_colors == chart_rev.category_colors
    colors = list(chart.category_colors.values())
    assert len(set(colors)) == count
    assert all(mcolors.is_color_like(color) and color.startswith("#") and len(color) == 7 for color in colors)
    assert missing_hex.upper() not in {color.upper() for color in colors}


def test_scenario_09_style_nine_categories_and_input_order_invariance():
    names = list(load_india_adm1()["name"])
    labels = [
        "Central network", "Coastal network", "Eastern network",
        "Island network", "Metro network", "Mountain network",
        "Northern network", "Southern network", "Western network",
    ]
    forward = {names[i]: labels[i] for i in range(9)}
    backward = dict(reversed(list(forward.items())))
    for theme_name in ("editorial", "midnight"):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            chart_a = px.map(forward, theme=theme_name, kind="categorical", show_labels=False)
            chart_b = px.map(backward, theme=theme_name, kind="categorical", show_labels=False)
        assert not caught
        assert chart_a.category_colors == chart_b.category_colors
        assert chart_a.category_colors["Central network"] != chart_a.category_colors["Western network"]
        assert len(set(chart_a.category_colors.values())) == 9


def test_custom_theme_handles_empty_invalid_and_duplicate_palettes():
    data = _categorical_input(3)
    empty = Theme("custom-empty", "#FAF9F6", "#202329", "#6E737B", "#FFFFFF", (), 0.44)
    with pytest.raises(ValueError, match="empty"):
        px.map(data, theme=empty, kind="categorical", show_labels=False)

    for bad_entry in ("not-a-color", None, True, 123):
        invalid = Theme("custom-bad", "#FAF9F6", "#202329", "#6E737B", "#FFFFFF", ("#315F78", bad_entry), 0.44)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="Invalid palette color"):
            px.map(data, theme=invalid, kind="categorical", show_labels=False)

    duped = Theme(
        "custom-duped", "#FAF9F6", "#202329", "#6E737B", "#FFFFFF",
        ("#315f78", "#315F78", "#C96F55"), 0.44,
    )
    with warnings.catch_warnings(record=True) as caught_fit:
        warnings.simplefilter("always")
        chart_fit = px.map(_categorical_input(2), theme=duped, kind="categorical", show_labels=False)
    assert not caught_fit
    assert list(chart_fit.category_colors.values()) == ["#315F78", "#C96F55"]

    with warnings.catch_warnings(record=True) as caught_overflow:
        warnings.simplefilter("always")
        chart_overflow = px.map(data, theme=duped, kind="categorical", show_labels=False)
    assert any(issubclass(item.category, UserWarning) and "custom theme" in str(item.message) for item in caught_overflow)
    assert len(set(chart_overflow.category_colors.values())) == 3
    assert list(chart_overflow.category_colors.values())[:2] == ["#315F78", "#C96F55"]


def test_custom_theme_reusing_builtin_name_is_treated_as_custom():
    custom_editorial = Theme(
        "editorial", "#FAF9F6", "#202329", "#6E737B", "#FFFFFF",
        ("#112233", "#445566"), 0.44,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(_categorical_input(3), theme=custom_editorial, kind="categorical", show_labels=False)
    assert any(issubclass(item.category, UserWarning) and "custom theme" in str(item.message) for item in caught)
    assert len(set(chart.category_colors.values())) == 3


@pytest.mark.parametrize("theme_name", ["editorial", "midnight"])
def test_rendered_legend_and_polygon_colors_match_category_colors(theme_name):
    data = _categorical_input(9)
    chart = px.map(data, theme=theme_name, kind="categorical", show_labels=False)
    category_legend = chart.figure.legends[0]
    for handle, text in zip(category_legend.legend_handles, category_legend.get_texts()):
        label = text.get_text()
        expected = mcolors.to_rgba(chart.category_colors[label])
        assert mcolors.to_rgba(handle.get_facecolor()) == pytest.approx(expected)

    collection = chart.figure.axes[0].collections[0]
    facecolors = collection.get_facecolors()
    cursor = 0
    for row in chart.boundaries.itertuples():
        part_count = 1 if row.geometry.geom_type == "Polygon" else len(row.geometry.geoms)
        value = chart.data.get(row.name)
        if value is not None:
            expected = mcolors.to_rgba(chart.category_colors[value])
            for offset in range(part_count):
                assert tuple(facecolors[cursor + offset]) == pytest.approx(expected)
        cursor += part_count


def _scenario_09_dataset() -> dict:
    path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_09_india_categories.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_no_callout_or_leader_legend_collision(chart) -> None:
    fig = chart.figure
    ax = fig.axes[0]
    fig.canvas.draw()
    inv = fig.transFigure.inverted()
    map_bounds = Bbox.from_bounds(*chart.layout["map_bounds"])
    guide_fig = Bbox.from_bounds(*chart.layout["guide_bounds"])
    guide_px = guide_fig.transformed(fig.transFigure)
    guide_poly = box(guide_px.x0, guide_px.y0, guide_px.x1, guide_px.y1)
    assert 0.0 <= guide_fig.x0 and guide_fig.x1 <= 1.0
    assert 0.0 <= guide_fig.y0 and guide_fig.y1 <= 1.0
    for label in chart.layout["labels"]:
        if label.placement != "callout" or label.leader is None:
            continue
        label_px = Bbox.from_bounds(*label.bounds)
        label_fig = label_px.transformed(inv)
        leader_px = [tuple(ax.transData.transform(vertex)) for vertex in label.leader]
        assert not label_px.overlaps(guide_px), f"{label.name} bbox overlaps legend"
        assert not LineString(leader_px).intersects(guide_poly), f"{label.name} leader intersects legend"
        if label_fig.x0 > map_bounds.x0 + map_bounds.width * 0.5 and label_fig.y1 >= guide_fig.y0 and label_fig.y0 <= guide_fig.y1:
            assert guide_fig.x0 - label_fig.x1 > 0.01


@pytest.mark.parametrize("theme_name", ["editorial", "midnight"])
@pytest.mark.parametrize("figsize", [(5.4, 5.4), (9.5, 9.5), (10, 9), (10, 7.5), (12.8, 7.2)])
def test_categorical_callouts_and_leaders_clear_legend(theme_name, figsize):
    dataset = _scenario_09_dataset()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(
            dataset["values"], kind="categorical", theme=theme_name,
            title=dataset["title"], subtitle=dataset["subtitle"],
            source=dataset["source"], figsize=figsize,
        )
    assert not caught
    _assert_no_callout_or_leader_legend_collision(chart)
    if figsize in {(9.5, 9.5), (10, 9)}:
        callouts = [label for label in chart.layout["labels"] if label.placement == "callout"]
        assert len(callouts) >= 9
    if figsize == (10, 9):
        # Baseline pre-GEO-1 map axes height on (10, 9) was 0.792; keep >= 88%.
        assert chart.layout["map_bounds"][3] >= 0.792 * 0.88


def test_long_category_labels_stay_inside_figure_without_collisions():
    dataset = _scenario_09_dataset()
    long_values = {region: f"Very long {label} label" for region, label in dataset["values"].items()}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(long_values, kind="categorical", title=dataset["title"], figsize=(10, 9))
    assert not caught
    _assert_no_callout_or_leader_legend_collision(chart)
    callouts = [label for label in chart.layout["labels"] if label.placement == "callout"]
    assert len(callouts) >= 9


def test_extreme_legend_dimensions_emit_informative_warnings():
    names = list(load_india_adm1()["name"])
    # Too tall vertically (30 categories on short figure).
    tall_values = {names[i]: f"Cat {i:02d}" for i in range(30)}
    with warnings.catch_warnings(record=True) as caught_tall:
        warnings.simplefilter("always")
        px.map(tall_values, kind="categorical", figsize=(10, 5.2), show_labels=False)
    assert any(issubclass(item.category, UserWarning) and "vertical figure bounds" in str(item.message) for item in caught_tall)

    # Too wide horizontally (extreme single-line category name on narrow figure).
    wide_values = {
        "Goa": (
            "Extraordinarily long fictional regional operating network classification "
            "label deliberately exceeding the full horizontal canvas width for overflow testing"
        ),
        "Kerala": "Other",
    }
    with warnings.catch_warnings(record=True) as caught_wide:
        warnings.simplefilter("always")
        px.map(wide_values, kind="categorical", figsize=(5.4, 5.4), show_labels=False)
    assert any(issubclass(item.category, UserWarning) and "available figure width" in str(item.message) for item in caught_wide)
    assert any(issubclass(item.category, UserWarning) and "minimum map width" in str(item.message) for item in caught_wide)


def test_non_colliding_and_numeric_layouts_are_preserved():
    dataset = _scenario_09_dataset()
    landscape = px.map(dataset["values"], kind="categorical", figsize=(12.8, 7.2), title=dataset["title"])
    mx, my, mw, mh = landscape.layout["map_bounds"]
    assert 0.02 <= mx <= 0.25 and mw >= 0.45 and mh == pytest.approx(0.82, abs=1e-3)
    gx, gy, gw, gh = landscape.layout["guide_bounds"]
    # Legend stays anchored near the default landscape slot (0.79 + small legend padding),
    # fully contained inside the figure, clear of the map axes and all callouts/leaders.
    assert 0.79 <= gx <= 0.81
    assert gx >= mx + mw
    assert gx + gw <= 1.0 and 0.0 <= gy and gy + gh <= 1.0
    assert abs((gy + gh / 2) - 0.52) < 0.01
    _assert_no_callout_or_leader_legend_collision(landscape)

    four_three = px.map(dataset["values"], kind="categorical", figsize=(10, 7.5), title=dataset["title"])
    fmx, fmy, fmw, fmh = four_three.layout["map_bounds"]
    assert 0.02 <= fmx <= 0.15 and fmw >= 0.60 and fmh == pytest.approx(0.82, abs=1e-3)
    fx, fy, fw, fh = four_three.layout["guide_bounds"]
    assert 0.80 <= fx <= 0.82
    assert fx >= fmx + fmw
    assert fx + fw <= 1.0 and 0.0 <= fy and fy + fh <= 1.0
    assert abs((fy + fh / 2) - 0.52) < 0.01
    _assert_no_callout_or_leader_legend_collision(four_three)

    numeric_path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_08_india_indicator.json"
    numeric_ds = json.loads(numeric_path.read_text(encoding="utf-8"))
    numeric_wide = px.map(numeric_ds["values"], kind="numeric", figsize=(12.8, 7.2), unit=numeric_ds.get("unit"))
    nmx, nmy, nmw, nmh = numeric_wide.layout["map_bounds"]
    assert 0.02 <= nmx <= 0.25 and nmw >= 0.45 and nmh == pytest.approx(0.82, abs=1e-3)
    assert numeric_wide.layout["guide_bounds"] == pytest.approx((0.825, 0.27, 0.018, 0.45), abs=1e-4)


@pytest.mark.parametrize("count", [2, 9, 12])
def test_categorical_layout_bounds_are_deterministic_across_input_order(count):
    names = list(load_india_adm1()["name"])
    forward = {names[i]: f"Group {i % count:02d}" for i in range(len(names))}
    backward = dict(reversed(list(forward.items())))
    a = px.map(forward, kind="categorical", figsize=(10, 9))
    b = px.map(backward, kind="categorical", figsize=(10, 9))
    assert a.layout["map_bounds"] == pytest.approx(b.layout["map_bounds"], abs=1e-6)
    assert a.layout["guide_bounds"] == pytest.approx(b.layout["guide_bounds"], abs=1e-6)
    assert [(item.name, item.placement) for item in a.layout["labels"]] == [
        (item.name, item.placement) for item in b.layout["labels"]
    ]
    _assert_no_callout_or_leader_legend_collision(a)


@pytest.mark.parametrize("extension", ["png", "svg", "pdf"])
def test_scenario_09_exports_with_legend_clearance(extension, tmp_path):
    dataset = _scenario_09_dataset()
    chart = px.map(
        dataset["values"], kind="categorical", theme="editorial",
        title=dataset["title"], subtitle=dataset["subtitle"],
        source=dataset["source"], figsize=(10, 9),
    )
    path = chart.save(tmp_path / f"scenario_09.{extension}", dpi=150)
    assert path.stat().st_size > 1000


def test_contrast_selects_higher_wcag_ratio_for_dark_light_midtone_and_boundary():
    # Exact dark, light, mid-tones that previously broke under L < 0.40, and missing fills.
    samples = [
        ("#081D58", LIGHT_INK),   # very dark
        ("#315F78", LIGHT_INK),   # dark steel blue
        ("#C96F55", DARK_INK),    # terracotta (L=0.244, crD=4.52 > crW=3.57)
        ("#5C8F7B", DARK_INK),    # sage (L=0.234, crD=4.35 > crW=3.70)
        ("#4D898C", DARK_INK),    # teal (L=0.214, crD=4.05 > crW=3.98)
        ("#B85F70", DARK_INK),    # rose (L=0.195, crD=4.60 > crW=4.28 with #0B0E13)
        ("#D0A13A", DARK_INK),    # ochre (L=0.392, crD=6.79 > crW=2.38)
        ("#8E8C3B", DARK_INK),    # editorial olive overflow (L=0.248, crD=4.58 > crW=3.52)
        ("#EF8354", DARK_INK),    # midnight coral (L=0.352, crD=6.18 > crW=2.61)
        ("#9B8AFB", DARK_INK),    # midnight violet (L=0.321, crD=5.70 > crW=2.83)
        ("#2498C1", DARK_INK),    # YlGnBu stop (L=0.267, crD=4.86 > crW=3.31)
        (MISSING_LIGHT, DARK_INK),
        (MISSING_DARK, LIGHT_INK),
    ]
    for fill, expected in samples:
        chosen = _contrast(fill)
        assert chosen == expected, f"{fill}: expected {expected}, got {chosen}"
        assert _contrast_ratio(fill, chosen) >= _contrast_ratio(fill, DARK_INK if chosen == LIGHT_INK else LIGHT_INK)


def test_contrast_boundary_and_alpha_compositing():
    # Equal-contrast crossover between #FFFFFF and #18222B is L ~ 0.2115.
    # Check a dark gray just below and a light gray just above.
    # Crossover between #FFFFFF (L=1.0) and #0B0E13 (L=0.0034) is L ~ 0.1868.
    assert _contrast((0.46, 0.46, 0.46)) == LIGHT_INK   # L ~ 0.178 < 0.1868
    assert _contrast((0.48, 0.48, 0.48)) == DARK_INK    # L ~ 0.195 > 0.1868

    # Translucent mid-gray over light vs dark backdrop flips chosen text color.
    translucent = (0.5, 0.5, 0.5, 0.5)
    assert _contrast(translucent, background=EDITORIAL.background) == DARK_INK
    assert _contrast(translucent, background=MIDNIGHT.background) == LIGHT_INK
    assert _composite_rgb(translucent, EDITORIAL.background) != _composite_rgb(translucent, MIDNIGHT.background)


def test_builtin_palettes_report_optimal_choice_and_sub_aa_cases():
    ed_all = list(EDITORIAL.palette) + list(_EDITORIAL_OVERFLOW) + [MISSING_LIGHT]
    mid_all = list(MIDNIGHT.palette) + list(_MIDNIGHT_OVERFLOW) + [MISSING_DARK]
    ed_under_aa = []
    for fill in ed_all:
        ink = _contrast(fill, EDITORIAL.background)
        other = DARK_INK if ink == LIGHT_INK else LIGHT_INK
        best_ratio = _contrast_ratio(fill, ink)
        assert best_ratio >= _contrast_ratio(fill, other)
        if best_ratio < 4.5:
            ed_under_aa.append(fill)
    # With DARK_INK='#0B0E13' and LIGHT_INK='#FFFFFF', every built-in Editorial
    # color (including overflow and missing fill) achieves >= 4.5:1 WCAG AA contrast.
    assert not ed_under_aa

    for fill in mid_all:
        ink = _contrast(fill, MIDNIGHT.background)
        other = DARK_INK if ink == LIGHT_INK else LIGHT_INK
        assert _contrast_ratio(fill, ink) >= _contrast_ratio(fill, other)
        assert _contrast_ratio(fill, ink) >= 4.5


@pytest.mark.parametrize("theme_name", ["editorial", "midnight"])
def test_rendered_internal_labels_use_max_contrast_ink_and_opaque_halo(theme_name):
    dataset = _scenario_09_dataset()
    chart = px.map(dataset["values"], kind="categorical", theme=theme_name, figsize=(10, 9))
    ax = chart.figure.axes[0]
    theme = EDITORIAL if theme_name == "editorial" else MIDNIGHT
    internal_names = {item.name for item in chart.layout["labels"] if item.placement == "internal"}
    internal_texts = [t for t in ax.texts if t.get_text() in internal_names]
    assert internal_texts
    for artist in internal_texts:
        region = artist.get_text()
        fill = chart.category_colors[chart.data[region]]
        expected_ink = _contrast(fill, theme.background)
        assert mcolors.to_hex(artist.get_color()).upper() == expected_ink
        effects = artist.get_path_effects()
        assert effects and len(effects) == 1
        stroke_fg = effects[0]._gc["foreground"]
        assert tuple(mcolors.to_rgba(stroke_fg)) == pytest.approx(mcolors.to_rgba(fill))


def test_rendered_numeric_labels_use_max_contrast_ink():
    numeric_path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_08_india_indicator.json"
    dataset = json.loads(numeric_path.read_text(encoding="utf-8"))
    for theme_name in ("editorial", "midnight"):
        chart = px.map(dataset["values"], kind="numeric", theme=theme_name, figsize=(9.5, 9.5))
        ax = chart.figure.axes[0]
        collection = ax.collections[0]
        facecolors = collection.get_facecolors()
        region_colors = {}
        cursor = 0
        for row in chart.boundaries.itertuples():
            part_count = 1 if row.geometry.geom_type == "Polygon" else len(row.geometry.geoms)
            region_colors[row.name] = facecolors[cursor]
            cursor += part_count
        theme = EDITORIAL if theme_name == "editorial" else MIDNIGHT
        internal_names = {item.name for item in chart.layout["labels"] if item.placement == "internal"}
        internal_texts = [t for t in ax.texts if t.get_text() in internal_names]
        assert internal_texts
        for artist in internal_texts:
            expected_ink = _contrast(region_colors[artist.get_text()], theme.background)
            assert mcolors.to_hex(artist.get_color()).upper() == expected_ink
            assert expected_ink in {LIGHT_INK, DARK_INK}


def _assert_no_callout_or_leader_colorbar_collision(chart) -> None:
    fig = chart.figure
    ax = fig.axes[0]
    cax = fig.axes[1]
    fig.canvas.draw()
    inv = fig.transFigure.inverted()
    map_bounds = Bbox.from_bounds(*chart.layout["map_bounds"])
    tight_px = _colorbar_footprint_px(fig, cax)
    tight_fig = tight_px.transformed(inv)
    tight_poly = box(tight_px.x0, tight_px.y0, tight_px.x1, tight_px.y1)
    assert 0.0 <= tight_fig.x0 and tight_fig.x1 <= 1.0
    assert 0.0 <= tight_fig.y0 and tight_fig.y1 <= 1.0
    for label in chart.layout["labels"]:
        if label.placement != "callout" or label.leader is None:
            continue
        label_px = Bbox.from_bounds(*label.bounds)
        label_fig = label_px.transformed(inv)
        leader_px = [tuple(ax.transData.transform(vertex)) for vertex in label.leader]
        assert not label_px.overlaps(tight_px), f"{label.name} bbox overlaps colorbar footprint"
        assert not LineString(leader_px).intersects(tight_poly), f"{label.name} leader intersects colorbar footprint"
        if label_fig.x0 > map_bounds.x0 + map_bounds.width * 0.5 and label_fig.y1 >= tight_fig.y0 and label_fig.y0 <= tight_fig.y1:
            assert tight_fig.x0 - label_fig.x1 > 0.01


@pytest.mark.parametrize("theme_name", ["editorial", "midnight"])
@pytest.mark.parametrize("figsize", [(5.4, 5.4), (9.5, 9.5), (10, 9), (10, 7.5), (12.8, 7.2)])
def test_numeric_callouts_and_leaders_clear_colorbar_footprint(theme_name, figsize):
    numeric_path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_08_india_indicator.json"
    dataset = json.loads(numeric_path.read_text(encoding="utf-8"))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(
            dataset["values"], kind="numeric", theme=theme_name,
            title=dataset["title"], subtitle=dataset["subtitle"],
            source=dataset["source"], unit=dataset.get("unit"), figsize=figsize,
        )
    assert not caught
    _assert_no_callout_or_leader_colorbar_collision(chart)
    if figsize in {(9.5, 9.5), (10, 9)}:
        callouts = [label for label in chart.layout["labels"] if label.placement == "callout"]
        assert len(callouts) >= 9
    if figsize == (9.5, 9.5):
        # Baseline pre-GEO-3 height on (9.5, 9.5) was 0.7392; keep >= 92%.
        assert chart.layout["map_bounds"][3] >= 0.7392 * 0.92


@pytest.mark.parametrize(("scale", "offset", "unit"), [
    (1_000_000.0, 0.0, "INR million"),       # triggers scientific offset text extending left of bar
    (10_000.0, -50.0, "YoY delta (units)"),  # negative values + long unit title
])
def test_numeric_extreme_ranges_and_long_units_clear_colorbar(scale, offset, unit):
    numeric_path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_08_india_indicator.json"
    dataset = json.loads(numeric_path.read_text(encoding="utf-8"))
    values = {region: (val + offset) * scale for region, val in dataset["values"].items()}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(values, kind="numeric", figsize=(9.5, 9.5), unit=unit)
    assert not caught
    _assert_no_callout_or_leader_colorbar_collision(chart)
    assert len([label for label in chart.layout["labels"] if label.placement == "callout"]) >= 9


@pytest.mark.parametrize("extension", ["png", "svg", "pdf"])
def test_scenario_08_exports_with_colorbar_clearance(extension, tmp_path):
    numeric_path = Path(__file__).resolve().parents[1] / "playground" / "datasets" / "scenario_08_india_indicator.json"
    dataset = json.loads(numeric_path.read_text(encoding="utf-8"))
    chart = px.map(
        dataset["values"], kind="numeric", theme="editorial",
        title=dataset["title"], subtitle=dataset["subtitle"],
        source=dataset["source"], unit=dataset.get("unit"), figsize=(9.5, 9.5),
    )
    path = chart.save(tmp_path / f"scenario_08.{extension}", dpi=150)
    assert path.stat().st_size > 1000


def test_map_validation_errors_do_not_leak_figures():
    plt.close("all")
    assert not plt.get_fignums()
    with pytest.raises(ValueError, match="vmin must not exceed vmax"):
        px.map({"Goa": 1, "Kerala": 5}, kind="numeric", vmin=10, vmax=5, show_labels=False)
    with pytest.raises(ValueError, match="center must fall strictly"):
        px.map({"Goa": 1, "Kerala": 5}, kind="numeric", center=99, show_labels=False)
    with pytest.raises(KeyError):
        px.map({"Goa": 1, "Kerala": 5}, kind="numeric", cmap="not_a_real_cmap", show_labels=False)
    assert not plt.get_fignums()


@pytest.mark.parametrize("kind", [None, "numeric", "categorical"])
def test_map_rejects_boolean_values_consistently(kind):
    with pytest.raises(TypeError, match="boolean"):
        px.map({"Goa": True, "Kerala": False}, kind=kind, show_labels=False)


def test_unsupported_region_error_has_no_internal_phase_text():
    with pytest.raises(ValueError, match="Only region='india'") as exc_info:
        px.map({"Goa": 1}, region="usa", show_labels=False)
    assert "phase" not in str(exc_info.value).casefold()


def _assert_stage1_label_invariants(chart, *, expected_count: int) -> None:
    from shapely.geometry import LineString, MultiPolygon, Polygon, box

    fig = chart.figure
    ax = fig.axes[0]
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    inv_data = ax.transData.inverted()
    labels = chart.layout["labels"]
    assert len(labels) == expected_count

    geom_by_name = {row.name: row.geometry for row in chart.boundaries.itertuples()}
    halo_px = renderer.points_to_pixels(0.9)
    raw_boxes = []
    leaders = []
    for lb in labels:
        assert lb.value_bounds is not None, f"{lb.name} is missing its value/category label"
        nb = Bbox.from_bounds(*lb.name_bounds)
        vb = Bbox.from_bounds(*lb.value_bounds)
        ub = Bbox.union([nb, vb])
        raw_boxes.append((lb.name, ub))
        assert ub.x0 >= fig.bbox.x0 + 1 and ub.x1 <= fig.bbox.x1 - 1
        assert ub.y0 >= fig.bbox.y0 + 1 and ub.y1 <= fig.bbox.y1 - 1
        if lb.placement == "internal":
            geom = geom_by_name[lb.name]
            largest = geom if isinstance(geom, Polygon) else max(geom.geoms, key=lambda p: p.area)
            padded = Bbox.from_extents(ub.x0 - halo_px, ub.y0 - halo_px, ub.x1 + halo_px, ub.y1 + halo_px)
            d = padded.transformed(inv_data)
            assert largest.covers(box(d.x0, d.y0, d.x1, d.y1)), f"{lb.name} internal label exceeds polygon"
        elif lb.leader is not None:
            pts = [tuple(ax.transData.transform(v)) for v in lb.leader]
            leaders.append((lb.name, LineString(pts)))

    for i in range(len(raw_boxes)):
        for j in range(i + 1, len(raw_boxes)):
            assert not raw_boxes[i][1].overlaps(raw_boxes[j][1]), (
                f"Label overlap between {raw_boxes[i][0]} and {raw_boxes[j][0]}"
            )
    for i in range(len(leaders)):
        for j in range(i + 1, len(leaders)):
            assert not leaders[i][1].intersects(leaders[j][1]), (
                f"Leader crossing between {leaders[i][0]} and {leaders[j][0]}"
            )

    for src in (chart.layout["header_bounds"], chart.layout["footer_bounds"]):
        for key, rect in src.items():
            if rect is None:
                continue
            hb = Bbox.from_bounds(
                rect[0] * fig.bbox.width, rect[1] * fig.bbox.height,
                rect[2] * fig.bbox.width, rect[3] * fig.bbox.height,
            )
            for name, ub in raw_boxes:
                assert not ub.overlaps(hb), f"{name} overlaps {key}"


@pytest.mark.parametrize("theme_name", ["editorial", "midnight"])
@pytest.mark.parametrize(("kind", "figsize"), [
    ("numeric", (14.0, 9.8)),
    ("categorical", (14.8, 10.0)),
    ("numeric", (11.6, 11.6)),
    ("numeric", (10.5, 13.0)),
])
def test_label_mode_all_places_all_36_regions_cleanly(theme_name, kind, figsize):
    if kind == "numeric":
        names = list(load_india_adm1()["name"])
        values = {name: 18 + ((idx * 23) % 81) for idx, name in enumerate(names)}
        kwargs = {"unit": "index"}
    else:
        values = _scenario_09_dataset()["values"]
        kwargs = {}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(
            values, kind=kind, label_mode="all", theme=theme_name,
            title="All 36 regions", subtitle="Complete-label verification",
            source="Illustrative synthetic data", figsize=figsize, **kwargs,
        )
    assert not caught
    _assert_stage1_label_invariants(chart, expected_count=36)


def test_label_mode_all_compact_warns_actionably_without_header_overlap():
    names = list(load_india_adm1()["name"])
    values = {name: 18 + ((idx * 23) % 81) for idx, name in enumerate(names)}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        chart = px.map(
            values, kind="numeric", label_mode="all", unit="index",
            title="Compact figure test", subtitle="Expected warning",
            figsize=(5.4, 5.4),
        )
    messages = [str(item.message) for item in caught if issubclass(item.category, UserWarning)]
    assert any("label_mode='all'" in msg and "recommended" in msg and "figsize" in msg for msg in messages)
    _assert_stage1_label_invariants(chart, expected_count=len(chart.layout["labels"]))
    assert len(chart.layout["labels"]) < 36


def test_label_mode_validation_and_show_labels_override():
    with pytest.raises(ValueError, match="label_mode"):
        px.map({"Goa": 1}, kind="numeric", label_mode="invalid")
    chart = px.map({"Goa": 1}, kind="numeric", label_mode="all", show_labels=False)
    assert chart.layout["labels"] == []


def test_boundary_metadata_matches_corrected_upstream_provenance():
    from pix.geo_data import BOUNDARY_VERSION

    assert "2023-01-19" in BOUNDARY_VERSION
    assert "2023-12-12" in BOUNDARY_VERSION
    assert "IND-ADM1-1811400" in BOUNDARY_VERSION
    chart = px.map({"Goa": 1}, kind="numeric", show_labels=False)
    texts = [artist.get_text() for artist in chart.figure.texts]
    assert any("source updated 2023-01-19; build 2023-12-12" in text for text in texts)
    assert not any("2011 boundary" in text for text in texts)
