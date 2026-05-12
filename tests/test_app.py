from pathlib import Path

import pytest

from tracker import create_app


FIXTURE_FIT = Path("/home/ibraheem/Downloads/Night_Run.fit")


@pytest.fixture
def app(tmp_path):
    instance_path = tmp_path / "instance"
    app = create_app(
        {
            "TESTING": True,
            "INSTANCE_PATH": instance_path,
            "DATABASE": instance_path / "fitness_tracker.db",
            "UPLOAD_DIR": instance_path / "uploads",
        }
    )
    return app


def test_import_fit_creates_run_and_profile(app):
    if not FIXTURE_FIT.exists():
        pytest.skip("Night_Run.fit is not available in Downloads.")
    service = app.extensions["run_service"]
    result = service.import_fit(FIXTURE_FIT, FIXTURE_FIT.name)
    run = service.get_run(result.run_id)
    profile = service.get_zone_profile()

    assert result.duplicate is False
    assert run["distance_m"] > 10000
    assert run["heart_rate_available"] == 0
    assert len(run["zone_results"]) == 5
    assert round(sum(zone["seconds"] for zone in run["zone_results"])) == round(run["moving_time_sec"])
    assert profile is not None


def test_duplicate_import_returns_existing_run(app):
    if not FIXTURE_FIT.exists():
        pytest.skip("Night_Run.fit is not available in Downloads.")
    service = app.extensions["run_service"]
    first = service.import_fit(FIXTURE_FIT, FIXTURE_FIT.name)
    second = service.import_fit(FIXTURE_FIT, FIXTURE_FIT.name)

    assert first.run_id == second.run_id
    assert second.duplicate is True
