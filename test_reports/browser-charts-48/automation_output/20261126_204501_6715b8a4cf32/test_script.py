async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
        for filename,resultname in [('phase2_chart_barriers_review.py','barriers'),('phase2_duplicate_chart_review.py','duplicates')]:
            scope={}
            source=Path('/app/tests/'+filename).read_text().replace('_results_45','_results_48')
            exec(compile(source,'/app/tests/'+filename,'exec'),scope)
            results=await scope['run'](page)
            print(resultname,'TOTAL',sum(r[1] for r in results),len(results))
    except Exception as exc:
        print('FAIL chart harness',str(exc))
