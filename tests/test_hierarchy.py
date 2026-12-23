from pathlib import Path
import warnings

import matplotlib
import matplotlib.pyplot as plt
import pytest

matplotlib.use("Agg")

import pix as px
from pix.hierarchy_layout import build_hierarchy, sunburst_layout, treemap_layout


NORTHSTAR_ROWS = [
    ("company", None, "Northstar Group", 0),
    ("platforms", "company", "Digital Platforms", 0),
    ("services", "company", "Business Services", 0),
    ("consumer", "company", "Consumer Products", 0),
    ("cloud", "platforms", "Cloud Infrastructure", 0),
    ("data", "platforms", "Data Products", 0),
    ("advisory", "services", "Advisory", 0),
    ("delivery", "services", "Managed Delivery", 0),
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


def northstar_arguments():
    return {
        "ids": [row[0] for row in NORTHSTAR_ROWS],
        "parents": [row[1] for row in NORTHSTAR_ROWS],
        "labels": [row[2] for row in NORTHSTAR_ROWS],
        "values": [row[3] for row in NORTHSTAR_ROWS],
        "value_format": lambda amount: f"${amount:,.0f}M",
    }


@pytest.fixture(autouse=True)
def close_hierarchy_figures():
    yield
    plt.close("all")


def sample_tree(value_mode="leaf"):
    values = [0, 0, 0, 4, 6, 10] if value_mode == "leaf" else [20, 10, 10, 4, 6, 10]
    return build_hierarchy(
        ["root", "a", "b", "a1", "a2", "b1"],
        ["Root", "Group", "Group", "One", "Two", "One"],
        [None, "root", "root", "a", "a", "b"],
        values,
        value_mode=value_mode,
    )


def test_parent_child_construction_and_duplicate_labels():
    tree = sample_tree()
    assert [child.id for child in tree.by_id["root"].children] == ["a", "b"]
    assert tree.by_id["a"].label == tree.by_id["b"].label == "Group"
    assert tree.by_id["a1"].is_leaf
    assert not tree.by_id["a"].is_leaf
    assert tree.max_depth == 2


def test_duplicate_ids_are_rejected():
    with pytest.raises(ValueError, match="Duplicate node ID"):
        build_hierarchy(["x", "x"], ["A", "B"], [None, None], [1, 2])


def test_orphan_is_rejected():
    with pytest.raises(ValueError, match="Orphan"):
        build_hierarchy(["x"], ["A"], ["missing"], [1])


def test_cycle_is_rejected():
    with pytest.raises(ValueError, match="Cycle"):
        build_hierarchy(["a", "b", "c"], ["A", "B", "C"], ["c", "a", "b"], [0, 0, 1])


def test_multiple_roots_use_hidden_synthetic_root():
    tree = build_hierarchy(["a", "b"], ["A", "B"], [None, None], [2, 3])
    assert tree.display_root.synthetic
    assert tree.display_root.value == 5
    assert [node.id for node in tree.display_root.children] == ["a", "b"]
    layout = treemap_layout(tree)
    assert {rectangle.node_id for rectangle in layout.rectangles} == {"a", "b"}


def test_leaf_value_aggregation():
    tree = sample_tree()
    assert tree.by_id["a"].value == 10
    assert tree.by_id["b"].value == 10
    assert tree.by_id["root"].value == 20


def test_total_mode_and_parent_consistency():
    tree = sample_tree("total")
    assert tree.by_id["root"].value == 20
    with pytest.raises(ValueError, match="Parent total mismatch"):
        build_hierarchy(["r", "a", "b"], ["R", "A", "B"], [None, "r", "r"], [11, 4, 6], value_mode="total")


def test_leaf_mode_rejects_nonzero_internal_values():
    with pytest.raises(ValueError, match="leaf mode"):
        build_hierarchy(["r", "a"], ["R", "A"], [None, "r"], [1, 1])


def test_zero_nodes_are_retained_and_negative_rejected():
    tree = build_hierarchy(["r", "zero", "positive"], ["R", "Zero", "Positive"], [None, "r", "r"], [0, 0, 2])
    assert tree.by_id["zero"].value == 0
    assert "zero" not in {rectangle.node_id for rectangle in treemap_layout(tree).rectangles}
    with pytest.raises(ValueError, match="negative"):
        build_hierarchy(["x"], ["X"], [None], [-1])


def test_treemap_layout_is_deterministic_and_area_proportional():
    first = treemap_layout(sample_tree())
    second = treemap_layout(sample_tree())
    assert first.rectangles == second.rectangles
    top = {rectangle.node_id: rectangle for rectangle in first.rectangles if rectangle.parent_id == "root"}
    assert top["a"].area / top["b"].area == pytest.approx(1)
    leaves_a = [rectangle for rectangle in first.rectangles if rectangle.parent_id == "a"]
    areas = {rectangle.node_id: rectangle.area for rectangle in leaves_a}
    assert areas["a2"] / areas["a1"] == pytest.approx(1.5)


def test_sibling_rectangle_interiors_do_not_overlap():
    rectangles = treemap_layout(sample_tree()).rectangles
    for left_index, left in enumerate(rectangles):
        for right in rectangles[left_index + 1:]:
            if left.parent_id != right.parent_id:
                continue
            overlap_width = min(left.x + left.width, right.x + right.width) - max(left.x, right.x)
            overlap_height = min(left.y + left.height, right.y + right.height) - max(left.y, right.y)
            assert overlap_width <= 1e-12 or overlap_height <= 1e-12


def test_sunburst_angular_proportionality_and_determinism():
    first = sunburst_layout(sample_tree(), start_angle=90, clockwise=True)
    second = sunburst_layout(sample_tree(), start_angle=90, clockwise=True)
    assert first.sectors == second.sectors
    top = {sector.node_id: sector for sector in first.sectors if sector.ring == 0}
    assert top["a"].span == pytest.approx(180)
    assert top["b"].span == pytest.approx(180)
    children = {sector.node_id: sector for sector in first.sectors if sector.parent_id == "a"}
    assert children["a2"].span / children["a1"].span == pytest.approx(1.5)
    assert first.ring_boundaries[0] == pytest.approx(first.inner_radius)
    assert first.ring_boundaries[-1] == pytest.approx(1.0)
    assert all(left < right for left, right in zip(first.ring_boundaries, first.ring_boundaries[1:]))


def test_public_api_and_all_exports(tmp_path: Path):
    chart = px.hierarchy(
        ids=["r", "a", "b"], labels=["Root", "A", "B"],
        parents=[None, "r", "r"], values=[0, 4, 6],
        type="treemap", title="Test",
    )
    assert chart.type == "treemap"
    assert chart.figure is chart.fig
    for suffix in ("png", "svg", "pdf"):
        output = tmp_path / f"hierarchy.{suffix}"
        chart.save(output, dpi=72)
        assert output.exists() and output.stat().st_size > 100


def test_dataframe_input_and_sunburst():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({
        "id": ["r", "a"], "parent": [None, "r"],
        "label": ["Root", "A"], "value": [0, 5],
    })
    chart = px.hierarchy(frame, type="sunburst", theme="midnight")
    assert chart.type == "sunburst"
    assert chart.tree.by_id["r"].value == 5


@pytest.mark.parametrize(
    ("keyword", "option", "message"),
    [
        ("label_mode", "crowded", "label_mode"),
        ("detail", "maximum", "detail"),
        ("legend", "sometimes", "legend"),
        ("presentation", "poster", "presentation"),
        ("summary", "sometimes", "summary"),
        ("show_percentages", "sometimes", "show_percentages"),
    ],
)
def test_visual_option_validation(keyword, option, message):
    arguments = dict(ids=["r", "a"], labels=["Root", "A"], parents=[None, "r"], values=[0, 1])
    arguments[keyword] = option
    with pytest.raises(ValueError, match=message):
        px.hierarchy(**arguments)


def test_detail_changes_labels_not_geometry():
    ids = ["root", "group"] + [f"leaf_{index}" for index in range(18)]
    labels = ["Root", "Group"] + [f"Category {index}" for index in range(18)]
    parents = [None, "root"] + ["group"] * 18
    values = [0, 0] + list(range(18, 0, -1))
    counts = []
    layouts = []
    for detail in ("minimal", "balanced", "detailed"):
        chart = px.hierarchy(
            ids=ids, labels=labels, parents=parents, values=values,
            type="sunburst", detail=detail, figsize=(9, 8),
        )
        chart.figure.canvas.draw()
        counts.append(sum(getattr(text, "_pix_role", None) == "sector" for text in chart.figure.axes[0].texts))
        layouts.append(chart.layout.sectors)
    assert counts == sorted(counts)
    assert counts[0] < counts[-1]
    assert layouts[0] == layouts[1] == layouts[2]


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
@pytest.mark.parametrize("presentation", ["minimal", "editorial", "detailed"])
def test_new_presentations_preserve_story_geometry(chart_type, presentation):
    arguments = northstar_arguments()
    chart = px.hierarchy(**arguments, type=chart_type, presentation=presentation)
    story = px.hierarchy(**arguments, type=chart_type, presentation="story", summary=False)
    if chart_type == "treemap":
        assert chart.layout.rectangles == story.layout.rectangles
    else:
        assert chart.layout.sectors == story.layout.sectors
    assert not any(
        getattr(text, "_pix_role", None) == "summary_value"
        for text in chart.figure.texts
    )


def test_presentation_modes_control_default_density_without_changing_geometry():
    ids = ["root", "group"] + [f"leaf_{index}" for index in range(16)]
    labels = ["Root", "Group"] + [f"L{index}" for index in range(16)]
    parents = [None, "root"] + ["group"] * 16
    values = [0, 0] + [1] * 16
    counts = []
    layouts = []
    for presentation in ("minimal", "editorial", "detailed"):
        chart = px.hierarchy(
            ids=ids, labels=labels, parents=parents, values=values,
            type="sunburst", presentation=presentation, figsize=(9, 8),
        )
        counts.append(len(chart.figure.axes[0].texts))
        layouts.append(chart.layout.sectors)
    assert counts == sorted(counts)
    assert counts[0] < counts[-1]
    assert layouts[0] == layouts[1] == layouts[2]


def test_summary_panel_is_optional_and_story_alias_remains_compatible():
    arguments = northstar_arguments()
    editorial = px.hierarchy(**arguments, type="treemap", presentation="editorial")
    editorial_summary = px.hierarchy(
        **arguments, type="treemap", presentation="editorial", summary=True,
    )
    story = px.hierarchy(**arguments, type="treemap", presentation="story")

    def summary_values(chart):
        return [
            text for text in chart.figure.texts
            if getattr(text, "_pix_role", None) == "summary_value"
        ]

    assert not summary_values(editorial)
    assert summary_values(editorial_summary)
    assert summary_values(story)
    assert editorial.figure.axes[0].get_position().width > story.figure.axes[0].get_position().width


def test_new_presentation_percentage_defaults_are_informative_but_minimal_is_quiet():
    arguments = northstar_arguments()
    minimal = px.hierarchy(**arguments, type="treemap", presentation="minimal")
    editorial = px.hierarchy(**arguments, type="treemap", presentation="editorial")
    story = px.hierarchy(**arguments, type="treemap", presentation="story")

    def chart_percentages(chart):
        return [
            text for text in chart.figure.axes[0].texts
            if getattr(text, "_pix_role", None) == "primary_percentage"
        ]

    assert not chart_percentages(minimal)
    assert chart_percentages(editorial)
    assert not chart_percentages(story)


def test_label_mode_none_hides_labels_without_hiding_geometry():
    chart = px.hierarchy(
        ids=["r", "a", "b"], labels=["Root", "A", "B"],
        parents=[None, "r", "r"], values=[0, 4, 6],
        type="treemap", label_mode="none",
    )
    assert chart.layout.rectangles
    assert not any(hasattr(text, "_pix_region_patch") for text in chart.figure.axes[0].texts)


def test_story_presentation_preserves_geometry_and_reports_correct_percentages():
    arguments = dict(
        ids=["root", "a", "b", "a1", "b1"],
        labels=["Portfolio", "Alpha", "Beta", "A item", "B item"],
        parents=[None, "root", "root", "a", "b"],
        values=[0, 0, 0, 60, 40],
        show_percentages=True,
    )
    classic = px.hierarchy(**arguments, type="treemap", presentation="classic")
    story = px.hierarchy(**arguments, type="treemap", presentation="story")
    classic_top = {item.node_id: item for item in classic.layout.rectangles if item.parent_id == "root"}
    story_top = {item.node_id: item for item in story.layout.rectangles if item.parent_id == "root"}
    for node_id in ("a", "b"):
        assert story_top[node_id].area == pytest.approx(classic_top[node_id].area)
    percentages = {
        text._pix_node_id: text._pix_percentage
        for text in story.figure.texts
        if hasattr(text, "_pix_percentage")
    }
    assert percentages["a"] == pytest.approx(60)
    assert percentages["b"] == pytest.approx(40)

    classic_sunburst = px.hierarchy(**arguments, type="sunburst", presentation="classic")
    story_sunburst = px.hierarchy(**arguments, type="sunburst", presentation="story")
    assert story_sunburst.layout.sectors == classic_sunburst.layout.sectors
    panel_percentages = {
        text._pix_node_id: text._pix_percentage
        for text in story_sunburst.figure.texts
        if hasattr(text, "_pix_percentage")
    }
    assert panel_percentages == {"a": pytest.approx(60), "b": pytest.approx(40)}


def test_story_treemap_uses_full_proportional_geometry_at_every_leaf():
    chart = px.hierarchy(**northstar_arguments(), type="treemap", presentation="story")
    total = chart.tree.display_root.value
    rectangles = {rectangle.node_id: rectangle for rectangle in chart.layout.rectangles}
    for node in chart.tree.nodes:
        if node.is_leaf:
            assert rectangles[node.id].area == pytest.approx(node.value / total)


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_northstar_story_metrics_reconcile_across_chart_and_panel(chart_type):
    chart = px.hierarchy(
        **northstar_arguments(), type=chart_type, presentation="story",
        show_percentages=True, title="Northstar revenue",
    )
    assert chart.tree.display_root.value == pytest.approx(765)
    expected = {"platforms": 350, "services": 235, "consumer": 180}
    values = {
        text._pix_node_id: text._pix_value
        for text in chart.figure.texts + chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) in {"summary_value", "primary_metric"}
        and hasattr(text, "_pix_value")
    }
    percentages = {
        text._pix_node_id: text._pix_percentage
        for text in chart.figure.texts + chart.figure.axes[0].texts
        if hasattr(text, "_pix_percentage")
    }
    for node_id, value in expected.items():
        assert values[node_id] == pytest.approx(value)
        assert percentages[node_id] == pytest.approx(value / 765 * 100)


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_story_layout_is_deterministic(chart_type):
    first = px.hierarchy(**northstar_arguments(), type=chart_type, presentation="story", figsize=(11, 7.2))
    second = px.hierarchy(**northstar_arguments(), type=chart_type, presentation="story", figsize=(11, 7.2))
    if chart_type == "treemap":
        assert first.layout.rectangles == second.layout.rectangles
    else:
        assert first.layout.sectors == second.layout.sectors
    first_roles = [(text.get_text(), getattr(text, "_pix_role", None)) for text in first.figure.axes[0].texts]
    second_roles = [(text.get_text(), getattr(text, "_pix_role", None)) for text in second.figure.axes[0].texts]
    assert first_roles == second_roles


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_story_axis_labels_do_not_overlap(chart_type):
    chart = px.hierarchy(
        **northstar_arguments(), type=chart_type, presentation="story",
        show_percentages=True, title="Northstar revenue",
    )
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    texts = [text for text in chart.figure.axes[0].texts if text.get_text()]
    for index, left in enumerate(texts):
        left_bounds = left.get_window_extent(renderer)
        for right in texts[index + 1:]:
            right_bounds = right.get_window_extent(renderer)
            overlap_width = min(left_bounds.x1, right_bounds.x1) - max(left_bounds.x0, right_bounds.x0)
            overlap_height = min(left_bounds.y1, right_bounds.y1) - max(left_bounds.y0, right_bounds.y0)
            assert overlap_width <= 1 or overlap_height <= 1


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_story_long_names_and_small_categories_are_bounded(chart_type):
    arguments = northstar_arguments()
    arguments["labels"] = [
        "Northstar International Holdings" if label == "Northstar Group" else
        "Enterprise Intelligence and Automation Platforms" if label == "Digital Platforms" else
        "Customer Transformation and Advisory Services" if label == "Business Services" else label
        for label in arguments["labels"]
    ]
    chart = px.hierarchy(
        **arguments, type=chart_type, presentation="story", show_percentages=True,
        title="Long-name hierarchy", figsize=(9.4, 7.2),
    )
    _assert_rendered_labels_are_readable_and_bounded(chart)


