async def run_test(page, output_dir, page_url):
    await page.set_viewport_size({"width":1920,"height":800})
    try:
     await page.get_by_test_id('dashboard').wait_for(timeout=20000)
     print('PASS canonical dashboard loads')
     await page.screenshot(path='/app/test_reports/browser-initial-46/automation_output/20261126_200617_b84353c2e498/dashboard.jpeg', type="jpeg", quality=40, full_page=False)
    except Exception as e:
     print(f'FAIL initial load {e}')
