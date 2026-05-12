from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from statistics import mean, pstdev
from typing import Iterable


MIN_MOVING_SPEED_MPS = 0.75


@dataclass(frozen=True)
class RecordPoint:
    timestamp: datetime
    distance_m: float | None
    speed_mps: float | None
    altitude_m: float | None
    heart_rate_bpm: float | None
    cadence_spm: float | None


@dataclass(frozen=True)
class Segment:
    start_time: datetime
    end_time: datetime
    duration_sec: float
    distance_m: float
    speed_mps: float
    moving: bool
    altitude_delta_m: float | None
    heart_rate_bpm: float | None
    cadence_spm: float | None


@dataclass(frozen=True)
class PaceZoneProfile:
    speed_thresholds_mps: tuple[float, float, float, float]


def moving_segments(segments: Iterable[Segment]) -> list[Segment]:
    return [segment for segment in segments if segment.moving and segment.duration_sec > 0]


def derive_pace_zone_profile(segments: Iterable[Segment]) -> PaceZoneProfile:
    weighted_speeds = [(segment.speed_mps, segment.duration_sec) for segment in moving_segments(segments)]
    if not weighted_speeds:
        raise ValueError("Cannot derive pace zones without moving segments.")
    thresholds = tuple(
        weighted_quantile(weighted_speeds, quantile)
        for quantile in (0.2, 0.4, 0.6, 0.8)
    )
    return PaceZoneProfile(speed_thresholds_mps=thresholds)


def weighted_quantile(weighted_values: list[tuple[float, float]], quantile: float) -> float:
    if not 0 < quantile < 1:
        raise ValueError("Quantile must be between 0 and 1.")
    total_weight = sum(weight for _, weight in weighted_values)
    if total_weight <= 0:
        raise ValueError("Total weight must be positive.")

    threshold = total_weight * quantile
    cumulative = 0.0
    for value, weight in sorted(weighted_values, key=lambda item: item[0]):
        cumulative += weight
        if cumulative >= threshold:
            return value
    return sorted(weighted_values, key=lambda item: item[0])[-1][0]


def zone_index_for_speed(speed_mps: float, profile: PaceZoneProfile) -> int:
    thresholds = profile.speed_thresholds_mps
    if speed_mps <= thresholds[0]:
        return 1
    if speed_mps <= thresholds[1]:
        return 2
    if speed_mps <= thresholds[2]:
        return 3
    if speed_mps <= thresholds[3]:
        return 4
    return 5


def summarize_pace_zones(segments: Iterable[Segment], profile: PaceZoneProfile) -> list[dict]:
    buckets = {index: 0.0 for index in range(1, 6)}
    total_moving_time = 0.0
    for segment in moving_segments(segments):
        zone = zone_index_for_speed(segment.speed_mps, profile)
        buckets[zone] += segment.duration_sec
        total_moving_time += segment.duration_sec

    rows = []
    for index in range(1, 6):
        seconds = buckets[index]
        rows.append(
            {
                "zone": index,
                "seconds": seconds,
                "percent": (seconds / total_moving_time * 100.0) if total_moving_time else 0.0,
            }
        )
    return rows


def compute_split_metrics(points: list[RecordPoint]) -> tuple[list[dict], dict]:
    distance_points = [(point.timestamp, point.distance_m) for point in points if point.distance_m is not None]
    if len(distance_points) < 2:
        return [], {"split_stddev_sec": None, "split_range_sec": None}

    splits = []
    next_mark = 1000.0
    previous_mark_time = distance_points[0][0]

    for idx in range(1, len(distance_points)):
        prev_time, prev_distance = distance_points[idx - 1]
        current_time, current_distance = distance_points[idx]
        if prev_distance is None or current_distance is None:
            continue
        if current_distance <= prev_distance:
            continue
        while current_distance >= next_mark:
            fraction = (next_mark - prev_distance) / (current_distance - prev_distance)
            crossed_time = prev_time + (current_time - prev_time) * fraction
            split_duration = (crossed_time - previous_mark_time).total_seconds()
            splits.append(
                {
                    "split_km": int(next_mark / 1000),
                    "duration_sec": split_duration,
                    "pace_sec_per_km": split_duration,
                }
            )
            previous_mark_time = crossed_time
            next_mark += 1000.0

    if not splits:
        return [], {"split_stddev_sec": None, "split_range_sec": None}

    split_paces = [split["pace_sec_per_km"] for split in splits]
    metrics = {
        "split_stddev_sec": pstdev(split_paces) if len(split_paces) > 1 else 0.0,
        "split_range_sec": max(split_paces) - min(split_paces),
    }
    return splits, metrics


def average_optional(values: list[tuple[float, float]]) -> float | None:
    if not values:
        return None
    total_weight = sum(weight for _, weight in values)
    if total_weight <= 0:
        return None
    return sum(value * weight for value, weight in values) / total_weight


def format_pace(seconds_per_km: float | None) -> str:
    if seconds_per_km is None:
        return "n/a"
    minutes = int(seconds_per_km // 60)
    seconds = int(round(seconds_per_km % 60))
    if seconds == 60:
        minutes += 1
        seconds = 0
    return f"{minutes}:{seconds:02d}/km"


def format_duration(total_seconds: float | None) -> str:
    if total_seconds is None:
        return "n/a"
    rounded = int(round(total_seconds))
    hours, rem = divmod(rounded, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def format_distance(distance_m: float | None) -> str:
    if distance_m is None:
        return "n/a"
    return f"{distance_m / 1000:.2f} km"


def format_optional(value: float | None, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    if suffix:
        return f"{value:.1f} {suffix}"
    return f"{value:.1f}"


def pace_band_labels(profile: PaceZoneProfile) -> list[str]:
    thresholds = list(profile.speed_thresholds_mps)
    paces = [1000.0 / speed for speed in thresholds]
    return [
        f">= {format_pace(paces[0])}",
        f"{format_pace(paces[1])} to {format_pace(paces[0])}",
        f"{format_pace(paces[2])} to {format_pace(paces[1])}",
        f"{format_pace(paces[3])} to {format_pace(paces[2])}",
        f"<= {format_pace(paces[3])}",
    ]


def summarize_run_trend(runs: list[dict]) -> dict:
    if not runs:
        return {"total_runs": 0, "total_distance_m": 0.0, "avg_moving_pace_sec_per_km": None}
    moving_paces = [run["moving_pace_sec_per_km"] for run in runs if run["moving_pace_sec_per_km"]]
    return {
        "total_runs": len(runs),
        "total_distance_m": sum(run["distance_m"] for run in runs),
        "avg_moving_pace_sec_per_km": mean(moving_paces) if moving_paces else None,
    }