def test_story_exports_png_svg_and_pdf(tmp_path: Path):
    for chart_type in ("treemap", "sunburst"):
        chart = px.hierarchy(**northstar_arguments(), type=chart_type, presentation="story")
        for suffix in ("png", "svg", "pdf"):
            output = tmp_path / f"story-{chart_type}.{suffix}"
            chart.save(output, dpi=72)
            assert output.exists() and output.stat().st_size > 500
        plt.close(chart.figure)


def test_story_treemap_primary_type_scales_and_has_no_backplates():
    chart = px.hierarchy(
        ids=["root", "large", "small", "large_leaf", "small_leaf"],
        labels=["Portfolio", "Large", "Small", "Repeated", "Repeated"],
        parents=[None, "root", "root", "large", "small"],
        values=[0, 0, 0, 95, 5],
        type="treemap", presentation="story", show_percentages=True,
        figsize=(10.5, 6.4),
    )
    primary = {
        text._pix_node_id: text
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_group"
    }
    assert primary["large"].get_fontsize() > primary["small"].get_fontsize()
    assert all(text.get_bbox_patch() is None for text in primary.values())
    metrics = [
        text for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) in {"primary_metric", "primary_percentage"}
    ]
    assert metrics
    assert all(text.get_bbox_patch() is None for text in metrics)


