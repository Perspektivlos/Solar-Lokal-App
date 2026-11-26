async def run_test(page, output_dir, page_url):
    try:
        await page.set_viewport_size({'width':1920,'height':800})
        await page.get_by_test_id('dashboard').wait_for(timeout=20000)
        await page.screenshot(path='/app/test_reports/browser-initial-48/automation_output/20261126_204149_6e2f51a730a5/dashboard.jpeg', type="jpeg", quality=40, full_page=False)
        print('PASS public canonical dashboard loads')
    except Exception as exc:
        print('FAIL public dashboard',str(exc))
