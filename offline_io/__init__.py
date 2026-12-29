"""Offline compatibility helpers for extractor entry points.

The extractors already persist their canonical CSV, parquet, and asset outputs
directly.  These helpers preserve the existing run/statistics control flow
without opening network or database connections.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from typing import Iterator, Optional


@dataclass
class RecordResult:
    """Neutral result returned when an optional series-recording hook is skipped."""

    rows_written: int = 0
    rows_added: int = 0
    rows_revised: int = 0

    @property
    def rows_unchanged(self) -> int:
        return self.rows_written - self.rows_added - self.rows_revised


@dataclass
class CagedRecordResult:
    sector: str = ""
    rows_written: int = 0
    rows_deleted: int = 0
    dates_touched: int = 0


@contextmanager
def track_run(extractor_name: str) -> Iterator[dict]:
    """Yield the statistics mapping expected by legacy extractor wrappers."""

    del extractor_name
    yield {
        "run_id": None,
        "rows_written": 0,
        "rows_added": 0,
        "rows_revised": 0,
        "rows_changed": None,
    }


def record_series(df, series_id: str, run_id=None, *, record_event: bool = True) -> RecordResult:
    """Skip the former remote series write while retaining caller compatibility."""

    del df, series_id, run_id, record_event
    return RecordResult()


def insert_caged_events(df, sector: str) -> CagedRecordResult:
    """Skip the former event-store write while retaining caller compatibility."""

    del df
    return CagedRecordResult(sector=sector)


def record_caged_sectors(rows) -> int:
    """Skip the former sector metadata write while retaining caller compatibility."""

    del rows
    return 0


def last_date(series_id: str) -> Optional[date]:
    """Return no remote watermark so extractors rely on their local files."""

    del series_id
    return None


__all__ = [
    "track_run",
    "record_series",
    "RecordResult",
    "insert_caged_events",
    "record_caged_sectors",
    "CagedRecordResult",
    "last_date",
]