@pytest.mark.parametrize("theme", ["editorial", "midnight"])
@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_story_generalizes_across_themes_long_names_and_repeated_labels(theme, chart_type):
    chart = px.hierarchy(
        ids=["root", "dominant", "small", "d1", "d2", "d3", "s1", "s2"],
        labels=[
            "International Portfolio", "Enterprise Intelligence and Automation",
            "Small Category", "Repeated", "Repeated", "Long Operational Services Name",
            "Repeated", "Tail",
        ],
        parents=[None, "root", "root", "dominant", "dominant", "dominant", "small", "small"],
        values=[0, 0, 0, 72, 15, 8, 4, 1],
        type=chart_type, theme=theme, presentation="story",
        show_percentages=True, figsize=(9.6, 6.8),
    )
    _assert_rendered_labels_are_readable_and_bounded(chart)
    if chart_type == "sunburst":
        rotations = [
            abs(text.get_rotation() if text.get_rotation() <= 180 else text.get_rotation() - 360)
            for text in chart.figure.axes[0].texts
            if getattr(text, "_pix_role", None) in {"secondary_group", "sector"}
        ]
        assert all(rotation <= 48 for rotation in rotations)


def test_duplicate_labels_without_ids_are_rejected():
    with pytest.raises(ValueError, match="explicit unique ids"):
        px.hierarchy(labels=["Same", "Same"], parents=[None, "Same"], values=[0, 1])


