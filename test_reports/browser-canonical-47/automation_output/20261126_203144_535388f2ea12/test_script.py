async def run_test(page, output_dir, page_url):
    import json
    from pathlib import Path
    try:
        source=Path('/app/tests/canonical_phase2_ui_review.py').read_text().replace('-46','-47').replace('_46.json','_47.json')
        namespace={}
        exec(compile(source,'/app/tests/canonical_phase2_ui_review.py','exec'),namespace)
        results=await namespace['run'](page)
        print('CANONICAL TOTAL',sum(bool(r[1]) for r in results),'/',len(results))
    except Exception as e:
        print('FAIL canonical runner',str(e))
