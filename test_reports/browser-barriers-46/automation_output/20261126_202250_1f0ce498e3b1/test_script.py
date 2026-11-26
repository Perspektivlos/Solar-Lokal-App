async def run_test(page, output_dir, page_url):
    from pathlib import Path
    try:
     for path in ['/app/tests/phase2_chart_barriers_review.py','/app/tests/phase2_duplicate_chart_review.py','/app/tests/phase2_edge_canonical_review.py']:
      ns={}
      text=Path(path).read_text().replace('_45.json','_46.json').replace('-45','-46')
      exec(compile(text,path,'exec'),ns)
      result=await ns['run'](page)
      print('REGRESSION TOTAL',path,sum(r[1] for r in result),'/',len(result))
    except Exception as e:
     print('FAIL regression script',str(e))