def _assert_rendered_labels_are_readable_and_bounded(chart):
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    figure_bounds = chart.figure.bbox
    region_labels = []
    external_labels = []
    for text in chart.figure.axes[0].texts:
        bounds = text.get_window_extent(renderer)
        if hasattr(text, "_pix_region_patch"):
            assert text.get_fontsize() >= 7.2
            patch_bounds = text._pix_region_patch.get_window_extent(renderer)
            assert bounds.x0 >= patch_bounds.x0 - 1
            assert bounds.x1 <= patch_bounds.x1 + 1
            assert bounds.y0 >= patch_bounds.y0 - 1
            assert bounds.y1 <= patch_bounds.y1 + 1
            region_labels.append(text)
        if getattr(text, "_pix_external", False):
            assert text.get_fontsize() >= 7.2
            assert bounds.x0 >= figure_bounds.x0 - 1
            assert bounds.x1 <= figure_bounds.x1 + 1
            assert bounds.y0 >= figure_bounds.y0 - 1
            assert bounds.y1 <= figure_bounds.y1 + 1
            external_labels.append(bounds)
    assert region_labels
    for index, left in enumerate(external_labels):
        for right in external_labels[index + 1:]:
            overlap_width = min(left.x1, right.x1) - max(left.x0, right.x0)
            overlap_height = min(left.y1, right.y1) - max(left.y0, right.y0)
            assert overlap_width <= 0 or overlap_height <= 0


