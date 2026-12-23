#!/usr/bin/env python3
"""Run reproducible, external-style Pix playground scenarios."""

from __future__ import annotations

import argparse
from contextlib import redirect_stderr
from datetime import datetime, timezone
import html
import io
import json
import platform
from pathlib import Path
import sys
import time
import traceback
import warnings

import matplotlib
from matplotlib.text import Text
import matplotlib.pyplot as plt
import pix

from scenarios.catalog import SCENARIOS


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
REPORTS = ROOT / "reports"
SCENARIO_REPORTS = REPORTS / "scenarios"
GALLERY = ROOT / "gallery.html"


def slug(text: str) -> str:
    return "_".join("".join(c.lower() if c.isalnum() else " " for c in text).split())


def dataset_size(dataset: dict) -> int:
    if "edges" in dataset:
        return len(dataset["edges"])
    if "nodes" in dataset:
        return len(dataset["nodes"])
    return len(dataset["values"])


def validate_export(path: Path) -> None:
    assert path.exists() and path.stat().st_size > 500, f"empty or missing export: {path}"
    prefix = path.read_bytes()[:256].lstrip()
    if path.suffix == ".png":
        assert prefix.startswith(b"\x89PNG\r\n\x1a\n"), f"invalid PNG header: {path}"
    elif path.suffix == ".pdf":
        assert prefix.startswith(b"%PDF"), f"invalid PDF header: {path}"
    else:
        assert b"<svg" in prefix or b"<svg" in path.read_bytes()[:2048], f"invalid SVG: {path}"


def assert_text_inside_figure(figure) -> int:
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    frame = figure.bbox.expanded(1.005, 1.005)
    checked = 0
    for artist in figure.findobj(match=Text):
        if not artist.get_visible() or not artist.get_text().strip():
            continue
        bounds = artist.get_window_extent(renderer=renderer)
        if bounds.width <= 0 or bounds.height <= 0:
            continue
        assert bounds.overlaps(frame), f"text is fully outside the figure: {artist.get_text()!r}"
        checked += 1
    return checked


