"""Tests for the DB retention (snapshot cleanup) logic."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

import server


class _FakeResult:
    def __init__(self, n): self.deleted_count = n


class _FakeSnapshots:
    def __init__(self, data): self.data = data

    async def delete_many(self, query):
        cutoff = query["ts"]["$lt"]
        before = len(self.data)
        self.data = [d for d in self.data if d["ts"] >= cutoff]
        return _FakeResult(before - len(self.data))


class _FakeDB:
    def __init__(self, data): self.snapshots = _FakeSnapshots(data)


def test_cleanup_snapshots_deletes_only_old(monkeypatch):
    """_cleanup_snapshots_once must delete snapshots older than N days
    and leave newer ones untouched."""
    now = datetime.now(timezone.utc)
    docs = [
        {"ts": (now - timedelta(days=45)).isoformat(), "pv_power": 1},
        {"ts": (now - timedelta(days=31)).isoformat(), "pv_power": 2},
        {"ts": (now - timedelta(days=29)).isoformat(), "pv_power": 3},
        {"ts": (now - timedelta(hours=1)).isoformat(), "pv_power": 4},
    ]
    fake = _FakeDB(list(docs))
    monkeypatch.setattr(server, "db", fake)

    deleted = asyncio.run(server._cleanup_snapshots_once(30))
    assert deleted == 2
    remaining_ts = [d["ts"] for d in fake.snapshots.data]
    assert len(remaining_ts) == 2
    for ts in remaining_ts:
        assert (now - datetime.fromisoformat(ts)).days < 30


def test_cleanup_snapshots_disabled_when_zero_days(monkeypatch):
    called = {"n": 0}

    class Snaps:
        async def delete_many(self, query):
            called["n"] += 1
            raise AssertionError("should not be called")

    class DB:
        snapshots = Snaps()

    monkeypatch.setattr(server, "db", DB())
    assert asyncio.run(server._cleanup_snapshots_once(0)) == 0
    assert asyncio.run(server._cleanup_snapshots_once(-5)) == 0
    assert called["n"] == 0


def test_default_config_has_retention():
    ret = server.DEFAULT_CONFIG.get("retention")
    assert ret is not None
    assert ret["enabled"] is True
    assert ret["days"] == 21


@pytest.mark.parametrize("archive_fails", [False, True])
def test_retention_archives_device_days_before_snapshot_cleanup(monkeypatch, archive_fails):
    today = server.local_today()
    archive = AsyncMock(side_effect=RuntimeError("archiving failed") if archive_fails else None)

    async def delete(days):
        assert days == 21
        archive.assert_awaited_once()
        return 0

    cleanup = AsyncMock(side_effect=delete)
    monkeypatch.setattr(server, "get_config", AsyncMock(return_value={"retention": {"days": 21}}))
    monkeypatch.setattr(server, "local_today", lambda: today)
    monkeypatch.setattr(server, "_retention_state", {"total_deleted": 0})
    monkeypatch.setattr(server, "ensure_days", AsyncMock())
    monkeypatch.setattr(server, "stored_days", archive)
    monkeypatch.setattr(server, "_cleanup_snapshots_once", cleanup)
    monkeypatch.setattr(server, "_cleanup_alarm_events_once", AsyncMock(return_value=0))
    monkeypatch.setattr(server.asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError()]))

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(server.retention_loop())

    archive.assert_awaited_once_with(server.db, today - timedelta(days=21), today - timedelta(days=1),
                                    today - timedelta(days=20), today)
    assert cleanup.await_count == int(not archive_fails)
