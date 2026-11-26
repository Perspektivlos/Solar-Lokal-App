async def run_test(page, output_dir, page_url):
    from pathlib import Path
    import json
    try:
        scope={}
        source=Path('/app/tests/phase2_ui_review.py').read_text().replace('phase2-mobile-energy-45','phase2-mobile-energy-48')
        exec(compile(source,'/app/tests/phase2_ui_review.py','exec'),scope)
        results=await scope['run'](page)
        Path('/app/test_reports/ui_core_results_48.json').write_text(json.dumps(results,indent=2))
        print('CORE TOTAL',sum(r[1] for r in results),len(results))
    except Exception as exc:
        print('FAIL core harness',str(exc))
