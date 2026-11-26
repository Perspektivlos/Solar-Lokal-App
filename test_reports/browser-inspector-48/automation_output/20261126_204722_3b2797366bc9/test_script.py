async def run_test(page, output_dir, page_url):
    import copy
    try:
        base=page.url.rstrip('/')
        live=await (await page.request.get(base+'/api/live')).json()
        payload=copy.deepcopy(live)
        payload['trucki'].update(online=False,ac_display_w=None,battery_power=None,target_w=None,max_power_w=None,zepc=None,ac_output=None)
        for summary in [payload['summary'],payload['phase2']['summary']]: summary['inverter_ac_power_w']=None
        async def offline(route): await route.fulfill(json=payload)
        await page.route('**/api/live',offline)
        for width,height in [(1920,800),(390,844)]:
            await page.set_viewport_size({'width':width,'height':height})
            await page.goto(base+'/')
            await page.get_by_test_id('flow-view-auto').click(force=True)
            await page.get_by_test_id('flow-sun2000').evaluate('(e)=>e.scrollIntoView({block:"center"})')
            await page.get_by_test_id('flow-sun2000').hover(force=True)
            await page.get_by_test_id('flow-inspector').wait_for()
            assert await page.get_by_test_id('flow-inspector-value-1').inner_text() == '– / –'
            await page.screenshot(path='/app/test_reports/browser-inspector-48/automation_output/20261126_204722_3b2797366bc9/offline-.jpeg'+str(width, type="jpeg", quality=40)+'.jpeg', quality=40, full_page=False)
            print('PASS offline visual evidence',width,await page.get_by_test_id('flow-inspector').inner_text())
        await page.unroute('**/api/live',offline)
    except Exception as exc:
        print('FAIL inspector visual evidence',str(exc))
