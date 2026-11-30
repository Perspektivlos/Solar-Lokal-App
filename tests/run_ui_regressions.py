"""Führt alle Browser-Regressionsskripte (async run(page)) nacheinander gegen REACT_APP_BACKEND_URL aus.

Aufruf: python tests/run_ui_regressions.py [skriptname ...]
Benötigt das Python-Paket playwright samt Chromium (nicht Teil der App-Abhängigkeiten).
"""
import asyncio
import contextlib
import importlib
import io
import inspect
import os
import sys
import traceback
from pathlib import Path

from dotenv import dotenv_values
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update({k: v for k, v in dotenv_values('/app/frontend/.env').items() if v is not None})
BASE = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')

# Skript -> (Startseite, Einstiegsfunktionen)
SUITES = {
    'canonical_phase2_fix_retest_ui': ('/smartshunt-phase2', ['run']),
    'canonical_phase2_fix_retest_ui:verlauf': ('/verlauf', ['run_day_balance']),
    'canonical_phase2_ui_review': ('/smartshunt-phase2', ['run']),
    'day_balance_ui_regression': ('/verlauf', ['run']),
    'demo_yield_ui_regression': ('/', ['run']),
    'device_metrics_ui_regression': ('/', ['run']),
    'energy_flow_scada_ui_regression': ('/', ['run']),
    'flow_summary_ui_regression': ('/', ['run']),
    'offline_sun_ui_review': ('/', ['run']),
    'phase2_chart_barriers_review': ('/smartshunt-phase2', ['run']),
    'phase2_duplicate_chart_review': ('/smartshunt-phase2', ['run']),
    'phase2_ui_acceptance': ('/smartshunt-phase2', ['run']),
    'phase2_ui_review': ('/smartshunt-phase2', ['run']),
    'smartshunt_probe_ui_review': ('/smartshunt-preview', ['run', 'run_regressions']),
    'smartshunt_ui_review': ('/smartshunt-preview', ['run']),
    'verlauf_preview_ui_regression': ('/verlauf', ['run', 'check_missing_yesterday', 'check_hover_resize_overflow']),
}


async def run_one(browser, name, start, entries):
    module = importlib.import_module(f"tests.{name.split(':')[0]}")
    results = []
    for entry in entries:
        page = await browser.new_page(viewport={'width': 1920, 'height': 800})
        try:
            await page.goto(BASE + start, wait_until='domcontentloaded')
            fn = getattr(module, entry)
            args = (page, BASE) if 'origin' in inspect.signature(fn).parameters else (page,)
            log = io.StringIO()
            with contextlib.redirect_stdout(log):
                outcome = await fn(*args)
            fails = [line for line in log.getvalue().splitlines() if line.lstrip().upper().startswith('FAIL')]
            ok = outcome is not False and not fails
            results.append((entry, ok, '' if ok else ' | '.join(fails)[:600] or repr(outcome)[:300]))
        except Exception as exc:  # Skriptfehler sichtbar machen, nächstes Skript weiter ausführen
            results.append((entry, False, f'{type(exc).__name__}: {exc}'[:300] + '\n' + traceback.format_exc(limit=2)[-400:]))
        finally:
            await page.close()
    return results


async def main(selected):
    names = selected or list(SUITES)
    failed = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        for name in names:
            start, entries = SUITES[name]
            for entry, ok, detail in await run_one(browser, name, start, entries):
                print(f"{'PASS' if ok else 'FAIL'} {name}.{entry} {detail}", flush=True)
                if not ok:
                    failed.append(f'{name}.{entry}')
        await browser.close()
    print('FAILED:', failed if failed else 'keine')
    return not failed


if __name__ == '__main__':
    sys.exit(0 if asyncio.run(main(sys.argv[1:])) else 1)