@pytest.mark.parametrize("figsize", [(6.4, 4.6), (12.0, 8.0)])
@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_hierarchy_label_quality_at_compact_and_large_sizes(figsize, chart_type):
    chart = px.hierarchy(
        ids=["root", "a", "b", "a1", "a2", "b1", "b2"],
        labels=[
            "Portfolio", "Long Primary Category", "Second Category",
            "Readable Item", "Another Item", "Compact Item", "Final Item",
        ],
        parents=[None, "root", "root", "a", "a", "b", "b"],
        values=[0, 0, 0, 40, 25, 22, 13],
        type=chart_type, figsize=figsize,
        exterior_labels=chart_type == "sunburst",
    )
    _assert_rendered_labels_are_readable_and_bounded(chart)


@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_story_presentation_fits_square_canvas(chart_type):
    chart = px.hierarchy(
        ids=["root", "a", "b", "a1", "a2", "b1", "b2"],
        labels=["Portfolio", "Alpha", "Beta", "One", "Two", "Three", "Four"],
        parents=[None, "root", "root", "a", "a", "b", "b"],
        values=[0, 0, 0, 40, 25, 22, 13],
        type=chart_type, presentation="story", show_percentages=True,
        title="Square editorial hierarchy", figsize=(7, 7),
    )
    _assert_rendered_labels_are_readable_and_bounded(chart)
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    for text in chart.figure.texts:
        bounds = text.get_window_extent(renderer)
        assert bounds.x0 >= chart.figure.bbox.x0 - 1
        assert bounds.x1 <= chart.figure.bbox.x1 + 1
        assert bounds.y0 >= chart.figure.bbox.y0 - 1
        assert bounds.y1 <= chart.figure.bbox.y1 + 1


