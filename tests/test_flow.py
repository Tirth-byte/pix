from pathlib import Path

import matplotlib
import numpy as np
import pytest
from matplotlib.offsetbox import AnnotationBbox

matplotlib.use("Agg")

import pix as px
from pix.core import assign_layers, compute_layout, normalize_edges


def test_node_indexing_is_stable():
    nodes, edges = normalize_edges(["B", "A", "B"], ["C", "C", "D"], [2, 1, 3])
    assert nodes == ["B", "C", "A", "D"]
    assert [edge.source for edge in edges] == ["B", "A", "B"]


def test_duplicate_edges_are_aggregated():
    _, edges = normalize_edges(["A", "A", "A"], ["B", "B", "C"], [2, 3, 4])
    assert [(edge.source, edge.target, edge.value) for edge in edges] == [("A", "B", 5), ("A", "C", 4)]


def test_flow_thickness_is_proportional():
    nodes, edges = normalize_edges(["A", "A"], ["B", "C"], [1, 3])
    layout = compute_layout(nodes, edges)
    widths = {edge.target: edge.width for edge in layout.edges}
    assert widths["C"] / widths["B"] == pytest.approx(3)


def test_layout_geometry_conserves_edge_widths():
    nodes, edges = normalize_edges(["A", "A", "B"], ["B", "C", "D"], [4, 6, 4])
    layout = compute_layout(nodes, edges)
    by_node = {node.name: node for node in layout.nodes}
    for node in layout.nodes:
        incoming = sum(edge.target_y1 - edge.target_y0 for edge in layout.edges if edge.target == node.name)
        outgoing = sum(edge.source_y1 - edge.source_y0 for edge in layout.edges if edge.source == node.name)
        assert incoming == pytest.approx(node.inflow * layout.scale)
        assert outgoing == pytest.approx(node.outflow * layout.scale)
        assert node.height == pytest.approx(max(node.inflow, node.outflow) * layout.scale)
        assert incoming <= by_node[node.name].height + 1e-12
        assert outgoing <= by_node[node.name].height + 1e-12


@pytest.mark.parametrize(
    "sources,targets,values,error",
    [
        (["A"], ["B", "C"], [1], "same length"),
        (["A"], ["B"], [-1], "negative"),
        (["A"], ["B"], [np.nan], "finite"),
        ([None], ["B"], [1], "Missing"),
        (["A"], ["B"], [0], "greater than zero"),
    ],
)
def test_validation(sources, targets, values, error):
    with pytest.raises((ValueError, TypeError), match=error):
        normalize_edges(sources, targets, values)


def test_cycle_detection():
    nodes, edges = normalize_edges(["A", "B", "C"], ["B", "C", "A"], [1, 1, 1])
    with pytest.raises(ValueError, match="Cycles"):
        assign_layers(nodes, edges)


def test_disconnected_components_are_supported():
    nodes, edges = normalize_edges(["A", "X"], ["B", "Y"], [2, 3])
    layout = compute_layout(nodes, edges)
    assert {node.name for node in layout.nodes} == {"A", "B", "X", "Y"}
    assert len(layout.layers) == 2


def test_public_api_and_save_formats(tmp_path: Path):
    chart = px.flow(sources=["A"], targets=["B"], values=[10], title="Test")
    assert chart.figure is chart.fig
    for suffix in ("png", "svg", "pdf"):
        output = tmp_path / f"chart.{suffix}"
        assert chart.save(output, dpi=72) == output
        assert output.exists() and output.stat().st_size > 100


def test_zero_edge_retains_nodes_without_visible_width():
    nodes, edges = normalize_edges(["A", "A"], ["B", "C"], [2, 0])
    layout = compute_layout(nodes, edges)
    zero = next(edge for edge in layout.edges if edge.target == "C")
    assert zero.width == 0
    assert "C" in {node.name for node in layout.nodes}


def test_extreme_magnitudes_remain_finite_and_proportional():
    nodes, edges = normalize_edges(["A", "A"], ["tiny", "large"], [1e-12, 1e12])
    layout = compute_layout(nodes, edges)
    widths = [edge.width for edge in layout.edges]
    assert all(np.isfinite(width) for width in widths)
    assert widths[0] / widths[1] == pytest.approx(1e-24)


def test_dataframe_input():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({"from": ["A"], "to": ["B"], "amount": [7]})
    chart = px.flow(frame, source="from", target="to", value="amount")
    assert chart.layout.edges[0].value == 7


@pytest.mark.parametrize("figsize", [(7, 4.5), (12, 7.5)])
def test_long_labels_at_multiple_figure_sizes_are_not_clipped(tmp_path: Path, figsize):
    chart = px.flow(
        sources=["A very long upstream category requiring wrapping", "A very long upstream category requiring wrapping"],
        targets=["A compact destination", "Another exceptionally long destination category"],
        values=[6, 4],
        figsize=figsize,
        title="Long-label test",
    )
    chart.figure.canvas.draw()
    renderer = chart.figure.canvas.get_renderer()
    figure_bounds = chart.figure.bbox
    for artist in chart.figure.axes[0].artists:
        if isinstance(artist, AnnotationBbox):
            bounds = artist.get_window_extent(renderer)
            assert bounds.x0 >= figure_bounds.x0 - 1
            assert bounds.x1 <= figure_bounds.x1 + 1
            assert bounds.y0 >= figure_bounds.y0 - 1
            assert bounds.y1 <= figure_bounds.y1 + 1
    chart.save(tmp_path / f"long-{figsize[0]}.png", dpi=72)

