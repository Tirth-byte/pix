"""Shared chart interface used by all Pix renderers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.patches import Circle

from .progress import progress_scope


class Chart:
    """A rendered Pix chart backed by a Matplotlib figure."""

    def __init__(self, figure: Figure):
        self.figure = figure
        self.fig = figure

    def show(self) -> None:
        self.figure.show()

    def save(
        self,
        filename: str | Path,
        *,
        dpi: int = 300,
        transparent: bool = False,
        progress: bool | str = "auto",
        **kwargs: Any,
    ) -> Path:
        path = Path(filename)
        ext = path.suffix.lower()
        if ext not in {".png", ".svg", ".pdf"}:
            raise ValueError("File extension must be .png, .svg, or .pdf.")
        with progress_scope(f"Saved {path.name}", progress=progress) as status:
            status.stage(f"Saving {ext[1:].upper()} -> {path.name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            if transparent:
                orig_fig_fc = self.figure.get_facecolor()
                orig_ax_fcs = [(ax, ax.get_facecolor()) for ax in self.figure.axes]
                orig_circles = []
                bg_rgb = to_rgba(orig_fig_fc)[:3]
                for ax in self.figure.axes:
                    for patch in ax.patches:
                        if isinstance(patch, Circle) and to_rgba(patch.get_facecolor())[:3] == bg_rgb:
                            orig_circles.append((patch, patch.get_facecolor()))
                try:
                    self.figure.patch.set_facecolor("none")
                    for ax, _ in orig_ax_fcs:
                        ax.set_facecolor("none")
                    for patch, _ in orig_circles:
                        patch.set_facecolor("none")
                    self.figure.savefig(path, dpi=dpi, transparent=True, **kwargs)
                finally:
                    self.figure.patch.set_facecolor(orig_fig_fc)
                    for ax, fc in orig_ax_fcs:
                        ax.set_facecolor(fc)
                    for patch, fc in orig_circles:
                        patch.set_facecolor(fc)
            else:
                self.figure.savefig(path, dpi=dpi, facecolor=self.figure.get_facecolor(), **kwargs)
            size_kb = max(1, path.stat().st_size // 1024)
            status.complete(f"Saved {path.name} ({size_kb} KB)")
        return path

