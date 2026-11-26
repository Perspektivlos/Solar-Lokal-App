async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        for file in ['phase2_chart_barriers_review.py','phase2_duplicate_chart_review.py']:
            source=Path('/app/tests/'+file).read_text().replace('-45','-47').replace('_45.json','_47.json')
            namespace={}
            exec(compile(source,'/app/tests/'+file,'exec'),namespace)
            await page.goto(page.url.split('/smartshunt-phase2')[0]+'/smartshunt-phase2')
            results=await namespace['run'](page)
            print(file,'TOTAL',sum(bool(r[1]) for r in results),'/',len(results))
    except Exception as e:
        print('FAIL chart runner',str(e))
