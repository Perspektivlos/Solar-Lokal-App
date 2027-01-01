# Tagesvergleich: public today API compatibility and isolated Berlin boundary/integration checks.
import ast
from verlauf import local_day_bounds, local_today, MAX_DAY_ROWS
import asyncio
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict
from types import SimpleNamespace

import pytest
import requests

BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')
FIELDS = {'pv_kwh', 'consumption_kwh', 'grid_import_kwh', 'grid_export_kwh',
          'self_consumption_kwh', 'autarky_pct', 'self_consumption_pct',
          'avg_pv_w', 'avg_house_w', 'battery_charge_kwh',
          'battery_discharge_kwh', 'pv_direct_kwh', 'battery_to_house_kwh',
          'pv_export_kwh', 'battery_export_kwh', 'battery_discharge_charge_pct',
          'round_trip_pct', 'measurement_available', 'sample_count', 'measured_duration_s'}
FIELDS.update({
    'phase2_measurement_available', 'battery_dc_charge_kwh', 'battery_dc_discharge_kwh',
    'inverter_ac_output_kwh', 'pv_ac_kwh', 'mppt_dc_kwh', 'house_ac_kwh',
    'phase2_grid_import_kwh', 'phase2_grid_export_kwh',
    'battery_dc_measurement_available', 'battery_dc_measured_duration_s',
    'inverter_ac_measurement_available', 'pv_ac_measurement_available',
    'mppt_dc_measurement_available', 'house_ac_measurement_available',
    'grid_measurement_available', 'source_note',
})
BOOL_FIELDS = {'measurement_available', 'phase2_measurement_available',
               'battery_dc_measurement_available', 'inverter_ac_measurement_available',
               'pv_ac_measurement_available', 'mppt_dc_measurement_available',
               'house_ac_measurement_available', 'grid_measurement_available'}


@pytest.mark.parametrize('params', [{}, {'day_offset': 0}, {'day_offset': 1}])
def test_today_public_contract(params):
    response = requests.get(f'{BASE_URL}/api/today', params=params, timeout=30)
    assert response.status_code == 200
    data = response.json()
    assert set(data) == FIELDS
    assert all(isinstance(data[key], bool) for key in BOOL_FIELDS)
    assert isinstance(data['source_note'], str)
    assert all(isinstance(v, (int, float)) and v >= 0 for k, v in data.items() if k not in BOOL_FIELDS | {'source_note'})
    print(params, data)


def test_today_public_default_matches_zero():
    default = requests.get(f'{BASE_URL}/api/today', timeout=30).json()
    explicit = requests.get(f'{BASE_URL}/api/today', params={'day_offset': 0}, timeout=30).json()
    assert set(default) == set(explicit) == FIELDS
    # Poller can add one snapshot between requests; allow only one sample's drift.
    for field in FIELDS - BOOL_FIELDS - {'source_note'}:
        assert abs(default[field] - explicit[field]) <= (5 if field.endswith('_w') else 1)
    for field in BOOL_FIELDS:
        assert default[field] == explicit[field]


@pytest.mark.parametrize('offset,month,day,shift,hours', [
    (0, 2, 18, 1, 24), (1, 2, 18, 1, 24),
    (1, 3, 30, 1, 23), (1, 10, 26, 2, 25),
])
def test_today_berlin_boundaries_and_energy(offset, month, day, shift, hours):
    # Execute the actual route body with a deterministic in-memory cursor; no API is mocked.
    now = datetime(2026, month, day, 12, 0, tzinfo=timezone.utc)
    start = now.replace(hour=0) - timedelta(days=offset, hours=shift)
    end = now if offset == 0 else start + timedelta(hours=hours)

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    def row(ts, power):
        return {'ts': ts.isoformat(), 'pv_power': power, 'house_power': power / 2,
                'grid_power': power / 4, 'battery_power': power / 8}

    rows = [row(start - timedelta(seconds=1), 999999), row(start, 1000),
            row(start + timedelta(minutes=5), 1000), row(end, 999999)]

    class Cursor:
        def find(self, query, projection):
            assert query == {'ts': {'$gte': start.isoformat(), '$lt': end.isoformat()}}
            assert projection == {'_id': 0}
            self.selected = [r for r in rows if query['ts']['$gte'] <= r['ts'] < query['ts']['$lt']]
            return self

        def sort(self, key, direction):
            assert (key, direction) == ('ts', 1)
            return self

        def limit(self, count):
            return self

        async def to_list(self, count):
            return self.selected

    tree = ast.parse((Path(__file__).parents[1] / 'routes.py').read_text(encoding='utf-8'))
    helper_names = {'_safe_power', '_charge_w', '_discharge_w', '_flow_components', '_summarize_energy_rows'}
    helper_tree = ast.parse((Path(__file__).parents[1] / 'energy_balance.py').read_text(encoding='utf-8'))
    helpers = [n for n in helper_tree.body if isinstance(n, ast.FunctionDef) and n.name in helper_names]
    route = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'today')
    route.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=helpers + [route], type_ignores=[]))
    namespace = dict(local_day_bounds=local_day_bounds, local_today=local_today, MAX_DAY_ROWS=MAX_DAY_ROWS) | {'datetime': FrozenDatetime, 'timezone': timezone, 'timedelta': timedelta,
                 'Dict': Dict, 'Any': Any, 'List': list, 'MAX_ENERGY_GAP_SECONDS': 600,
                 'db': SimpleNamespace(snapshots=Cursor())}
    exec(compile(module, 'routes.py', 'exec'), namespace)
    actual = asyncio.run(namespace['today'](offset))
    assert set(actual) == FIELDS
    assert actual['pv_kwh'] == pytest.approx(0.083, abs=0.001)
    assert actual['consumption_kwh'] == pytest.approx(0.042, abs=0.001)
    assert actual['battery_charge_kwh'] == pytest.approx(0.010, abs=0.001)
    assert actual['battery_discharge_kwh'] == 0
    assert actual['measurement_available'] is True
    assert actual['sample_count'] == 2
    assert actual['measured_duration_s'] == 300