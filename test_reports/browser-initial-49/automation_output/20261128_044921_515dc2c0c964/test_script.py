async def run_test(page, output_dir, page_url):
    try:
        await page.set_viewport_size({'width':1920,'height':1080})
        await page.get_by_test_id('dashboard').wait_for(timeout=20000)
        print('PASS dashboard loaded')
        await page.screenshot(path='/app/test_reports/browser-initial-49/automation_output/20261128_044921_515dc2c0c964/dashboard.jpeg', type="jpeg", quality=40, full_page=False)
    except Exception as exc:
        print('FAIL initial load',str(exc))