def test_editorial_uses_distinct_display_and_body_type_families():
    chart = px.hierarchy(
        **northstar_arguments(), type="treemap", presentation="editorial",
        title="Northstar revenue", show_percentages=True,
    )
    title = next(text for text in chart.figure.texts if text.get_text() == "Northstar revenue")
    primary_value = next(
        text for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_metric"
    )
    leaf = next(
        text for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "leaf"
    )
    assert title.get_fontproperties().get_family() == primary_value.get_fontproperties().get_family()
    assert title.get_fontproperties().get_family() != leaf.get_fontproperties().get_family()


def test_editorial_sunburst_identifies_a_five_percent_primary_with_callout():
    chart = px.hierarchy(
        ids=["root", "major", "minor", "a", "b"],
        labels=[
            "Portfolio", "Core business",
            "Emerging International Partnerships and Research", "Established", "Pilot",
        ],
        parents=[None, "root", "root", "major", "minor"],
        values=[0, 0, 0, 95, 5],
        type="sunburst", presentation="editorial", show_percentages=True,
        figsize=(10.6, 8.0),
    )
    primary_roles = {
        getattr(text, "_pix_node_id", None): getattr(text, "_pix_role", None)
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) in {"primary_group", "primary_callout"}
    }
    assert primary_roles["major"] == "primary_group"
    assert primary_roles["minor"] == "primary_callout"
    callout = next(
        text for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_callout"
    )
    assert getattr(callout, "_pix_percentage") == pytest.approx(5.0)
    chart.figure.canvas.draw()
    bounds = callout.get_window_extent(chart.figure.canvas.get_renderer())
    assert bounds.x0 >= chart.figure.bbox.x0
    assert bounds.x1 <= chart.figure.bbox.x1


def test_editorial_sunburst_suppresses_callout_when_space_insufficient():
    chart = px.hierarchy(
        ids=["root", "major", "minor", "a", "b"],
        labels=[
            "Portfolio", "Core business",
            "Emerging International Partnerships and Research Operations Division",
            "Established", "Pilot",
        ],
        parents=[None, "root", "root", "major", "minor"],
        values=[0, 0, 0, 95, 5],
        type="sunburst", presentation="editorial", show_percentages=True,
        figsize=(6.4, 6.0),
    )
    primary_roles = {
        getattr(text, "_pix_node_id", None): getattr(text, "_pix_role", None)
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) in {"primary_group", "primary_callout"}
    }
    assert "minor" not in primary_roles
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    for text in chart.figure.axes[0].texts:
        bounds = text.get_window_extent(renderer)
        assert bounds.x0 >= chart.figure.bbox.x0 - 1
        assert bounds.x1 <= chart.figure.bbox.x1 + 1


def test_editorial_treemap_uses_verified_secondary_and_leaf_values():
    chart = px.hierarchy(
        ids=["root", "division", "category", "large", "small"],
        labels=["Portfolio", "Division", "Category", "Large leaf", "Small leaf"],
        parents=[None, "root", "division", "category", "category"],
        values=[0, 0, 0, 90, 10],
        type="treemap", presentation="editorial", figsize=(10, 6),
    )
    texts = chart.figure.axes[0].texts
    secondary_value = next(
        text for text in texts
        if getattr(text, "_pix_role", None) == "secondary_metric"
    )
    large_label = next(
        text for text in texts
        if getattr(text, "_pix_node_id", None) == "large"
        and getattr(text, "_pix_role", None) == "leaf"
    )
    assert getattr(secondary_value, "_pix_value") == pytest.approx(100)
    assert secondary_value.get_text() == "100"
    assert large_label.get_fontsize() >= 12


def test_editorial_sunburst_keeps_primary_values_when_geometry_allows():
    chart = px.hierarchy(
        ids=["root", "a", "b", "c", "a1", "b1", "c1"],
        labels=["Portfolio", "Alpha", "Beta", "Gamma", "One", "Two", "Three"],
        parents=[None, "root", "root", "root", "a", "b", "c"],
        values=[0, 0, 0, 0, 40, 35, 25],
        type="sunburst", presentation="editorial", show_percentages=True,
        figsize=(9.2, 8),
    )
    metrics = {
        getattr(text, "_pix_node_id", None): text
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_metric"
    }
    assert set(metrics) == {"a", "b", "c"}
    assert getattr(metrics["a"], "_pix_value") == pytest.approx(40)
    assert getattr(metrics["a"], "_pix_percentage") == pytest.approx(40)
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    names = {
        getattr(text, "_pix_node_id", None): text
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_group"
    }
    for node_id, metric in metrics.items():
        name_bounds = names[node_id].get_window_extent(renderer)
        metric_bounds = metric.get_window_extent(renderer)
        overlap_height = min(name_bounds.y1, metric_bounds.y1) - max(name_bounds.y0, metric_bounds.y0)
        assert overlap_height <= 1


