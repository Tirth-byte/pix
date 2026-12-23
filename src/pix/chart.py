"""Shared chart interface used by all Pix renderers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from matplotlib.figure import Figure


class Chart:
    """A rendered Pix chart backed by a Matplotlib figure."""

    def __init__(self, figure: Figure):
        self.figure = figure
        self.fig = figure

    def show(self) -> None:
        self.figure.show()

    def save(self, filename: str | Path, *, dpi: int = 300, **kwargs: Any) -> Path:
        path = Path(filename)
        if path.suffix.lower() not in {".png", ".svg", ".pdf"}:
            raise ValueError("File extension must be .png, .svg, or .pdf.")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.figure.savefig(path, dpi=dpi, facecolor=self.figure.get_facecolor(), **kwargs)
        return path

