async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
     ns={}
     exec(compile(Path('/app/tests/canonical_phase2_ui_review.py').read_text(),'/app/tests/canonical_phase2_ui_review.py','exec'),ns)
     result=await ns['run'](page)
     print('CANONICAL TOTAL',sum(r[1] for r in result),'/',len(result))
    except Exception as e:
     print('FAIL canonical script',str(e))
