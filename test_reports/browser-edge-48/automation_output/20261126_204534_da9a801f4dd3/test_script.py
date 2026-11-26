async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        scope={}
        source=Path('/app/tests/phase2_ui_acceptance.py').read_text().replace('_results_45','_results_48').replace('phase2-gap-45','phase2-gap-48')
        source=source.replace("'sun-2000' in text and 'sun-2000 ac' not in text and 'entl.' in text","'sun-2000 ac' in text and 'ac-ausg.' in text")
        source=source.replace("assert 'smartshunt' not in", "assert 'smartshunt' in")
        source=source.replace("'aus Akku' in labels and 'aus Akku · AC' not in labels", "'aus Akku · AC' in labels and 'aus Akku' not in labels")
        source=source.replace('Canonical Sun-2000 Entl. aus Akku labels unchanged','Canonical SmartShunt DC and Sun-2000 AC labels')
        exec(compile(source,'/app/tests/phase2_ui_acceptance.py','exec'),scope)
        results=await scope['run'](page)
        print('EDGE TOTAL',sum(r[1] for r in results),len(results))
    except Exception as exc:
        print('FAIL edge harness',str(exc))
