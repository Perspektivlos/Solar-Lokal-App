async def run_test(page, output_dir, page_url):
    try:
        namespace = {}
        exec(compile(open('/app/tests/offline_sun_ui_review.py').read(), '/app/tests/offline_sun_ui_review.py', 'exec'), namespace)
        results = await namespace['run'](page)
        print('RESULTS',len(results),'passed',sum(r['passed'] for r in results))
    except Exception as exc:
        print('FAIL harness',str(exc))
