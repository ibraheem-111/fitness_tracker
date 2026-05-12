from __future__ import annotations

import tempfile
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from .analysis import format_distance, format_duration, format_optional, format_pace


bp = Blueprint("web", __name__)


@bp.route("/")
def index():
    service = current_app.extensions["run_service"]
    runs = service.list_runs()
    profile = service.get_zone_profile()
    trend = service.trend_summary()
    return render_template(
        "index.html",
        runs=runs,
        profile=profile,
        trend=trend,
        format_distance=format_distance,
        format_duration=format_duration,
        format_pace=format_pace,
    )


@bp.route("/import", methods=["POST"])
def import_run():
    upload = request.files.get("fit_file")
    if upload is None or not upload.filename:
        flash("Choose a .fit file to import.", "error")
        return redirect(url_for("web.index"))
    if not upload.filename.lower().endswith(".fit"):
        flash("Only .fit files are supported in phase 1.", "error")
        return redirect(url_for("web.index"))

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".fit") as handle:
            upload.save(handle)
            temp_path = Path(handle.name)
        result = current_app.extensions["run_service"].import_fit(temp_path, upload.filename)
    except Exception as exc:  # noqa: BLE001
        flash(f"Import failed: {exc}", "error")
        return redirect(url_for("web.index"))
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

    if result.duplicate:
        flash("That run was already imported. Showing the existing analysis.", "info")
    else:
        flash("Run imported and analyzed.", "success")
    return redirect(url_for("web.run_detail", run_id=result.run_id))


@bp.route("/runs/<int:run_id>")
def run_detail(run_id: int):
    service = current_app.extensions["run_service"]
    run = service.get_run(run_id)
    if run is None:
        flash("Run not found.", "error")
        return redirect(url_for("web.index"))

    return render_template(
        "run_detail.html",
        run=run,
        format_distance=format_distance,
        format_duration=format_duration,
        format_optional=format_optional,
        format_pace=format_pace,
    )

