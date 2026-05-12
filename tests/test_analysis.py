from datetime import datetime, timedelta

from tracker.analysis import (
    PaceZoneProfile,
    RecordPoint,
    Segment,
    derive_pace_zone_profile,
    summarize_pace_zones,
)


def test_zone_summary_matches_moving_time():
    base = datetime(2026, 1, 1, 6, 0, 0)
    segments = [
        Segment(base, base + timedelta(seconds=300), 300.0, 1000.0, 3.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=600), 300.0, 1000.0, 4.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=900), 300.0, 1000.0, 5.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=1200), 300.0, 1000.0, 6.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=1500), 300.0, 1000.0, 7.0, True, None, None, None),
    ]
    profile = derive_pace_zone_profile(segments)
    summary = summarize_pace_zones(segments, profile)
    assert round(sum(row["seconds"] for row in summary), 4) == 1500.0
    assert round(sum(row["percent"] for row in summary), 1) == 100.0


def test_derived_profile_is_ordered():
    base = datetime(2026, 1, 1, 6, 0, 0)
    segments = [
        Segment(base, base + timedelta(seconds=100), 100.0, 200.0, 2.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=100), 100.0, 200.0, 3.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=100), 100.0, 200.0, 4.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=100), 100.0, 200.0, 5.0, True, None, None, None),
        Segment(base, base + timedelta(seconds=100), 100.0, 200.0, 6.0, True, None, None, None),
    ]
    profile = derive_pace_zone_profile(segments)
    thresholds = profile.speed_thresholds_mps
    assert thresholds == tuple(sorted(thresholds))

