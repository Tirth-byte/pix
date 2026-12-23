"""Shared chart interface used by all Pix renderers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from matplotlib.figure import Figure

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
            self.figure.savefig(path, dpi=dpi, facecolor=self.figure.get_facecolor(), **kwargs)
            size_kb = max(1, path.stat().st_size // 1024)
            status.complete(f"Saved {path.name} ({size_kb} KB)")
        return path

