"""Browser-only MOCKED Trucki failure states; read-only public requests, no hardware writes."""
import copy
import json
from pathlib import Path
from playwright.async_api import expect


async def run(page):
    base = page.url.rstrip('/')
    results = []
    runtime_errors = []
    page.on('pageerror', lambda error: runtime_errors.append(str(error)))
    async def check(label, action):
        try:
            await action()
            results.append({'test': label, 'passed': True})
            print('PASS', label)
        except Exception as exc:
            results.append({'test': label, 'passed': False, 'detail': str(exc)})
            print('FAIL', label, str(exc))
    response = await page.request.get(base + '/api/live')
    assert response.status == 200
    original = await response.json()
    payload = copy.deepcopy(original)
    payload['smartshunt'].update(status='current', power_w=-94, soc_pct=92, voltage_v=52.36, current_a=-1.88)
    for summary in [payload['summary'], payload['phase2']['summary']]:
        summary.update(battery_power=-94, battery_charge_w=0, battery_discharge_w=94, battery_soc=92,
                       battery_voltage_v=52.36, battery_current_a=-1.88, battery_data_status='current',
                       pv_power=0, pv_ac_power=0, pv_dc_power=0, grid_power=584, house_power=584)
    async def mocked_live(route):
        await route.fulfill(json=payload)
    await page.route('**/api/live', mocked_live)
    await page.evaluate("localStorage.setItem('solar.motionPref','off');localStorage.setItem('solar.flowOn','1')")
    states = [('offline-stale', False, 900, None), ('offline-missing', False, None, None),
              ('online-missing', True, None, None), ('online-positive', True, 80, 80), ('online-zero', True, 0, 0)]
    for width, height in [(1920, 800), (390, 844)]:
        await page.set_viewport_size({'width': width, 'height': height})
        for state, online, raw_ac, ac in states:
            payload['trucki'].update(online=online, ac_display_w=raw_ac, battery_power=-1000,
                                    target_w=300, max_power_w=1800)
            for summary in [payload['summary'], payload['phase2']['summary']]:
                summary.update(inverter_ac_power_w=ac, house_power=584 + (ac or 0))
            payload['phase2']['inverter_ac'].update(online=online, output_w=ac)
            await page.goto(base + '/')
            await page.get_by_test_id('dashboard').wait_for(timeout=20000)
            for mode in ['compact', 'detail', 'auto']:
                await page.get_by_test_id('flow-view-' + mode).click(force=True)
                async def flow_contract():
                    text = await page.get_by_test_id('flow-sun2000-power').text_content()
                    assert ('–' in text) if ac is None else (str(ac) in text), text
                    node = await page.get_by_test_id('flow-sun2000').text_content()
                    if ac is None:
                        assert 'Offline' in node, node
                    for edge in ['battery-sun2000', 'sun2000-house']:
                        for layer in ['channel', 'photons']:
                            count = await page.get_by_test_id('flow-' + layer + '-' + edge).count()
                            assert count == (1 if ac and ac > 20 else 0), (edge, layer, count)
                    assert '94' in await page.get_by_test_id('flow-battery-power').text_content()
                    assert '92' in await page.get_by_test_id('flow-battery-percent').text_content()
                    assert await page.get_by_test_id('flow-battery-emblem').locator('animateTransform').count() == 1
                await check(f'{width} {state} {mode} source/flow contract', flow_contract)
            async def card_contract():
                actual = await page.get_by_test_id('trucki-power').inner_text()
                assert ('–' in actual) if ac is None else (str(ac) in actual), actual
                status = await page.get_by_test_id('trucki-peak').inner_text()
                assert ('AC online' if online else 'AC offline') in status, status
                assert '52,36' in await page.get_by_test_id('smartshunt-main-voltage').inner_text()
                assert '-1,88' in await page.get_by_test_id('smartshunt-main-current').inner_text()
                assert '92' in await page.get_by_test_id('smartshunt-main-soc').inner_text()
            await check(f'{width} {state} Trucki card + independent SmartShunt', card_contract)
            if state == 'offline-stale':
                async def inspector_contract():
                    await page.get_by_test_id('flow-sun2000').evaluate('(e)=>e.scrollIntoView({block:"center"})')
                    await page.get_by_test_id('flow-sun2000').click(force=True)
                    await expect(page.get_by_test_id('flow-inspector')).to_be_visible()
                    actual = await page.get_by_test_id('flow-inspector-value-1').inner_text()
                    print('MOCKED offline stale inspector Soll/Ist:', actual)
                    assert '900' not in actual, actual
                await check(f'{width} offline stale inspector hides stale Ist', inspector_contract)
                await page.mouse.move(0, 0)
                await page.get_by_test_id('energy-flow-panel').scroll_into_view_if_needed()
                await page.screenshot(path=f'/app/test_reports/browser-offline-49/offline-{width}.jpeg', quality=40, full_page=False)
            async def layout_contract():
                assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                duplicates = await page.evaluate('''() => {
                    const ids=[...document.querySelectorAll('[data-testid]')].map(e=>e.dataset.testid);
                    return ids.filter((id,i)=>ids.indexOf(id)!==i);
                }''')
                assert not duplicates, duplicates
            await check(f'{width} {state} no overflow/duplicate testids', layout_contract)
    async def runtime_contract():
        assert not runtime_errors, runtime_errors
    await check('no browser runtime exceptions', runtime_contract)
    error_text = await page.evaluate('''() => {
        const errorElements = Array.from(document.querySelectorAll('.error, [class*="error"], [id*="error"]'));
        return errorElements.map(el => el.textContent).join(", ");
    }''')
    print(f'Found error message: {error_text}' if error_text else 'No error messages found on the page')
    await page.unroute('**/api/live', mocked_live)
    Path('/app/test_reports/ui_offline_results_49.json').write_text(json.dumps(results, indent=2))
    return results