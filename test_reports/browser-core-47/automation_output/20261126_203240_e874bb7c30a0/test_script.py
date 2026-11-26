async def run_test(page, output_dir, page_url):
    import json
    from pathlib import Path
    try:
        source=Path('/app/tests/phase2_ui_review.py').read_text().replace('-45','-47')
        namespace={}
        exec(compile(source,'/app/tests/phase2_ui_review.py','exec'),namespace)
        results=await namespace['run'](page)
        Path('/app/test_reports/ui_core_results_47.json').write_text(json.dumps(results,indent=2))
        print('CORE TOTAL',sum(bool(r[1]) for r in results),'/',len(results))
    except Exception as e:
        print('FAIL core runner',str(e))
