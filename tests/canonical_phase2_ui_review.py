"""Canonical phase2 read-only UI checks; adverse states browser-only MOCKED."""
import copy
import json
from pathlib import Path
from playwright.async_api import expect

async def run(page):
    base = page.url.split('/smartshunt-phase2')[0].rstrip('/')
    results=[]
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(8000)
    await page.goto(base+'/')
    await page.get_by_test_id('dashboard').wait_for(timeout=20000)
    async def check(label,fn):
        try:
            await fn()
            results.append([label,True]);print('PASS',label)
        except Exception as e:
            results.append([label,False,str(e)]);print('FAIL',label,str(e))
    for width,height in [(1920,800),(390,844)]:
        await page.set_viewport_size({'width':width,'height':height})
        for nav,path,view in [('dashboard','/','dashboard'),('history','/verlauf','history-page'),('devices','/geraete','devices-page'),('diagnose','/diagnose','diagnose-page'),('control','/steuerung','control-loaded-at'),('integrations','/integrationen','integrations-page')]:
            async def route_check(nav=nav,path=path,view=view):
                await page.get_by_test_id('nav-'+nav).click(force=True)
                await page.wait_for_url(base+path)
                await page.get_by_test_id(view).wait_for(timeout=20000)
                await page.wait_for_timeout(1000)
                assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'horizontal overflow'
                for link in ['dashboard','history','devices','diagnose','control','integrations']:
                    box=await page.get_by_test_id('nav-'+link).bounding_box()
                    assert box and box['x']>=0 and box['x']+box['width']<=width, (link,box)
                audit=await page.evaluate('''() => {let ids=[...document.querySelectorAll('[data-testid]')].map(e=>e.dataset.testid);return {duplicate:ids.filter((x,i)=>ids.indexOf(x)!==i),missing:[...document.querySelectorAll('button,a,input,select')].filter(e=>!e.dataset.testid).map(e=>({tag:e.tagName,text:e.textContent,href:e.getAttribute('href')}))}}''')
                print('TESTID AUDIT',width,path,json.dumps(audit))
                assert not audit['duplicate'],audit
                if path=='/':
                    assert 'SMARTSHUNT' in (await page.get_by_test_id('device-card-battery').inner_text()).upper()
                    assert 'SMARTSHUNT DC' in (await page.get_by_test_id('flow-battery').text_content()).upper()
                    assert 'SUN-2000 AC' in (await page.get_by_test_id('flow-sun2000').text_content()).upper()
                    for tid in ['smartshunt-main-soc','smartshunt-main-voltage','smartshunt-main-current']:
                        await page.get_by_test_id(tid).wait_for()
                elif path=='/geraete':
                    await page.get_by_test_id('phase2-devices-view').wait_for()
                    assert await page.get_by_test_id('phase2-device-open-diagnostics').get_attribute('href') == '/diagnose'
                elif path=='/diagnose':
                    await page.get_by_test_id('phase2-source-audit').wait_for()
                    await page.get_by_test_id('smartshunt-probe-button').wait_for()
                elif path=='/verlauf':
                    await page.get_by_test_id('phase2-chart-dc-ac').wait_for()
                    await page.get_by_test_id('vp-bal-battery').wait_for()
            await check(f'{width} canonical {path}',route_check)
        if width==390:
            await page.get_by_test_id('nav-dashboard').click(force=True)
            await page.get_by_test_id('dashboard').wait_for()
            await page.screenshot(path='/app/test_reports/canonical-mobile-46.jpeg',quality=40,full_page=False)
    async def hardware_link():
        await page.goto(base+'/geraete')
        await page.get_by_test_id('phase2-device-open-diagnostics').click(force=True)
        await page.wait_for_url(base+'/diagnose')
        await page.get_by_test_id('phase2-source-audit').wait_for()
    await check('hardware link canonical diagnosis',hardware_link)
    live=await (await page.request.get(base+'/api/live')).json()
    unavailable=copy.deepcopy(live)
    unavailable['smartshunt'].update(status='unavailable',voltage_v=None,current_a=None,power_w=None,soc_pct=None)
    for s in [unavailable['summary'],unavailable['phase2']['summary']]:
        for key in ['battery_power','battery_charge_w','battery_discharge_w','battery_soc','battery_voltage_v','battery_current_a']: s[key]=None
        s['battery_data_status']='unavailable'
    async def mock_live(route): await route.fulfill(json=unavailable)
    await page.route('**/api/live',mock_live)
    async def unavailable_dc():
        await page.goto(base+'/')
        await page.get_by_test_id('dashboard').wait_for()
        for tid in ['device-card-battery-value','device-card-battery-percent','smartshunt-main-soc','smartshunt-main-voltage','smartshunt-main-current','flow-battery-power','summary-battery-value']:
            assert '–' in await page.get_by_test_id(tid).text_content(),tid
        assert '–' not in await page.get_by_test_id('smartshunt-main-ac').inner_text()
        for mode in ['compact','detail','auto']:
            await page.get_by_test_id('flow-view-'+mode).click(force=True)
            assert '–' in await page.get_by_test_id('flow-battery-power').text_content()
    await check('MOCKED unavailable DC dashes and independent AC',unavailable_dc)
    unavailable['trucki'].update(online=False,ac_display_w=None,battery_power=None)
    for s in [unavailable['summary'],unavailable['phase2']['summary']]:s['inverter_ac_power_w']=None
    async def offline_ac():
        await page.goto(base+'/')
        await page.get_by_test_id('dashboard').wait_for()
        assert 'offline' in (await page.get_by_test_id('trucki-peak').inner_text()).lower()
        flow=await page.get_by_test_id('flow-sun2000-power').text_content()
        trucki=await page.get_by_test_id('trucki-power').inner_text()
        print('MOCKED offline AC readouts',flow,trucki)
        assert '–' in flow and '–' in trucki,(flow,trucki)
    await check('MOCKED offline AC uses dashes not zero',offline_ac)
    await page.unroute('**/api/live',mock_live)
    async def phase2_fail(route):await route.fulfill(status=503,json={'detail':'TEST_phase2_unavailable'})
    await page.route('**/api/smartshunt-phase2/live',phase2_fail)
    async def devices_error():
        await page.goto(base+'/geraete')
        await page.get_by_test_id('devices-page').wait_for()
        await page.wait_for_timeout(1000)
        assert await page.get_by_test_id('phase2-devices-view').count() or await page.locator('[data-testid*="error"]').count(), 'SmartShunt section silently absent without error'
    await check('MOCKED devices phase2 failure visible',devices_error)
    await page.unroute('**/api/smartshunt-phase2/live',phase2_fail)
    async def phase1_fail(route):await route.fulfill(status=503,json={'detail':'TEST_phase1_unavailable'})
    await page.route('**/api/smartshunt/preview',phase1_fail)
    async def diagnose_error():
        await page.goto(base+'/diagnose')
        await page.get_by_test_id('diagnose-page').wait_for()
        await page.wait_for_timeout(1000)
        assert await page.get_by_test_id('phase2-source-audit').count(), 'Phase1 503 hides canonical Phase2 source audit/probe with no error'
    await check('MOCKED Phase1 outage does not hide canonical audit',diagnose_error)
    await page.unroute('**/api/smartshunt/preview',phase1_fail)
    async def runtime():assert not errors,errors
    await check('no browser runtime exceptions',runtime)
    error_text=await page.evaluate('''() => {const errorElements = Array.from(document.querySelectorAll('.error, [class*="error"], [id*="error"]'));return errorElements.map(el => el.textContent).join(", ");}''')
    print(f'Found error message: {error_text}' if error_text else 'No error messages found on the page')
    Path('/app/test_reports/ui_canonical_results_46.json').write_text(json.dumps(results,indent=2))
    return results