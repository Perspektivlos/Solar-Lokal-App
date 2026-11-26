async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        namespace={}
        exec(compile(Path('/app/tests/canonical_phase2_fix_retest_ui.py').read_text(),'/app/tests/canonical_phase2_fix_retest_ui.py','exec'),namespace)
        results=await namespace['run'](page)
        print('FIX ACCEPTANCE TOTAL',sum(bool(r[1]) for r in results),'/',len(results))
    except Exception as e:
        print('FAIL fix acceptance runner',str(e))
