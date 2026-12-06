"""Canonical bug-fix acceptance; browser-only MOCKED failure/offline states, no config/DB changes."""
import copy
from playwright.async_api import expect


async def run(page):
    base = page.url.split('/smartshunt-phase2')[0].rstrip('/')
    results = []
    async def check(label, fn):
        try:
            await fn()
            results.append([label, True]); print('PASS', label)
        except Exception as exc:
            results.append([label, False, str(exc)]); print('FAIL', label, str(exc))
    await page.set_viewport_size({'width': 1920, 'height': 800})
    live = await (await page.request.get(base+'/api/live')).json()
    offline = copy.deepcopy(live)
    offline['trucki'].update(online=False, ac_display_w=None, battery_power=None, target_w=None, max_power_w=None, zepc=None, ac_output=None)
    for summary in [offline['summary'], offline['phase2']['summary']]: summary['inverter_ac_power_w'] = None
    async def mock_live(route): await route.fulfill(json=offline)
    await page.route('**/api/live', mock_live)
    for width,height in [(1920,800),(390,844)]:
        offline['trucki'].update(online=False, ac_display_w=None, battery_power=None, target_w=None, max_power_w=None, zepc=None, ac_output=None)
        for summary in [offline['summary'], offline['phase2']['summary']]: summary['inverter_ac_power_w'] = None
        await page.set_viewport_size({'width':width,'height':height})
        async def offline_readouts():
            await page.goto(base+'/')
            await page.get_by_test_id('dashboard').wait_for()
            for mode in ['compact','detail','auto']:
                await page.get_by_test_id('flow-view-'+mode).click(force=True)
                assert '–' in await page.get_by_test_id('flow-sun2000-power').text_content()
                assert '–' in await page.get_by_test_id('flow-sun2000-percent').text_content()
                assert 'offline' in (await page.get_by_test_id('flow-sun2000').text_content()).lower()
            assert '–' in await page.get_by_test_id('trucki-power').inner_text()
            assert 'offline' in (await page.get_by_test_id('trucki-peak').inner_text()).lower()
            assert '–' in await page.get_by_test_id('smartshunt-main-ac').inner_text()
            assert '–' not in await page.get_by_test_id('flow-battery-power').text_content()
            assert '–' not in await page.get_by_test_id('smartshunt-main-voltage').inner_text()
            assert await page.get_by_test_id('flow-photons-battery-sun2000').count() == 0
            assert await page.get_by_test_id('flow-channel-battery-sun2000').count() == 0
        await check(f'{width} offline AC node/card/pct all modes', offline_readouts)
        async def offline_inspector():
            for mode in ['compact','detail','auto']:
                await page.get_by_test_id('flow-view-'+mode).click(force=True)
                await page.get_by_test_id('flow-sun2000').evaluate('(e)=>e.scrollIntoView({block:"center"})')
                await page.get_by_test_id('flow-sun2000').hover(force=True)
                inspector = page.get_by_test_id('flow-inspector')
                await inspector.wait_for()
                labels = await inspector.locator('dt').all_text_contents()
                values = await inspector.locator('dd').all_text_contents()
                actual = dict(zip(labels,values))
                print('MOCKED offline inspector', width, mode, actual)
                for label,value in {'AC-Ausgang':'–','Soll / Ist':'– / –','Limit':'–','ZEPC':'–','AC-Output':'–','Nenn / Auslastung':'– · –'}.items():
                    assert actual[label] == value, actual
        await check(f'{width} offline inspector no fabricated AC zero', offline_inspector)
        async def missing_and_zero():
            for state in ['missing','zero']:
                offline['trucki']['online'] = state == 'zero'  # echte 0 nur bei erreichbarem SUN
                for key in ['target_w','ac_display_w','max_power_w','zepc','ac_output']:
                    if state == 'missing': offline['trucki'].pop(key,None)
                    else: offline['trucki'][key] = False if key in ['zepc','ac_output'] else 0
                for summary in [offline['summary'], offline['phase2']['summary']]:
                    summary['inverter_ac_power_w'] = None if state == 'missing' else 0
                await page.reload()
                await page.get_by_test_id('flow-sun2000').wait_for()
                await page.get_by_test_id('flow-sun2000').hover(force=True)
                await expect(page.get_by_test_id('flow-inspector-value-1')).to_have_text('– / –' if state == 'missing' else '0 W / 0 W')
                await expect(page.get_by_test_id('flow-inspector-value-0')).to_have_text('–' if state == 'missing' else '0 W')
                await expect(page.get_by_test_id('flow-inspector-value-2')).to_have_text('–' if state == 'missing' else '0 W')
                for i in [4,5]: await expect(page.get_by_test_id('flow-inspector-value-'+str(i))).to_have_text('–' if state == 'missing' else 'AUS')
            offline['trucki'].update(online=False,ac_display_w=None,battery_power=None,target_w=None,max_power_w=None,zepc=None,ac_output=None)
            for summary in [offline['summary'],offline['phase2']['summary']]: summary['inverter_ac_power_w']=None
        await check(f'{width} missing AC dashes and genuine zero preserved',missing_and_zero)
    await page.unroute('**/api/live',mock_live)
    await page.set_viewport_size({'width':1920,'height':800})
    async def failure(route): await route.fulfill(status=503,json={'detail':'TEST_phase2_unavailable'})
    await page.route('**/api/smartshunt-phase2/live',failure)
    async def initial_retry():
        await page.goto(base+'/geraete')
        await expect(page.get_by_test_id('devices-phase2-error')).to_be_visible()
        assert await page.get_by_test_id('devices-phase2-error').get_attribute('role') == 'alert'
        await expect(page.get_by_test_id('devices-phase2-retry')).to_be_visible()
        await page.unroute('**/api/smartshunt-phase2/live',failure)
        await page.get_by_test_id('devices-phase2-retry').click(force=True)
        await expect(page.get_by_test_id('phase2-devices-view')).to_be_visible()
        await expect(page.get_by_test_id('devices-phase2-error')).to_have_count(0)
    await check('Devices initial503 visible alert + retry restores panel',initial_retry)
    await page.route('**/api/smartshunt-phase2/live',failure)
    async def stale_error():
        await expect(page.get_by_test_id('devices-phase2-error')).to_be_visible(timeout=10000)
        await expect(page.get_by_test_id('phase2-devices-view')).to_be_visible()
        await page.unroute('**/api/smartshunt-phase2/live',failure)
        await page.get_by_test_id('devices-phase2-retry').click(force=True)
        await expect(page.get_by_test_id('devices-phase2-error')).to_have_count(0)
    await check('Devices refresh503 marks retained data and recovers',stale_error)
    await page.unroute('**/api/smartshunt-phase2/live',failure)
    async def phase1_failure(route): await route.fulfill(status=503,json={'detail':'TEST_phase1_unavailable'})
    await page.route('**/api/smartshunt/preview',phase1_failure)
    async def isolated_diagnosis():
        await page.goto(base+'/diagnose')
        await expect(page.get_by_test_id('diagnose-phase1-error')).to_be_visible()
        await expect(page.get_by_test_id('phase2-source-audit')).to_be_visible()
        await expect(page.get_by_test_id('phase2-alarm-audit')).to_be_visible()
        await expect(page.get_by_test_id('smartshunt-probe-panel')).to_be_visible()
        await expect(page.get_by_test_id('smartshunt-probe-button')).to_be_enabled()
        await page.get_by_test_id('smartshunt-probe-button').click(force=True)
        await page.get_by_test_id('smartshunt-probe-result').wait_for(timeout=20000)
        print('Real cloud read-only probe',await page.get_by_test_id('smartshunt-probe-verdict').inner_text())
    await check('Diagnose Phase1 503 keeps audit/alarms and working local probe',isolated_diagnosis)
    await page.unroute('**/api/smartshunt/preview',phase1_failure)
    async def intro():
        await page.get_by_test_id('intro-diagnose-toggle').click(force=True)
        text=await page.get_by_test_id('intro-diagnose').inner_text()
        assert '11 Checks' in text and '5 Geräte' in text and 'Datenaufbewahrung' in text and 'SmartShunt' in text,text
    await check('Diagnose intro documents11 checks/5 devices including retention',intro)
    error_text = await page.evaluate('''() => {const errorElements = Array.from(document.querySelectorAll('.error, [class*="error"], [id*="error"]'));return errorElements.map(el => el.textContent).join(", ");}''')
    print(f'Found error message: {error_text}' if error_text else 'No error messages found on the page')
    return results


