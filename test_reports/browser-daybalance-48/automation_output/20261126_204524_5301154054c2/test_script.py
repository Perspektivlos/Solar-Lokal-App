async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        scope={}
        exec(compile(Path('/app/tests/canonical_phase2_fix_retest_ui.py').read_text(),'/app/tests/canonical_phase2_fix_retest_ui.py','exec'),scope)
        results=await scope['run_day_balance'](page)
        print('DAYBALANCE TOTAL',sum(r[1] for r in results),len(results))
    except Exception as exc:
        print('FAIL daybalance harness',str(exc))