def test_editorial_treemap_prioritizes_a_short_five_percent_primary_name():
    chart = px.hierarchy(
        ids=["root", "major", "minor", "a", "b"],
        labels=["Portfolio", "Core business", "Emerging", "Established", "Pilot"],
        parents=[None, "root", "root", "major", "minor"],
        values=[0, 0, 0, 95, 5],
        type="treemap", presentation="editorial", figsize=(10, 6),
    )
    primary_names = {
        getattr(text, "_pix_node_id", None): text.get_text()
        for text in chart.figure.axes[0].texts
        if getattr(text, "_pix_role", None) == "primary_group"
    }
    assert primary_names["minor"] == "EMERGING"


@pytest.mark.parametrize(
    "figsize",
    [(6.4, 4.8), (7.2, 7.2), (12.8, 7.2), (16.0, 9.0)],
)
@pytest.mark.parametrize("chart_type", ["treemap", "sunburst"])
def test_editorial_presentation_is_bounded_across_aspect_ratios(figsize, chart_type):
    chart = px.hierarchy(
        ids=["root", "a", "b", "a1", "a2", "b1", "b2"],
        labels=[
            "Portfolio", "Long Primary Category", "Secondary Category",
            "Established Operations", "New Products", "Advisory", "Support",
        ],
        parents=[None, "root", "root", "a", "a", "b", "b"],
        values=[0, 0, 0, 44, 21, 22, 13],
        type=chart_type, presentation="editorial", show_percentages=True,
        title="Responsive hierarchy", figsize=figsize,
    )
    _assert_rendered_labels_are_readable_and_bounded(chart)
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    for text in [*chart.figure.texts, *chart.figure.axes[0].texts]:
        bounds = text.get_window_extent(renderer)
        assert bounds.x0 >= chart.figure.bbox.x0 - 1
        assert bounds.x1 <= chart.figure.bbox.x1 + 1
        assert bounds.y0 >= chart.figure.bbox.y0 - 1
        assert bounds.y1 <= chart.figure.bbox.y1 + 1


def test_classic_sunburst_legend_warns_when_more_than_eight_top_branches():
    ids_fit = ["root"] + [f"b{i}" for i in range(8)]
    labels_fit = ["Root"] + [f"Branch {i}" for i in range(8)]
    parents_fit = [None] + ["root"] * 8
    values_fit = [0] + [10] * 8
    with warnings.catch_warnings(record=True) as caught_fit:
        warnings.simplefilter("always")
        chart_fit = px.hierarchy(
            ids=ids_fit, labels=labels_fit, parents=parents_fit, values=values_fit,
            type="sunburst", legend=True,
        )
    assert not caught_fit
    assert len(chart_fit.figure.legends[0].get_texts()) == 8

    ids_many = ["root"] + [f"b{i}" for i in range(10)]
    labels_many = ["Root"] + [f"Branch {i}" for i in range(10)]
    parents_many = [None] + ["root"] * 10
    values_many = [0] + [10] * 10
    with warnings.catch_warnings(record=True) as caught_many:
        warnings.simplefilter("always")
        chart_many = px.hierarchy(
            ids=ids_many, labels=labels_many, parents=parents_many, values=values_many,
            type="sunburst", legend=True,
        )
    assert any(issubclass(item.category, UserWarning) and "2 additional top-level categories were omitted" in str(item.message) for item in caught_many)
    assert len(chart_many.figure.legends[0].get_texts()) == 8


