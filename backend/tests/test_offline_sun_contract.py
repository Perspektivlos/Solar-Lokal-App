"""Offline SUN source contract and HTTP aliases; isolated fetchers, no hardware or DB writes."""
import asyncio
import pytest
import collectors
from phase2 import build_phase2_model


@pytest.mark.parametrize('trucki,expected', [
    ({'online': False, 'ac_display_w': 900, 'battery_power': -1000}, None),
    ({'online': False, 'battery_power': -1000}, None),
    ({'online': True, 'battery_power': -1000}, None),
    ({'online': True, 'ac_display_w': None, 'battery_power': -1000}, None),
    ({'online': True, 'ac_display_w': 900, 'battery_power': -1000}, 900),
    ({'online': True, 'ac_display_w': 0, 'battery_power': -1000}, 0),
    ({'online': True, 'ac_display_w': -10, 'battery_power': -1000}, 0),
])
def test_model_ac_and_dc_are_independent(trucki, expected):
    model = build_phase2_model({'trucki': trucki, 'smartshunt': {
        'status': 'current', 'power_w': -94, 'soc_pct': 92,
        'voltage_v': 52.36, 'current_a': -1.88}})
    assert model['summary']['inverter_ac_power_w'] == expected
    assert model['inverter_ac']['output_w'] == expected
    assert model['summary']['battery_power'] == -94
    assert model['battery_dc']['discharge_w'] == 94
    assert model['battery_dc']['soc_pct'] == 92
    assert model['battery_dc']['voltage_v'] == 52.36
    assert model['battery_dc']['current_a'] == -1.88


@pytest.mark.parametrize('payload,expected', [
    ({'ac_display_w': 900, 'battery_power': -1000}, 900),
    ({'ac_display': 800, 'battery_power': -1000}, 800),
    ({'ac_display_w': 0, 'ac_display': 800}, 0),
    ({'battery_power': -1000}, None),
])
def test_http_adapter_passes_authoritative_ac(monkeypatch, payload, expected):
    async def isolated_get(url):
        return payload
    monkeypatch.setattr(collectors, '_http_get', isolated_get)
    data = asyncio.run(collectors.fetch_trucki('TEST_isolated'))
    assert data['online'] is True
    assert data['ac_display_w'] == expected