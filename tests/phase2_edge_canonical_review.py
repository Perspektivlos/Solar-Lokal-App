"""Reuse edge acceptance with source labels updated to canonical Phase2 contract."""
from pathlib import Path

async def run(page):
    source=Path('/app/tests/phase2_ui_acceptance.py').read_text().replace('-45','-46').replace('_45.json','_46.json')
    source=source.replace("'sun-2000' in text and 'sun-2000 ac' not in text and 'entl.' in text", "'sun-2000 ac' in text")
    source=source.replace("assert 'smartshunt' not in", "assert 'smartshunt' in")
    source=source.replace("'aus Akku' in labels and 'aus Akku · AC' not in labels", "'aus Akku · AC' in labels")
    source=source.replace('Canonical Sun-2000 Entl. aus Akku labels unchanged','Canonical SmartShunt DC and Sun-2000 AC source labels')
    namespace={}
    exec(compile(source,'/app/tests/phase2_ui_acceptance.py','exec'),namespace)
    return await namespace['run'](page)