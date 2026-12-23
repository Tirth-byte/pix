"""Tests for Pix's lightweight, zero-dependency progress reporter."""

from __future__ import annotations

import io
import sys
import types

import matplotlib.pyplot as plt
import pytest

import pix as px
from pix.progress import progress_scope


def test_progress_is_silent_by_default_in_non_interactive_env(capsys, tmp_path):
    chart = px.flow(sources=["A"], targets=["B"], values=[10])
    chart.save(tmp_path / "out.png", dpi=100)
    plt.close(chart.figure)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_progress_false_suppresses_output_even_on_tty(monkeypatch, tmp_path):
    class FakeTTY(io.StringIO):
        def isatty(self) -> bool:
            return True

    fake_err = FakeTTY()
    monkeypatch.setattr(sys, "stderr", fake_err)
    chart = px.flow(sources=["A"], targets=["B"], values=[10], progress=False)
    chart.save(tmp_path / "out.png", dpi=100, progress=False)
    plt.close(chart.figure)
    assert fake_err.getvalue() == ""


def test_progress_true_reports_stages_and_elapsed_time_for_all_engines(capsys, tmp_path):
    c_flow = px.flow(sources=["A", "A"], targets=["B", "C"], values=[10, 5], progress=True)
    plt.close(c_flow.figure)
    err = capsys.readouterr().err
    assert "Validating flow data" in err
    assert "Computing layered layout" in err
    assert "Rendered flow chart" in err
    assert "s)" in err

    c_tree = px.hierarchy(
        ids=["r", "a", "b"], labels=["Root", "Alpha", "Beta"],
        parents=[None, "r", "r"], values=[0, 20, 30],
        type="treemap", progress=True,
    )
    plt.close(c_tree.figure)
    err = capsys.readouterr().err
    assert "Computing treemap layout" in err
    assert "Rendered treemap" in err

    c_map = px.map({"Goa": 1, "Kerala": 2}, kind="numeric", show_labels=False, progress=True)
    for ext in ("png", "svg", "pdf"):
        c_map.save(tmp_path / f"m.{ext}", dpi=100, progress=True)
    plt.close(c_map.figure)
    err = capsys.readouterr().err
    assert "Loading India boundaries" in err
    assert "Rendered India map" in err
    assert "Saving PNG" in err and "Saved m.png" in err
    assert "Saving SVG" in err and "Saved m.svg" in err
    assert "Saving PDF" in err and "Saved m.pdf" in err


def test_progress_auto_detects_jupyter_notebook_in_place_updates(monkeypatch):
    updates = []

    class FakeHandle:
        def update(self, data, raw=False):
            updates.append(data["text/plain"])

    class FakeDisplayMod(types.ModuleType):
        def display(self, data, raw=False, display_id=False):
            updates.append(data["text/plain"])
            return FakeHandle()

    class ZMQInteractiveShell:
        pass

    fake_ipython = types.ModuleType("IPython")
    fake_ipython.get_ipython = lambda: ZMQInteractiveShell()
    monkeypatch.setitem(sys.modules, "IPython", fake_ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", FakeDisplayMod("IPython.display"))

    chart = px.flow(sources=["A"], targets=["B"], values=[10], progress="auto")
    plt.close(chart.figure)
    assert any("Validating flow data" in msg for msg in updates)
    assert any("Rendered flow chart" in msg for msg in updates)


def test_progress_cleans_up_on_exception_and_reraises(capsys):
    with pytest.raises(ValueError, match="boom"):
        with progress_scope("Test job", progress=True) as status:
            status.stage("Working")
            raise ValueError("boom")
    err = capsys.readouterr().err
    assert "Working" in err
    assert "Test job failed" in err


def test_progress_write_failure_never_interrupts_rendering(monkeypatch):
    class BrokenStream:
        encoding = "utf-8"

        def isatty(self) -> bool:
            return True

        def write(self, _):
            raise OSError("broken pipe")

        def flush(self):
            raise OSError("broken pipe")

    monkeypatch.setattr(sys, "stderr", BrokenStream())
    chart = px.flow(sources=["A"], targets=["B"], values=[10], progress=True)
    assert chart.figure is not None
    plt.close(chart.figure)


def test_nested_progress_scopes_suppress_duplicate_messages(capsys):
    with progress_scope("Outer", progress=True) as outer:
        outer.stage("Start")
        with progress_scope("Inner", progress=True) as inner:
            inner.stage("Should not appear")
    err = capsys.readouterr().err
    assert "Outer" in err
    assert "Inner" not in err
    assert "Should not appear" not in err


def test_invalid_progress_argument_raises():
    with pytest.raises(ValueError, match="progress must be"):
        px.flow(sources=["A"], targets=["B"], values=[10], progress="verbose")


def test_ascii_fallback_when_stream_cannot_encode_unicode(monkeypatch):
    class AsciiStream(io.StringIO):
        @property
        def encoding(self):
            return "ascii"

        def isatty(self) -> bool:
            return True

    buf = AsciiStream()
    monkeypatch.setattr(sys, "stderr", buf)
    with progress_scope("ASCII job", progress=True) as status:
        status.stage("Step 1")
    out = buf.getvalue()
    assert "[ok] ASCII job" in out
    assert "✓" not in out
