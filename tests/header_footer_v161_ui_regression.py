"""v1.6.1: DEMO-Badge in der Kopfzeile, neue Fußleiste, Dashboard-Uhr rechts neben Demo-Banner.

Aufruf: python tests/header_footer_v161_ui_regression.py
"""
import asyncio
import os
import re
from dotenv import dotenv_values
from playwright.async_api import async_playwright

BASE = (os.environ.get('REACT_APP_BACKEND_URL') or dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']).rstrip('/')
PAGES = ['/', '/verlauf', '/steuerung', '/geraete', '/diagnose', '/integrationen']
RES = []
# Version/Stand dynamisch: Version aus appmeta.js, Stand = Build-Datum (craco REACT_APP_BUILD_DATE, YYYY-MM-DD)
VER = re.search(r'APP_VERSION = "([^"]+)"', open('/app/frontend/src/lib/appmeta.js', encoding='utf-8').read()).group(1)
DATE_RE = re.compile(r'Stand:? (\d{4}-\d{2}-\d{2})')


def check(name, cond, info=''):
    RES.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'} {name} {info}")


async def bb(page, tid):
    loc = page.locator(f'[data-testid="{tid}"]').first
    if await loc.count() == 0 or not await loc.is_visible():
        return None
    return await loc.bounding_box()


async def overflow(page):
    return await page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


async def desktop(page):
    for path in PAGES:
        await page.goto(BASE + path, wait_until='domcontentloaded')
        await page.wait_for_selector('[data-testid="header-mode"]', timeout=15000)
        await page.wait_for_timeout(600)
        mode = page.locator('[data-testid="header-mode"]')
        txt = (await mode.inner_text()).strip()
        check(f'D{path} header-mode DEMO', txt.upper() == 'DEMO' and await mode.get_attribute('data-mode') == 'demo', txt)
        color = await mode.evaluate("e => getComputedStyle(e).color")
        check(f'D{path} header-mode gelb', '250, 204, 21' in color, color)
        order = await page.evaluate("""() => { const s=document.querySelector('[data-testid=header-status]');
            return [...s.querySelectorAll('[data-testid]')].map(e=>e.dataset.testid).filter(t=>['header-mode','system-status-light'].includes(t)); }""")
        check(f'D{path} order mode->light', order[:2] == ['header-mode', 'system-status-light'], str(order))
        m, l, n, st = await bb(page, 'header-mode'), await bb(page, 'system-status-light'), await bb(page, 'nav-menu'), await bb(page, 'header-status')
        check(f'D{path} mode left of light', m and l and m['x'] + m['width'] <= l['x'] + 1)
        check(f'D{path} status left of nav', st and n and st['x'] + st['width'] <= n['x'] + 1, f"{st and st['x']+st['width']} {n and n['x']}")
        brt = await page.locator('[data-testid="header-status"]').evaluate("e => getComputedStyle(e).borderRightWidth")
        check(f'D{path} divider', brt != '0px', brt)
        check(f'D{path} no footer-mode', await page.locator('[data-testid="footer-mode"]').count() == 0)
        check(f'D{path} no overflow', await overflow(page) <= 0)
    # Navigation
    await page.goto(BASE + '/', wait_until='domcontentloaded')
    for tid, url in [('nav-history', '/verlauf'), ('nav-control', '/steuerung'), ('nav-devices', '/geraete'),
                     ('nav-diagnose', '/diagnose'), ('nav-integrations', '/integrationen'), ('nav-dashboard', '/')]:
        await page.click(f'[data-testid="{tid}"]')
        await page.wait_for_timeout(500)
        check(f'nav {tid}', page.url.rstrip('/').endswith(url.rstrip('/')) or (url == '/' and page.url.rstrip('/') == BASE), page.url)


async def footer(page):
    await page.goto(BASE + '/', wait_until='domcontentloaded')
    await page.wait_for_selector('[data-testid="version-footer"]', timeout=15000)
    v = page.locator('[data-testid="footer-version"]')
    check('F version text', (await v.inner_text()).strip().lower() == f'v{VER}', await v.inner_text())
    check('F version href', (await v.get_attribute('href')) == '/doku')
    _st = DATE_RE.search((await page.locator('[data-testid="footer-stand"]').inner_text()).replace('STAND', 'Stand'))
    STAND = _st.group(1) if _st else None
    check('F stand', bool(STAND) and STAND >= '2026-12-06', STAND)
    sys_txt = await page.locator('[data-testid="footer-system"]').inner_text()
    parts = ['Hoymiles HM-1500', 'Victron 2x MPPT 1x Shunt', '48V LiFePO4', 'Shelly Pro 3EM']
    check('F system 4 parts', all(p.lower() in sys_txt.lower() for p in parts), repr(sys_txt))
    xs = [await bb(page, t) for t in ['footer-version', 'footer-stand', 'footer-system', 'footer-copyright', 'footer-emergent-badge']]
    check('F order left->right', all(xs) and all(xs[i]['x'] < xs[i + 1]['x'] for i in range(4)), str([x and round(x['x']) for x in xs]))
    check('F no footer-mode', await page.locator('[data-testid="footer-mode"]').count() == 0)
    check('F copyright', 'THcentral.de' in await page.locator('[data-testid="footer-copyright"]').text_content())
    check('F emergent', 'Made with Emergent' in await page.locator('[data-testid="footer-emergent-badge"]').inner_text())
    # single row height
    f = await bb(page, 'version-footer')
    check('F height 40', f and f['height'] <= 42, str(f and f['height']))
    await v.click()
    await page.wait_for_timeout(1000)
    body = await page.locator('body').inner_text()
    check('F /doku shows version + Stand', '/doku' in page.url and VER in body and bool(STAND) and STAND in body, page.url)


async def dashboard(page):
    await page.goto(BASE + '/', wait_until='domcontentloaded')
    await page.wait_for_selector('[data-testid="dashboard-clock"]', timeout=15000)
    hr, banner, clock = await bb(page, 'dashboard-header-right'), await bb(page, 'demo-banner'), await bb(page, 'dashboard-clock')
    vw = page.viewport_size['width']
    check('DB banner text', 'Demo-Modus aktiv' in await page.locator('[data-testid="demo-banner"]').text_content())
    check('DB clock right of banner', banner and clock and banner['x'] + banner['width'] <= clock['x'] + 1)
    check('DB header-right at right edge', hr and hr['x'] + hr['width'] > vw * 0.85, str(hr))
    inside = await page.evaluate("() => { const r=document.querySelector('[data-testid=dashboard-header-right]'); return !!r && r.contains(document.querySelector('[data-testid=demo-banner]')) && r.contains(document.querySelector('[data-testid=dashboard-clock]')); }")
    check('DB both inside header-right', inside)
    in_h1 = await page.evaluate("() => [...document.querySelectorAll('h1')].some(h => h.querySelector('[data-testid=dashboard-clock]'))")
    check('DB clock not in h1', not in_h1)
    t1 = (await page.locator('[data-testid="dashboard-clock"]').inner_text()).strip()
    await page.wait_for_timeout(2100)
    t2 = (await page.locator('[data-testid="dashboard-clock"]').inner_text()).strip()
    check('DB clock format + ticks', re.fullmatch(r'\d{2}:\d{2}:\d{2}', t1) and t1 != t2, f'{t1} -> {t2}')
    same_row = banner and clock and abs((banner['y'] + banner['height'] / 2) - (clock['y'] + clock['height'] / 2)) < 8
    check('DB banner/clock same row', same_row)
    await page.screenshot(path='/app/test_reports/v161_desktop_dashboard.jpg', quality=40, type='jpeg')


async def narrow(page, width):
    await page.set_viewport_size({'width': width, 'height': 900})
    for path in ['/', '/verlauf']:
        await page.goto(BASE + path, wait_until='domcontentloaded')
        await page.wait_for_selector('[data-testid="header-mode"]', timeout=15000)
        await page.wait_for_timeout(600)
        check(f'{width}{path} no overflow', await overflow(page) <= 0, str(await overflow(page)))
        brand, mode, light, nav = [await bb(page, t) for t in ['brand', 'header-mode', 'system-status-light', 'nav-menu']]
        if width >= 640:
            check(f'{width}{path} all visible', all([brand, mode, light, nav]))
            ys = [b['y'] for b in [brand, mode, light, nav] if b]
            check(f'{width}{path} single row', max(ys) - min(ys) < 30, str(ys))
            gap = mode['x'] - (brand['x'] + brand['width']) if brand and mode else -1
            check(f'{width}{path} gap brand->DEMO >= 8', gap >= 8, f'{gap:.1f}')
            check(f'{width}{path} light before nav', light and nav and light['x'] + light['width'] <= nav['x'] + 1)
            check(f'{width}{path} nav inside viewport', nav and nav['x'] + nav['width'] <= width + 1, str(nav and nav['x'] + nav['width']))
            links = await page.locator('[data-testid="nav-menu"] a').count()
            check(f'{width}{path} 6 links', links == 6)
        else:
            check(f'{width}{path} DEMO visible', mode is not None)
            check(f'{width}{path} DEMO top-right', mode and brand and abs(mode['y'] - brand['y']) < 30 and mode['x'] + mode['width'] > width - 40, str(mode))
            check(f'{width}{path} statuslight hidden', light is None)
            check(f'{width}{path} nav row 2', nav and brand and nav['y'] > brand['y'] + brand['height'] - 2, str(nav))
        await page.screenshot(path=f'/app/test_reports/v161_{width}{path.replace("/", "_")}.jpg', quality=40, type='jpeg')


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={'width': 1920, 'height': 800})
        for fn in [desktop, footer, dashboard]:
            try:
                await fn(page)
            except Exception as e:
                check(f'{fn.__name__} exception', False, repr(e)[:300])
        for w in [768, 640, 390]:
            try:
                await narrow(page, w)
            except Exception as e:
                check(f'narrow {w} exception', False, repr(e)[:300])
        await browser.close()
    fails = [n for n, ok in RES if not ok]
    print(f'RESULT {len(RES) - len(fails)}/{len(RES)} passed; FAILED: {fails}')


if __name__ == '__main__':
    asyncio.run(main())
