from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fitparse import FitFile

from .analysis import (
    MIN_MOVING_SPEED_MPS,
    RecordPoint,
    Segment,
    average_optional,
    compute_split_metrics,
)


@dataclass(frozen=True)
class ParsedRun:
    activity_type: str
    start_time: datetime
    elapsed_time_sec: float
    moving_time_sec: float
    distance_m: float
    avg_pace_sec_per_km: float | None
    moving_pace_sec_per_km: float | None
    total_ascent_m: float | None
    total_descent_m: float | None
    cadence_spm: float | None
    heart_rate_bpm: float | None
    heart_rate_available: bool
    points: list[RecordPoint]
    segments: list[Segment]
    splits: list[dict]
    split_metrics: dict


def parse_fit_file(file_path: Path) -> ParsedRun:
    fit = FitFile(str(file_path))
    session_message = next(iter(fit.get_messages("session")), None)
    if session_message is None:
        raise ValueError("No session message found in FIT file.")

    session = {
        field.name: field.value
        for field in session_message
        if field.value is not None
    }
    raw_points = _merge_record_messages(fit)
    points = _record_points(raw_points)
    segments = _build_segments(points)
    splits, split_metrics = compute_split_metrics(points)

    moving_time_sec = sum(segment.duration_sec for segment in segments if segment.moving)
    distance_m = session.get("total_distance")
    if distance_m is None and points and points[-1].distance_m is not None:
        distance_m = points[-1].distance_m
    if distance_m is None:
        distance_m = sum(segment.distance_m for segment in segments)

    cadence_values = [
        (segment.cadence_spm, segment.duration_sec)
        for segment in segments
        if segment.moving and segment.cadence_spm is not None
    ]
    heart_rate_values = [
        (segment.heart_rate_bpm, segment.duration_sec)
        for segment in segments
        if segment.moving and segment.heart_rate_bpm is not None
    ]

    avg_pace_sec_per_km = (session.get("total_elapsed_time") / (distance_m / 1000.0)) if distance_m else None
    moving_pace_sec_per_km = (moving_time_sec / (distance_m / 1000.0)) if distance_m and moving_time_sec else None

    return ParsedRun(
        activity_type=session.get("sport", "running"),
        start_time=session["start_time"],
        elapsed_time_sec=float(session.get("total_elapsed_time", moving_time_sec)),
        moving_time_sec=moving_time_sec,
        distance_m=float(distance_m),
        avg_pace_sec_per_km=avg_pace_sec_per_km,
        moving_pace_sec_per_km=moving_pace_sec_per_km,
        total_ascent_m=_coerce_float(session.get("total_ascent")),
        total_descent_m=_coerce_float(session.get("total_descent")),
        cadence_spm=average_optional(cadence_values),
        heart_rate_bpm=average_optional(heart_rate_values),
        heart_rate_available=bool(heart_rate_values),
        points=points,
        segments=segments,
        splits=splits,
        split_metrics=split_metrics,
    )


def _merge_record_messages(fit: FitFile) -> list[dict]:
    merged: dict[datetime, dict] = {}
    for message in fit.get_messages("record"):
        row = {field.name: field.value for field in message if field.value is not None}
        timestamp = row.get("timestamp")
        if timestamp is None:
            continue
        merged.setdefault(timestamp, {}).update(row)
    return [merged[key] for key in sorted(merged)]


def _record_points(raw_points: list[dict]) -> list[RecordPoint]:
    points = []
    for row in raw_points:
        speed = row.get("enhanced_speed", row.get("speed"))
        points.append(
            RecordPoint(
                timestamp=row["timestamp"],
                distance_m=_coerce_float(row.get("distance")),
                speed_mps=_coerce_float(speed),
                altitude_m=_coerce_float(row.get("enhanced_altitude")),
                heart_rate_bpm=_coerce_float(row.get("heart_rate")),
                cadence_spm=_coerce_float(row.get("cadence")),
            )
        )
    return points


def _build_segments(points: list[RecordPoint]) -> list[Segment]:
    segments = []
    for index in range(len(points) - 1):
        current = points[index]
        following = points[index + 1]
        duration_sec = (following.timestamp - current.timestamp).total_seconds()
        if duration_sec <= 0:
            continue

        distance_delta = 0.0
        if current.distance_m is not None and following.distance_m is not None:
            distance_delta = max(0.0, following.distance_m - current.distance_m)
        derived_speed = (distance_delta / duration_sec) if duration_sec > 0 else None

        speed = current.speed_mps
        if derived_speed is not None and derived_speed > 0:
            speed = derived_speed
        if speed is None:
            speed = 0.0

        altitude_delta = None
        if current.altitude_m is not None and following.altitude_m is not None:
            altitude_delta = following.altitude_m - current.altitude_m

        moving = speed >= MIN_MOVING_SPEED_MPS
        segment_distance = distance_delta
        if moving and segment_distance <= 0:
            segment_distance = speed * duration_sec
        segments.append(
            Segment(
                start_time=current.timestamp,
                end_time=following.timestamp,
                duration_sec=duration_sec,
                distance_m=segment_distance,
                speed_mps=speed,
                moving=moving,
                altitude_delta_m=altitude_delta,
                heart_rate_bpm=current.heart_rate_bpm,
                cadence_spm=current.cadence_spm,
            )
        )
    return segments


def _coerce_float(value) -> float | None:
    if value is None:
        return None
    return float(value)
