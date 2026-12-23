"""Lightweight, zero-dependency progress reporting for Pix renderers and exports."""

from __future__ import annotations

import os
import sys
import time
from typing import Any


_ACTIVE_DEPTH = 0


def _validate_progress(progress: Any) -> bool | str:
    if isinstance(progress, bool):
        return progress
    if isinstance(progress, str) and progress == "auto":
        return "auto"
    raise ValueError("progress must be 'auto', True, or False.")


def _can_encode(stream: Any, text: str) -> bool:
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
        return True
    except (LookupError, UnicodeEncodeError):
        return False


def _detect_notebook_shell() -> Any | None:
    """Return the active Jupyter/ZMQInteractiveShell if IPython is already loaded."""
    ipython_mod = sys.modules.get("IPython")
    if ipython_mod is None:
        return None
    get_ipython = getattr(ipython_mod, "get_ipython", None)
    if not callable(get_ipython):
        return None
    try:
        shell = get_ipython()
    except Exception:
        return None
    if shell is None:
        return None
    if shell.__class__.__name__ == "ZMQInteractiveShell":
        return shell
    return None


def _is_interactive_tty(stream: Any) -> bool:
    if stream is None:
        return False
    term = os.environ.get("TERM", "")
    if term.casefold() == "dumb":
        return False
    isatty = getattr(stream, "isatty", None)
    if not callable(isatty):
        return False
    try:
        return bool(isatty())
    except Exception:
        return False


class _ProgressReporter:
    """Context manager displaying real execution stages without fake percentages."""

    def __init__(self, label: str, *, mode: str, stream: Any = None):
        self._label = label
        self._mode = mode  # "off" | "tty" | "notebook" | "stream"
        self._stream = stream if stream is not None else sys.stderr
        self._start = 0.0
        self._last_len = 0
        self._handle: Any | None = None
        self._active = False
        self._ok_mark = "✓" if _can_encode(self._stream, "✓") else "[ok]"
        self._fail_mark = "✗" if _can_encode(self._stream, "✗") else "[failed]"

    def _safe_write_line(self, message: str, *, final: bool = False) -> None:
        if self._mode == "off":
            return
        try:
            if self._mode == "notebook":
                self._write_notebook(message)
            elif self._mode == "tty":
                padded = message
                if len(message) < self._last_len:
                    padded += " " * (self._last_len - len(message))
                self._last_len = 0 if final else len(message)
                end = "\n" if final else ""
                self._stream.write("\r" + padded + end)
                self._stream.flush()
            else:
                self._stream.write(message + "\n")
                self._stream.flush()
        except Exception:
            # Progress reporting failures must never interrupt chart rendering.
            self._mode = "off"

    def _write_notebook(self, message: str) -> None:
        display_mod = sys.modules.get("IPython.display")
        if display_mod is None:
            self._stream.write(message + "\n")
            self._stream.flush()
            return
        text_obj = {"text/plain": message}
        if self._handle is None:
            display_fn = getattr(display_mod, "display", None)
            if not callable(display_fn):
                self._stream.write(message + "\n")
                self._stream.flush()
                return
            self._handle = display_fn(text_obj, raw=True, display_id=True)
        else:
            update_fn = getattr(self._handle, "update", None)
            if callable(update_fn):
                update_fn(text_obj, raw=True)
            else:
                self._stream.write(message + "\n")
                self._stream.flush()

    def __enter__(self) -> _ProgressReporter:
        global _ACTIVE_DEPTH
        self._start = time.perf_counter()
        if self._mode != "off":
            if _ACTIVE_DEPTH > 0:
                # Suppress nested progress reporters to avoid duplicate messages.
                self._mode = "off"
            else:
                self._active = True
                _ACTIVE_DEPTH += 1
        return self

    def stage(self, message: str) -> None:
        if self._mode == "off":
            return
        self._safe_write_line(f"Pix · {message}...", final=False)

    def complete(self, summary: str | None = None) -> None:
        """Override the default completion message label if desired."""
        if summary is not None:
            self._label = summary

    def __exit__(self, exc_type, exc, tb) -> bool:
        global _ACTIVE_DEPTH
        elapsed = time.perf_counter() - self._start
        if self._active:
            _ACTIVE_DEPTH = max(0, _ACTIVE_DEPTH - 1)
            self._active = False
        if self._mode != "off":
            if exc_type is None:
                self._safe_write_line(f"{self._ok_mark} {self._label} ({elapsed:.2f}s)", final=True)
            else:
                self._safe_write_line(f"{self._fail_mark} {self._label} failed ({elapsed:.2f}s)", final=True)
        return False


def progress_scope(label: str, *, progress: bool | str = "auto") -> _ProgressReporter:
    """Create a safe progress context manager for a Pix operation."""
    validated = _validate_progress(progress)
    if validated is False:
        return _ProgressReporter(label, mode="off")
    if validated is True:
        if _detect_notebook_shell() is not None:
            return _ProgressReporter(label, mode="notebook")
        mode = "tty" if _is_interactive_tty(sys.stderr) else "stream"
        return _ProgressReporter(label, mode=mode)
    # Auto-detection: notebook first, then interactive TTY, otherwise silent.
    if _detect_notebook_shell() is not None:
        return _ProgressReporter(label, mode="notebook")
    if _is_interactive_tty(sys.stderr):
        return _ProgressReporter(label, mode="tty")
    return _ProgressReporter(label, mode="off")