@pytest.mark.parametrize(("presentation", "theme"), [
    ("editorial", "editorial"),
    ("editorial", "midnight"),
    ("classic", "editorial"),
    ("detailed", "midnight"),
])
def test_sunburst_labels_fit_true_curved_wedge_geometry(presentation, theme):
    from matplotlib.patches import Wedge
    from pix.hierarchy_render import _text_inside_wedge

    chart = px.hierarchy(
        ids=[
            "root", "core", "growth", "services", "experimental",
            "c1", "c2", "g1", "g2", "s1", "s2", "e1",
        ],
        labels=[
            "Total", "Core Platform", "Growth Products", "Professional Services",
            "Experimental Labs",
            "Compute Engine", "Data Warehouse", "Self-Serve", "Enterprise",
            "Advisory", "Training", "Quantum Pilot",
        ],
        parents=[
            None, "root", "root", "root", "root",
            "core", "core", "growth", "growth", "services", "services", "experimental",
        ],
        values=[0, 0, 0, 0, 0, 340, 210, 150, 130, 68, 52, 42],
        type="sunburst", presentation=presentation, theme=theme,
        figsize=(9.6, 8.2),
    )
    ax = chart.figure.axes[0]
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    for text in ax.texts:
        patch = getattr(text, "_pix_region_patch", None)
        if isinstance(patch, Wedge):
            assert _text_inside_wedge(ax, renderer, text, patch, pad_px=1.5), (
                f"{text.get_text()!r} exceeds its curved wedge in {presentation}/{theme}"
            )


@pytest.mark.parametrize("theme", ["editorial", "midnight"])
def test_editorial_treemap_shields_parent_labels_from_child_dividers(theme):
    chart = px.hierarchy(
        ids=[
            "budget", "eng", "gtm", "ops",
            "platform", "ai", "security",
            "sales", "marketing", "support",
            "people", "finance", "facilities",
        ],
        labels=[
            "Operating Budget", "Product & Engineering", "Commercial", "Operations",
            "Platform Systems", "Applied Research", "Security & Trust",
            "Enterprise Sales", "Brand & Demand", "Customer Support",
            "People & Talent", "Finance & Legal", "Facilities",
        ],
        parents=[
            None, "budget", "budget", "budget",
            "eng", "eng", "eng",
            "gtm", "gtm", "gtm",
            "ops", "ops", "ops",
        ],
        values=[0, 0, 0, 0, 38, 22, 14, 24, 15, 11, 9, 8, 6],
        type="treemap", presentation="editorial", theme=theme,
        value_format=lambda v: f"${v:,.0f}M", figsize=(11.4, 6.8),
    )
    ax = chart.figure.axes[0]
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    shields = [p.get_window_extent(renderer) for p in ax.patches if getattr(p, "_pix_label_shield", False)]
    assert len(shields) >= 3
    for text in ax.texts:
        if getattr(text, "_pix_role", None) in {"primary_group", "primary_metric", "primary_percentage"}:
            tb = text.get_window_extent(renderer)
            assert any(
                sb.x0 <= tb.x0 and sb.x1 >= tb.x1 and sb.y0 <= tb.y0 and sb.y1 >= tb.y1
                for sb in shields
            ), f"Parent label {text.get_text()!r} lacks a protective divider shield"


@pytest.mark.parametrize(("theme", "figsize"), [
    ("editorial", (6.8, 4.4)),
    ("midnight", (10.2, 6.6)),
])
def test_classic_treemap_has_no_text_overlap_or_heading_collision(theme, figsize):
    chart = px.hierarchy(
        ids=[
            "budget", "eng", "gtm", "ops",
            "platform", "ai", "security",
            "sales", "marketing", "support",
            "people", "finance", "facilities",
        ],
        labels=[
            "Operating Budget", "Product & Engineering", "Commercial", "Operations",
            "Platform Systems", "Applied Research", "Security & Trust",
            "Enterprise Sales", "Brand & Demand", "Customer Support",
            "People & Talent", "Finance & Legal", "Facilities",
        ],
        parents=[
            None, "budget", "budget", "budget",
            "eng", "eng", "eng",
            "gtm", "gtm", "gtm",
            "ops", "ops", "ops",
        ],
        values=[0, 0, 0, 0, 38, 22, 14, 24, 15, 11, 9, 8, 6],
        type="treemap", presentation="classic", theme=theme,
        title="Company operating budget", subtitle="Compact classic treemap",
        value_format=lambda v: f"${v:,.0f}M", figsize=figsize,
    )
    ax = chart.figure.axes[0]
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in ax.texts]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            b1, b2 = boxes[i][1], boxes[j][1]
            ox = min(b1.x1, b2.x1) - max(b1.x0, b2.x0)
            oy = min(b1.y1, b2.y1) - max(b1.y0, b2.y0)
            assert not (ox > 1.0 and oy > 1.0), (
                f"Classic treemap overlap between {boxes[i][0]!r} and {boxes[j][0]!r}"
            )
    ax_top = ax.get_window_extent(renderer).y1
    for t in chart.figure.texts:
        if not t.get_text().startswith("Source:"):
            assert t.get_window_extent(renderer).y0 >= ax_top + 4.0

