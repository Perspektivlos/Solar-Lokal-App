async def run_test(page, output_dir, page_url):
    try:
        await page.set_viewport_size({'width':1920,'height':800})
        await page.get_by_test_id('dashboard').wait_for(timeout=20000)
        await page.screenshot(path='/app/test_reports/browser-initial-47/automation_output/20261126_202834_dce61ef0987a/dashboard.jpeg', type="jpeg", quality=40, full_page=False)
        print('PASS initial canonical dashboard load')
    except Exception as e:
        print('FAIL initial load',str(e))
