from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .analysis import (
    PaceZoneProfile,
    derive_pace_zone_profile,
    pace_band_labels,
    summarize_pace_zones,
    summarize_run_trend,
)
from .fit_importer import ParsedRun, parse_fit_file


@dataclass(frozen=True)
class ImportResult:
    run_id: int
    duplicate: bool


class RunImportService:
    def __init__(self, database_path: Path, upload_dir: Path):
        self.database_path = Path(database_path)
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def import_fit(self, source_path: Path, source_name: str, source_type: str = "manual_fit") -> ImportResult:
        checksum = sha256_file(source_path)
        existing = self._fetch_one("SELECT id FROM runs WHERE checksum = ?", (checksum,))
        if existing:
            return ImportResult(run_id=existing["id"], duplicate=True)

        stored_path = self.upload_dir / f"{checksum}.fit"
        shutil.copy2(source_path, stored_path)

        parsed = parse_fit_file(stored_path)
        profile_id, profile = self._get_or_create_profile(parsed, source_name)
        zone_results = summarize_pace_zones(parsed.segments, profile)

        run_id = self._insert_run(
            checksum=checksum,
            source_name=source_name,
            source_type=source_type,
            parsed=parsed,
            pace_zone_profile_id=profile_id,
            zone_results=zone_results,
        )
        return ImportResult(run_id=run_id, duplicate=False)

    def list_runs(self) -> list[dict]:
        rows = self._fetch_all(
            """
            SELECT id, source_name, start_time, distance_m, moving_time_sec, moving_pace_sec_per_km
            FROM runs
            ORDER BY start_time DESC
            """
        )
        return [dict(row) for row in rows]

    def get_run(self, run_id: int) -> dict | None:
        row = self._fetch_one("SELECT * FROM runs WHERE id = ?", (run_id,))
        if row is None:
            return None
        data = dict(row)
        data["metrics"] = json.loads(data["metrics_json"])
        data["splits"] = json.loads(data["splits_json"])
        data["zone_results"] = json.loads(data["zone_results_json"])
        data["zone_profile"] = self.get_zone_profile(data["pace_zone_profile_id"])
        return data

    def get_zone_profile(self, profile_id: int | None = None) -> dict | None:
        if profile_id is None:
            row = self._fetch_one("SELECT * FROM zone_profiles ORDER BY id DESC LIMIT 1")
        else:
            row = self._fetch_one("SELECT * FROM zone_profiles WHERE id = ?", (profile_id,))
        if row is None:
            return None
        data = dict(row)
        profile = PaceZoneProfile(tuple(json.loads(data["thresholds_json"])))
        return {
            "id": data["id"],
            "created_at": data["created_at"],
            "source_label": data["source_label"],
            "speed_thresholds_mps": list(profile.speed_thresholds_mps),
            "labels": pace_band_labels(profile),
        }

    def trend_summary(self) -> dict:
        return summarize_run_trend(self.list_runs())

    def _get_or_create_profile(self, parsed: ParsedRun, source_name: str) -> tuple[int, PaceZoneProfile]:
        existing = self._fetch_one("SELECT * FROM zone_profiles ORDER BY id ASC LIMIT 1")
        if existing:
            thresholds = tuple(json.loads(existing["thresholds_json"]))
            return existing["id"], PaceZoneProfile(thresholds)

        profile = derive_pace_zone_profile(parsed.segments)
        profile_id = self._execute(
            """
            INSERT INTO zone_profiles (created_at, source_label, thresholds_json)
            VALUES (?, ?, ?)
            """,
            (
                utcnow_iso(),
                source_name,
                json.dumps(list(profile.speed_thresholds_mps)),
            ),
        )
        return profile_id, profile

    def _insert_run(
        self,
        *,
        checksum: str,
        source_name: str,
        source_type: str,
        parsed: ParsedRun,
        pace_zone_profile_id: int,
        zone_results: list[dict],
    ) -> int:
        metrics = {
            "activity_type": parsed.activity_type,
            "elapsed_time_sec": parsed.elapsed_time_sec,
            "moving_time_sec": parsed.moving_time_sec,
            "distance_m": parsed.distance_m,
            "avg_pace_sec_per_km": parsed.avg_pace_sec_per_km,
            "moving_pace_sec_per_km": parsed.moving_pace_sec_per_km,
            "total_ascent_m": parsed.total_ascent_m,
            "total_descent_m": parsed.total_descent_m,
            "cadence_spm": parsed.cadence_spm,
            "heart_rate_bpm": parsed.heart_rate_bpm,
            "heart_rate_available": parsed.heart_rate_available,
            "split_metrics": parsed.split_metrics,
        }
        return self._execute(
            """
            INSERT INTO runs (
                source_type, source_name, checksum, imported_at, activity_type, start_time,
                elapsed_time_sec, moving_time_sec, distance_m, avg_pace_sec_per_km,
                moving_pace_sec_per_km, total_ascent_m, total_descent_m, cadence_spm,
                heart_rate_bpm, heart_rate_available, pace_zone_profile_id,
                metrics_json, splits_json, zone_results_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source_type,
                source_name,
                checksum,
                utcnow_iso(),
                parsed.activity_type,
                parsed.start_time.isoformat(),
                parsed.elapsed_time_sec,
                parsed.moving_time_sec,
                parsed.distance_m,
                parsed.avg_pace_sec_per_km,
                parsed.moving_pace_sec_per_km,
                parsed.total_ascent_m,
                parsed.total_descent_m,
                parsed.cadence_spm,
                parsed.heart_rate_bpm,
                1 if parsed.heart_rate_available else 0,
                pace_zone_profile_id,
                json.dumps(metrics),
                json.dumps(parsed.splits),
                json.dumps(zone_results),
            ),
        )

    def _connect(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _execute(self, query: str, params: tuple) -> int:
        with self._connect() as conn:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor.lastrowid

    def _fetch_one(self, query: str, params: tuple = ()):
        with self._connect() as conn:
            return conn.execute(query, params).fetchone()

    def _fetch_all(self, query: str, params: tuple = ()):
        with self._connect() as conn:
            return conn.execute(query, params).fetchall()


def sha256_file(file_path: Path) -> str:
    digest = hashlib.sha256()
    with open(file_path, "rb") as handle:
        for chunk in iter(lambda: handle.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