def load_visual_notes() -> dict:
    path = REPORTS / "visual_notes.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def run_scenario(scenario, visual_notes: dict, run_id: str) -> dict:
    dataset = scenario.load()
    stem = f"{scenario.id}_{slug(scenario.name)}"
    output_dir = OUTPUTS / scenario.engine
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {extension: output_dir / f"{stem}.{extension}" for extension in ("png", "svg", "pdf")}
    result = {
        "id": scenario.id,
        "run_id": run_id,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None,
        "scenario": scenario.name,
        "engine": scenario.engine,
        "status": "failed",
        "dataset": str(scenario.dataset_path.relative_to(ROOT)),
        "dataset_size": dataset_size(dataset),
        "dataset_source": dataset.get("source", "Not specified"),
        "synthetic": bool(dataset.get("synthetic", False)),
        "unit": dataset.get("unit"),
        "description": scenario.description,
        "render_seconds": None,
        "repeat_seconds": None,
        "file_sizes": {},
        "warnings": [],
        "checks": [],
        "visual_issues": visual_notes.get(scenario.id, {}).get("issues", "Pending manual PNG inspection."),
        "visual_severity": visual_notes.get(scenario.id, {}).get("severity", "unreviewed"),
        "exception": None,
        "traceback": None,
        "outputs": {kind: str(path.relative_to(ROOT)) for kind, path in paths.items()},
    }
    chart = repeat_chart = None
    try:
        warning_stream = io.StringIO()
        captured = []
        started = time.perf_counter()
        with warnings.catch_warnings(record=True) as warning_records, redirect_stderr(warning_stream):
            warnings.simplefilter("always")
            chart = scenario.build(dataset)
            result["checks"].extend(scenario.verify(chart, dataset))
            result["checks"].append(f"{assert_text_inside_figure(chart.figure)} visible text bounds inspected")
            for extension, path in paths.items():
                chart.save(path, dpi=300 if extension == "png" else 150)
                validate_export(path)
            captured.extend(str(item.message) for item in warning_records)
        result["render_seconds"] = round(time.perf_counter() - started, 4)

        repeated = time.perf_counter()
        with warnings.catch_warnings(record=True) as warning_records:
            warnings.simplefilter("always")
            repeat_chart = scenario.build(dataset)
            repeat_chart.figure.canvas.draw()
            captured.extend(str(item.message) for item in warning_records)
        result["repeat_seconds"] = round(time.perf_counter() - repeated, 4)
        assert scenario.signature(chart) == scenario.signature(repeat_chart), "layout/data signature changed on repeat"
        result["checks"].append("repeat-run layout/data signature matched")
        result["file_sizes"] = {kind: path.stat().st_size for kind, path in paths.items()}
        result["warnings"] = sorted(set(captured + [line for line in warning_stream.getvalue().splitlines() if line]))
        result["status"] = "passed"
    except Exception as exc:
        result["exception"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()
    finally:
        for candidate in (chart, repeat_chart):
            if candidate is not None:
                plt.close(candidate.figure)
        result["completed_at"] = datetime.now(timezone.utc).isoformat()
    return result


def update_scenario_reports(results: list[dict]) -> None:
    """Persist attempts independently so filtered runs retain prior successes."""
    SCENARIO_REPORTS.mkdir(parents=True, exist_ok=True)
    for result in results:
        path = SCENARIO_REPORTS / f"{result['id']}.json"
        previous = {}
        if path.exists():
            try:
                previous = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                previous = {}
        record = {
            "id": result["id"],
            "scenario": result["scenario"],
            "engine": result["engine"],
            "last_attempt": result,
            "last_success": (
                result if result["status"] == "passed" else previous.get("last_success")
            ),
        }
        path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def load_scenario_reports() -> dict[str, dict]:
    records = {}
    for scenario in SCENARIOS:
        path = SCENARIO_REPORTS / f"{scenario.id}.json"
        if not path.exists():
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(record, dict):
            records[scenario.id] = record
    return records


def inspect_gallery_exports(result: dict | None) -> dict[str, dict]:
    inspected = {}
    for extension in ("png", "svg", "pdf"):
        relative = None if result is None else result.get("outputs", {}).get(extension)
        if not relative:
            inspected[extension] = {"valid": False, "path": None, "reason": "not generated"}
            continue
        path = ROOT / relative
        try:
            validate_export(path)
        except (AssertionError, OSError) as exc:
            inspected[extension] = {"valid": False, "path": relative, "reason": str(exc)}
        else:
            inspected[extension] = {"valid": True, "path": relative, "reason": None}
    return inspected


def format_timestamp(value: str | None) -> str:
    if not value:
        return "Unknown"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def write_gallery(current_results: list[dict], run_id: str) -> None:
    records = load_scenario_reports()
    current_ids = {result["id"] for result in current_results}
    sections = []
    engine_titles = (("flow", "Flow"), ("hierarchy", "Hierarchy"), ("geographic", "Geographic"))
    for engine, title in engine_titles:
        cards = []
        for scenario in (item for item in SCENARIOS if item.engine == engine):
            record = records.get(scenario.id, {})
            attempt = record.get("last_attempt")
            success = record.get("last_success")
            exports = inspect_gallery_exports(success)
            valid_count = sum(item["valid"] for item in exports.values())
            is_current = scenario.id in current_ids and attempt and attempt.get("run_id") == run_id
            if is_current and attempt["status"] == "passed":
                run_status = "Current run passed"
                status_class = "current"
            elif is_current:
                run_status = "Current run failed; previous successful artifacts shown"
                status_class = "failed"
            elif success:
                run_status = "Previous successful render"
                status_class = "historical"
            else:
                run_status = "Not yet successfully rendered"
                status_class = "failed"
            if success and valid_count != 3:
                run_status += "; artifacts incomplete"
                status_class = "failed"

            artifact_text = "All exports valid" if valid_count == 3 else f"{valid_count}/3 exports valid"
            source_kind = "Synthetic data" if success and success.get("synthetic") else "Sourced data"
            description = success.get("description", scenario.description) if success else scenario.description
            timestamp = format_timestamp(success.get("completed_at") if success else None)
            links = []
            for extension in ("png", "svg", "pdf"):
                export = exports[extension]
                if export["valid"]:
                    links.append(f'<a href="{html.escape(export["path"])}">{extension.upper()}</a>')
                else:
                    links.append(f'<span title="{html.escape(export["reason"])}">{extension.upper()} unavailable</span>')
            png = exports["png"]
            if png["valid"]:
                preview = (f'<a class="preview" href="{html.escape(png["path"])}">'
                           f'<img src="{html.escape(png["path"])}" '
                           f'alt="{html.escape(scenario.name)} PNG preview" loading="lazy"></a>')
            else:
                preview = '<div class="missing">PNG preview missing or corrupt</div>'
            cards.append(f"""<article class="card">
  <div class="card-head"><span class="number">{html.escape(scenario.id)}</span>
    <span class="status {status_class}">{html.escape(run_status)}</span></div>
  <h3>{html.escape(scenario.name)}</h3>
  <p class="description">{html.escape(description)}</p>
  {preview}
  <dl><div><dt>Engine</dt><dd>{html.escape(title)}</dd></div>
      <div><dt>Data</dt><dd>{html.escape(source_kind)}</dd></div>
      <div><dt>Last successful render</dt><dd>{html.escape(timestamp)}</dd></div>
      <div><dt>Artifacts</dt><dd>{html.escape(artifact_text)}</dd></div></dl>
  <nav>{' · '.join(links)}</nav>
</article>""")
        sections.append(f'<section><h2>{html.escape(title)}</h2><div class="grid">' + "\n".join(cards) + "</div></section>")

    gallery = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pix playground gallery</title>
<style>
:root{color-scheme:light;--paper:#f4f1e9;--ink:#1e252b;--muted:#687078;--line:#d8d2c5;--accent:#315f78;--ok:#2d6a4f;--old:#705d3d;--bad:#9b3d3d}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header,main{width:min(1500px,calc(100% - 2rem));margin:auto}header{padding:3.5rem 0 2rem;border-bottom:1px solid var(--line)}h1{margin:0;font:600 clamp(2.4rem,6vw,5.4rem)/.95 Georgia,serif;letter-spacing:-.035em}header p{max-width:720px;margin:1.2rem 0 0;color:var(--muted);font-size:1.05rem}
section{padding:2.5rem 0;border-bottom:1px solid var(--line)}h2{margin:0 0 1rem;font:600 1.65rem/1.1 Georgia,serif}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:1rem}.card{display:flex;flex-direction:column;min-width:0;padding:1rem;background:#fff;border:1px solid var(--line)}.card-head{display:flex;align-items:center;justify-content:space-between;gap:.75rem}.number{font:700 .8rem/1 ui-monospace,SFMono-Regular,monospace;color:var(--accent);letter-spacing:.12em}.status{padding:.3rem .5rem;border-radius:999px;font-size:.72rem;font-weight:700;text-align:right}.status.current{color:var(--ok);background:#e6f2eb}.status.historical{color:var(--old);background:#f2ecdf}.status.failed{color:var(--bad);background:#f8e8e8}h3{margin:.75rem 0 .2rem;font-size:1.2rem;line-height:1.2}.description{min-height:3em;margin:0 0 .85rem;color:var(--muted)}.preview{display:block;aspect-ratio:16/9;overflow:hidden;background:#e9e6de;border:1px solid #e2ded4}.preview img{width:100%;height:100%;object-fit:contain;display:block}.missing{display:grid;place-items:center;aspect-ratio:16/9;background:#eeeae2;color:var(--bad);border:1px dashed var(--line)}dl{margin:.9rem 0}dl div{display:grid;grid-template-columns:9rem 1fr;gap:.5rem;padding:.2rem 0}dt{color:var(--muted)}dd{margin:0;font-weight:600}nav{margin-top:auto;padding-top:.7rem;border-top:1px solid #ece8df}a{color:var(--accent);text-underline-offset:.15em}nav span{color:var(--muted)}footer{width:min(1500px,calc(100% - 2rem));margin:auto;padding:2rem 0 3rem;color:var(--muted)}
@media(max-width:540px){header{padding-top:2rem}.status{max-width:13rem}dl div{grid-template-columns:1fr}dd{margin-bottom:.25rem}}
</style></head><body>
<header><h1>Pix playground</h1><p>Ten reproducible consumer-style scenarios. Green cards were rendered in the latest run; tan cards show valid artifacts retained from earlier successful runs.</p></header>
<main>""" + "\n".join(sections) + """</main>
<footer>Static local gallery · no server or external assets required.</footer></body></html>
"""
    GALLERY.write_text(gallery, encoding="utf-8")
    redirect = """<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=../gallery.html">
<title>Pix gallery moved</title><p>The gallery moved to <a href="../gallery.html">playground/gallery.html</a>.</p>
"""
    (REPORTS / "gallery.html").write_text(redirect, encoding="utf-8")


def write_reports(results: list[dict], environment: dict, run_id: str) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "run_id": run_id,
               "environment": environment, "results": results}
    (REPORTS / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = ["# Pix playground results", "", "## Environment", ""]
    lines.extend(f"- **{key}:** {value}" for key, value in environment.items())
    lines.extend(["", "## Scenarios", "",
                  "| Scenario | Engine | Status | Render Time | Visual Issues | Notes |",
                  "|---|---|---:|---:|---|---|"])
    for item in results:
        notes = "; ".join(item["checks"][:2]) if item["status"] == "passed" else item["exception"]
        lines.append(f"| {item['id']} — {item['scenario']} | {item['engine']} | {item['status']} | "
                     f"{item['render_seconds'] if item['render_seconds'] is not None else '—'} s | "
                     f"{item['visual_issues']} | {notes} |")
    lines.extend(["", "Render time includes chart construction, bounds checks, and three exports. "
                  "Repeat time is recorded separately in `results.json`."])
    (REPORTS / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    issues = [item for item in results if item["visual_severity"] not in {"none", "unreviewed"} or item["status"] != "passed"]
    issue_lines = [
        "# Pix playground issues", "",
        "> Auto-generated for the latest run. Persistent resolved history and deferred limitations live in `known_issues.md`.", "",
    ]
    if not issues:
        issue_lines.append("No reproducible engine defects were identified in this run.")
    for item in issues:
        issue_lines.extend([
            f"## {item['id']} — {item['scenario']}", "",
            f"- **Severity:** {item['visual_severity'] if item['status'] == 'passed' else 'execution failure'}",
            f"- **Reproduction:** `python playground/run.py --scenario {item['id']}`",
            f"- **Actual:** {item['visual_issues'] if item['status'] == 'passed' else item['exception']}",
            "- **Expected:** Readable, unclipped output with unambiguous labels and guides.",
            "- **Production code changed:** No", "",
        ])
    (REPORTS / "issues.md").write_text("\n".join(issue_lines) + "\n", encoding="utf-8")

    update_scenario_reports(results)
    write_gallery(results, run_id)


def parse_args():
    parser = argparse.ArgumentParser(description="Run real-world Pix v0.3.0 playground scenarios.")
    parser.add_argument("--list", action="store_true", help="list scenarios and exit")
    parser.add_argument("--scenario", metavar="ID", help="run one scenario, for example 01")
    parser.add_argument("--engine", choices=("flow", "hierarchy", "geographic"), help="run one engine")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.list:
        for scenario in SCENARIOS:
            print(f"{scenario.id}  {scenario.engine:<10}  {scenario.name}")
        return 0
    selected = [scenario for scenario in SCENARIOS
                if (args.scenario is None or scenario.id == args.scenario.zfill(2))
                and (args.engine is None or scenario.engine == args.engine)]
    if not selected:
        print("No matching scenarios.", file=sys.stderr)
        return 2
    environment = {
        "Pix": pix.__version__, "Python": platform.python_version(),
        "Matplotlib": matplotlib.__version__, "Platform": platform.platform(),
        "Executable": Path(sys.executable).name,
    }
    notes = load_visual_notes()
    run_id = datetime.now(timezone.utc).isoformat()
    results = []
    for scenario in selected:
        print(f"[{scenario.id}/10] {scenario.name} ...", flush=True)
        result = run_scenario(scenario, notes, run_id)
        results.append(result)
        print(f"  {result['status']} ({result['render_seconds'] or '—'} s)")
    write_reports(results, environment, run_id)
    failures = sum(item["status"] != "passed" for item in results)
    print(f"Completed {len(results) - failures}/{len(results)} scenarios successfully.")
    print(f"Reports: {REPORTS}")
    print(f"Gallery: {GALLERY}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

