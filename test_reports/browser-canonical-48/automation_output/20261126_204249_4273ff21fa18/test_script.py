async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        scope={}
        source=Path('/app/tests/canonical_phase2_ui_review.py').read_text().replace('canonical-mobile-46','canonical-mobile-48').replace('ui_canonical_results_46','ui_canonical_results_48')
        exec(compile(source,'/app/tests/canonical_phase2_ui_review.py','exec'),scope)
        results=await scope['run'](page)
        print('CANONICAL TOTAL',sum(r[1] for r in results),len(results))
    except Exception as exc:
        print('FAIL canonical harness',str(exc))
