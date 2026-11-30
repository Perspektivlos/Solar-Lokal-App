"""Canonical switchover: public read-only contracts and isolated AC attribution regressions."""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')


@pytest.mark.parametrize('endpoint', ['/live', '/history?range=1h', '/today', '/alarms', '/diagnostics/raw', '/smartshunt-phase2/live'])
def test_public_no_objectid_and_contract(endpoint):
    response = requests.get(BASE_URL + '/api' + endpoint, timeout=30)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    def check(value):
        if isinstance(value, dict):
            assert '_id' not in value
            for child in value.values(): check(child)
        elif isinstance(value, list):
            for child in value: check(child)
    check(data)
    if endpoint == '/live':
        assert data['summary'] == data['phase2']['summary']
        for canonical, native in [('battery_power','power_w'),('battery_soc','soc_pct'),('battery_voltage_v','voltage_v'),('battery_current_a','current_a')]:
            assert data['summary'][canonical] == data['smartshunt'][native]
        assert data['summary']['inverter_ac_power_w'] == data['phase2']['inverter_ac']['output_w']
        assert 'legacy_summary' in data
    elif endpoint.startswith('/history'):
        assert isinstance(data['points'], list)
        for row in data['points']:
            assert row['battery_source'] in ('smartshunt','unavailable')
            if row['battery_source'] == 'unavailable':
                assert row['battery_power'] is None and row['battery_soc'] is None
    elif endpoint == '/today':
        assert isinstance(data['battery_dc_measurement_available'], bool)
        assert isinstance(data['inverter_ac_output_kwh'], (int,float))
    elif endpoint == '/alarms':
        assert data['count'] == len(data['alarms'])
    elif endpoint == '/diagnostics/raw':
        assert isinstance(data['victron']['batteries'],dict)
    else:
        assert data['battery_dc']['instance'] == 290


def test_unavailable_smartshunt_has_no_trucki_fallback():
    from phase2 import build_phase2_model
    data = build_phase2_model({'smartshunt':{'status':'unavailable'},'trucki':{'online':True,'battery_power':-900,'soc':80,'battery_voltage':52},'summary':{}})
    assert all(data['summary'][key] is None for key in ['battery_power','battery_soc','battery_voltage_v','battery_current_a'])
    assert data['summary']['inverter_ac_power_w'] is None


def test_offline_trucki_ignores_stale_ac_and_battery_values():
    from phase2 import build_phase2_model
    data = build_phase2_model({'smartshunt':{'status':'current','power_w':-94},'trucki':{'online':False,'ac_display_w':900,'battery_power':-1000},'summary':{}})
    assert data['summary']['battery_power'] == -94
    assert data['summary']['inverter_ac_power_w'] is None
    assert data['inverter_ac']['output_w'] is None


def test_canonical_alarm_ignores_legacy_battery_estimates():
    from alarms import evaluate_alarms
    data = {'demo_mode':True,'smartshunt':{'status':'current','soc_pct':70,'voltage_v':52,'alerts':[{'code':'TEST_native','label':'TEST warning','severity':'warning'}]},'trucki':{'soc':1,'battery_voltage':40},'victron':{'mppts':[{'battery_voltage':40}]}}
    alarms = evaluate_alarms(data)
    assert len(alarms) == 1 and alarms[0]['device'] == 'smartshunt'
    assert alarms[0]['message'] == 'TEST warning'


def test_historical_balance_projection_preserves_phase2_ac_attribution(monkeypatch):
    import server
    import routes
    start = datetime.now(timezone.utc).replace(hour=1,minute=0,second=0,microsecond=0)
    rows = [dict(ts=(start+timedelta(seconds=s)).isoformat(),phase2_source='smartshunt',pv_power=1000,pv_dc_power_w=600,pv_ac_power_w=400,house_power=500,grid_power=-800,battery_power=-1000,battery_charge_w=0,battery_discharge_w=1000,trucki_ac_output_w=900,smartshunt_dc_power_w=-1000,smartshunt_status='current') for s in [0,300]]
    class Cursor:
        def find(self, query, projection):
            self.rows = [{k:v for k,v in r.items() if projection.get(k)} for r in rows]
            return self
        def sort(self,*args): return self
        def limit(self,*args): return self
        async def to_list(self,*args): return list(self.rows)  # summarize_day sortiert aufsteigend
        async def _agen(self):
            for _ in (): yield _
        def aggregate(self,*args): return self._agen()
    class EmptyDays:
        def find(self,*args): return self
        def sort(self,*args): return self
        async def to_list(self,*args): return []
        def __aiter__(self): return self
        async def __anext__(self): raise StopAsyncIteration
    async def cfg(): return {}
    monkeypatch.setattr(routes,'get_config',cfg)
    monkeypatch.setattr(routes,'db',SimpleNamespace(snapshots=Cursor(),energy_days=EmptyDays()))
    expected = routes._summarize_energy_rows(rows)
    actual = asyncio.run(routes.energy_balance('day',14))['buckets'][0]
    assert actual['self_kwh'] == round(expected['self_consumption_kwh'],2), (actual,expected)


def test_house_ac_balance_uses_reported_ac_not_legacy_trucki_power(monkeypatch):
    import collectors
    async def shelly(*args): return {'online':True,'total_power':100}
    async def ahoy(*args): return {'online':True,'total_power':400}
    async def trucki(*args): return {'online':True,'battery_power':-1000,'ac_display_w':900}
    async def victron(*args): return {'online':True,'total_power':600,'mppts':[]}
    for name, fn in [('fetch_shelly',shelly),('fetch_ahoy',ahoy),('fetch_trucki',trucki),('fetch_victron',victron)]: monkeypatch.setattr(collectors,name,fn)
    cfg = {'demo_mode':False,'mqtt':{'enabled':False},'devices':{k:{'enabled':True,'ip':'TEST_isolated'} for k in ['shelly','ahoy','trucki','victron']}}
    data = asyncio.run(collectors.collect_live(cfg))
    assert data['summary']['house_power'] == data['summary']['pv_ac_power'] + data['summary']['inverter_ac_power_w'] + data['summary']['grid_power'], data['summary']