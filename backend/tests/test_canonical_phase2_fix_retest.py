"""Canonical fixes: projection, authoritative AC fallback and isolated selftest; no real DB writes."""
import asyncio
from types import SimpleNamespace

import pytest
import server
import routes
import collectors


@pytest.mark.parametrize('trucki,expected', [
    ({'ac_display_w': 900, 'battery_power': -1000}, 900),
    ({'ac_display_w': 0, 'battery_power': -1000}, 0),
    ({'ac_display_w': None, 'battery_power': -1000}, None),
    ({'battery_power': -1000}, None),
    ({'ac_display_w': -10, 'battery_power': -1000}, 0),
    ({'online': False, 'ac_display_w': 900, 'battery_power': -1000}, None),
])
def test_authoritative_ac_without_battery_fallback(monkeypatch, trucki, expected):
    async def shelly(*args): return {'online': True, 'total_power': 100}
    async def ahoy(*args): return {'online': True, 'total_power': 400}
    async def gateway(*args): return dict({'online': True}, **trucki)
    async def victron(*args): return {'online': True, 'total_power': 600, 'mppts': []}
    for name, fn in [('fetch_shelly', shelly), ('fetch_ahoy', ahoy), ('fetch_trucki', gateway), ('fetch_victron', victron)]:
        monkeypatch.setattr(collectors, name, fn)
    cfg = {'demo_mode': False, 'mqtt': {'enabled': False}, 'devices': {k: {'enabled': True, 'ip': 'TEST_isolated'} for k in ['shelly','ahoy','trucki','victron']}}
    data = asyncio.run(collectors.collect_live(cfg))
    assert data['summary']['inverter_ac_power_w'] == expected
    assert data['summary']['house_power'] == 500 + (expected or 0)


def test_energy_balance_projection_contains_all_phase2_fields(monkeypatch):
    captured = {}
    class Cursor:
        def find(self, query, projection): captured.update(projection); return self
        def sort(self, *args): return self
        def limit(self, *args): return self
        async def to_list(self, *args): return []
        async def _agen(self):
            for _ in (): yield _
        def aggregate(self, *args): return self._agen()
    async def cfg(): return {}
    monkeypatch.setattr(routes, 'get_config', cfg)
    monkeypatch.setattr(routes, 'db', SimpleNamespace(snapshots=Cursor(), energy_days=Cursor()))
    result = asyncio.run(routes.energy_balance('day', 14))
    assert result == {'period': 'day', 'buckets': []}
    assert all(captured.get(k) == 1 for k in ['phase2_source','pv_ac_power_w','pv_dc_power_w','trucki_ac_output_w','smartshunt_dc_power_w','smartshunt_status','smartshunt_received_at','house_ac_power_w'])


def test_selftest_includes_smartshunt_and_retention_without_real_db(monkeypatch):
    class Cursor:
        def find(self, *args): return self
        def sort(self, *args): return self
        def skip(self, *args): return self
        async def to_list(self, *args): return []
        async def insert_one(self, doc): return None
        async def estimated_document_count(self): return 0
    class FakeDB:
        snapshots = Cursor()
        selftest_runs = Cursor()
        async def command(self, *args): return {'ok': 1}
    async def config():
        return {'demo_mode': True, 'mqtt': {'enabled': False}, 'influx': {'enabled': False}, 'retention': {'enabled': False}, 'devices': {k: {'enabled': True, 'ip': 'TEST_isolated'} for k in ['shelly','ahoy','trucki','victron']}}
    monkeypatch.setattr(routes, 'db', FakeDB())
    monkeypatch.setattr(routes, 'get_config', config)
    result = asyncio.run(routes.diagnostics_run())
    names = [row['name'] for row in result['tests']]
    print('ISOLATED selftest actual checks:', names)
    assert 'SmartShunt IP65 300A' in names and 'DB-Retention' in names
    assert result['summary']['total'] == len(names) == 11