async def run_day_balance(page):
    base = page.url.split('/verlauf')[0].rstrip('/')
    results = []
    captured = {}
    async def capture(response):
        if '/api/today?day_offset=0' in response.url and response.status == 200:
            captured.update(await response.json())
    page.on('response',capture)
    async def check(label,fn):
        try:
            await fn(); results.append([label,True]); print('PASS',label)
        except Exception as e:
            results.append([label,False,str(e)]); print('FAIL',label,str(e))
    fields = {'vp-bal-pv-value':'pv_kwh','vp-bal-house-value':'consumption_kwh','vp-bal-grid-value':'grid_import_kwh','vp-bal-battery-value':'battery_dc_discharge_kwh','vp-bal-battery-row-dc-ladung-value':'battery_dc_charge_kwh','vp-bal-battery-row-dc-entladung-value':'battery_dc_discharge_kwh','vp-bal-battery-row-sun-ausgang-ac-value':'inverter_ac_output_kwh'}
    for width,height in [(1920,800),(390,844)]:
        await page.set_viewport_size({'width':width,'height':height})
        async def values():
            captured.clear()
            await page.goto(base+'/verlauf')
            await page.get_by_test_id('vp-balance').wait_for()
            for _ in range(30):
                if captured: break
                await page.wait_for_timeout(100)
            assert captured, 'today response not captured'
            await expect(page.get_by_test_id('vp-bal-pv-value')).not_to_have_text('–')  # erst nach dem Rendern der Tagesdaten vergleichen
            for tid,key in fields.items():
                text=await page.get_by_test_id(tid).inner_text()
                actual=float(text.replace(' kWh','').replace('.','').replace(',','.'))
                assert abs(actual-captured[key]) <= .006,(tid,text,captured[key])
            assert 'SmartShunt' in await page.get_by_test_id('vp-bal-battery').inner_text()
            assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        await check(f'{width} DayBalance API numeric DC/AC attribution',values)
    payload=dict(captured)
    payload.update(battery_dc_measurement_available=False,inverter_ac_measurement_available=True,inverter_ac_output_kwh=1.23)
    async def missing(route): await route.fulfill(json=payload)
    await page.route('**/api/today?day_offset=0',missing)
    async def missing_dc():
        await page.reload()
        await expect(page.get_by_test_id('vp-bal-battery-value')).to_have_text('–')
        assert '–' in await page.get_by_test_id('vp-bal-battery-row-dc-ladung-value').inner_text()
        await expect(page.get_by_test_id('vp-bal-battery-row-sun-ausgang-ac-value')).to_have_text('1,23 kWh')
    await check('DayBalance MOCKED missingDC dashes preserve independent AC',missing_dc)
    await page.unroute('**/api/today?day_offset=0',missing)
    async def failure(route): await route.fulfill(status=503,json={'detail':'TEST_today_unavailable'})
    await page.route('**/api/today?day_offset=0',failure)
    async def fail_today():
        await page.reload()
        for tid in fields: await expect(page.get_by_test_id(tid)).to_contain_text('–')
    await check('DayBalance MOCKED today503 clears metrics to dashes',fail_today)
    await page.unroute('**/api/today?day_offset=0',failure)
    async def recovery():
        await page.reload()
        await expect(page.get_by_test_id('vp-bal-pv-value')).not_to_have_text('–')
    await check('DayBalance retry recovery',recovery)
    error_text = await page.evaluate('''() => {const errorElements = Array.from(document.querySelectorAll('.error, [class*="error"], [id*="error"]'));return errorElements.map(el => el.textContent).join(", ");}''')
    print(f'Found error message: {error_text}' if error_text else 'No error messages found on the page')
    page.remove_listener('response',capture)
    return results