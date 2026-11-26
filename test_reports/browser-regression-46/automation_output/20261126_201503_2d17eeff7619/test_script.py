async def run_test(page, output_dir, page_url):
    from pathlib import Path
    import json
    try:
     ns={}
     exec(compile(Path('/app/tests/phase2_ui_review.py').read_text().replace('-45','-46'),'/app/tests/phase2_ui_review.py','exec'),ns)
     result=await ns['run'](page)
     Path('/app/test_reports/ui_core_results_46.json').write_text(json.dumps(result,indent=2))
     print('CORE TOTAL',sum(r[1] for r in result),'/',len(result))
    except Exception as e:
     print('FAIL core script',str(e))
