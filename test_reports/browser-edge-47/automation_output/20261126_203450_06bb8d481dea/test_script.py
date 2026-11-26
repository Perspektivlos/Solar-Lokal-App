async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        source=Path('/app/tests/phase2_ui_acceptance.py').read_text().replace('-45','-47').replace('_45.json','_47.json')
        source=source.replace("'sun-2000' in text and 'sun-2000 ac' not in text and 'entl.' in text", "'sun-2000 ac' in text")
        source=source.replace("assert 'smartshunt' not in", "assert 'smartshunt' in")
        source=source.replace("'aus Akku' in labels and 'aus Akku · AC' not in labels", "'aus Akku · AC' in labels")
        namespace={}
        exec(compile(source,'/app/tests/phase2_ui_acceptance.py','exec'),namespace)
        results=await namespace['run'](page)
        print('EDGE TOTAL',sum(bool(r[1]) for r in results),'/',len(results))
    except Exception as e:
        print('FAIL edge runner',str(e))
