"""Handy-Feinschliff /verlauf + Druckansicht + Seiten-Überlauf (390x844) und Desktop-Gegenprobe (1920x800).

Aufruf: python tests/mobile_polish_ui_regression.py
"""
import asyncio
import os
import re
from dotenv import dotenv_values
from playwright.async_api import async_playwright

BASE = (os.environ.get('REACT_APP_BACKEND_URL') or dotenv_values('/app/frontend/.env')['REACT_APP_BACKEND_URL']).rstrip('/')
MOB = {'width': 390, 'height': 844}
DESK = {'width': 1920, 'height': 800}
RES = []


def check(name, cond, info=''):
    RES.append((name, bool(cond)))
    print(f"{'PASS' if cond else 'FAIL'} {name} {info}")


async def overflow(page):
    return await page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


async def box(page, tid):
    return await page.locator(f'[data-testid="{tid}"]').first.bounding_box()


async def ticks(page, sel):
    """Texte + Boxen der Achsenbeschriftungen innerhalb eines Containers."""
    return await page.evaluate("""(sel) => {
        const root = document.querySelector(sel); if (!root) return null;
        const get = (cls) => Array.from(root.querySelectorAll(cls + '-tick-labels text')).map(e => {
            const r = e.getBoundingClientRect(); return {t: e.textContent, l: r.left, r: r.right, top: r.top, b: r.bottom};
        });
        return {x: get('.recharts-xAxis'), y: get('.recharts-yAxis')};
    }""", sel)


def overlaps(items, horiz=True):
    s = sorted(items, key=lambda i: i['l'] if horiz else i['top'])
    for a, b in zip(s, s[1:]):
        if horiz and a['r'] > b['l'] + 0.5:
            return f"{a['t']}|{b['t']}"
        if not horiz and a['b'] > b['top'] + 0.5:
            return f"{a['t']}|{b['t']}"
    return None


async def mobile_header(page, grafana_url):
    await page.goto(BASE + '/verlauf', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vp-title"]')
    title = (await page.locator('[data-testid="vp-title"]').inner_text()).strip()
    check('M header title only Energie-Analyse', title == 'Energie-Analyse', repr(title))
    t, b = await box(page, 'vp-title'), await box(page, 'vp-live-badge')
    check('M badge same line as title', abs((t['y'] + t['height'] / 2) - (b['y'] + b['height'] / 2)) < 12, f"{t} {b}")
    vt, gl, rt = await box(page, 'vp-view-toggle'), await box(page, 'grafana-link'), await box(page, 'vp-range-toggle')
    check('M view toggle + grafana same row', abs(vt['y'] - gl['y']) < 6 and gl['x'] > vt['x'], f"vt={vt} gl={gl}")
    check('M view toggle wide (>250px)', vt['width'] > 250, vt['width'])
    check('M range toggle below row1, full width', rt['y'] >= vt['y'] + vt['height'] - 1 and rt['width'] > 340, rt)
    gtext = (await page.locator('[data-testid="grafana-link"]').inner_text()).strip()
    check('M grafana icon-only', gtext == '', repr(gtext))
    href = await page.get_attribute('[data-testid="grafana-link"]', 'href')
    tgt = await page.get_attribute('[data-testid="grafana-link"]', 'target')
    check('M grafana href from config + _blank', href == grafana_url and tgt == '_blank', f"{href} {tgt}")
    ys = []
    for r in ['1h', '3h', '6h', '12h', '24h']:
        bb = await box(page, f'vp-range-{r}')
        ys.append(round(bb['y']))
        check(f'M range {r} tap height >=34', bb['height'] >= 34, bb['height'])
    check('M range 5 in one row', len(set(ys)) == 1, ys)
    for v in ['multi', 'four']:
        bb = await box(page, f'vp-view-{v}')
        check(f'M view {v} tap height >=34', bb['height'] >= 34, bb['height'])
    check('M grafana tap height >=34', gl['height'] >= 34 and gl['width'] >= 34, gl)
    check('M /verlauf no horizontal overflow', await overflow(page) <= 0, await overflow(page))
    await page.screenshot(path='/app/test_reports/m_verlauf_header.png', quality=40, type='jpeg')


async def mobile_live_charts(page):
    await page.click('[data-testid="vp-view-multi"]')
    await page.click('[data-testid="vp-range-1h"]')
    await page.wait_for_timeout(1500)
    lg = page.locator('[data-testid="vp-legend"]')
    pos = []
    for k in ['pv', 'haus', 'akku', 'netz']:
        bb = await box(page, f'vp-legend-{k}')
        pos.append((round(bb['x']), round(bb['y'])))
    check('M live legend 2x2', len({p[0] for p in pos}) == 2 and len({p[1] for p in pos}) == 2, pos)
    hint = await page.locator('[data-testid="vp-multiline"]').inner_text()
    check('M hint says Tippe', 'Tippe auf die Legenden' in hint and 'Klicke' not in hint)
    lines_before = await page.locator('[data-testid="vp-multiline-chart"] .recharts-line').count()
    await page.click('[data-testid="vp-legend-pv"]')
    await page.wait_for_timeout(300)
    pressed = await page.get_attribute('[data-testid="vp-legend-pv"]', 'aria-pressed')
    curves = await page.locator('[data-testid="vp-multiline-chart"] .recharts-line-curve').count()
    check('M legend toggle hides PV', pressed == 'false', f"pressed={pressed} lines={lines_before} curves={curves}")
    await page.click('[data-testid="vp-legend-pv"]')
    check('M legend toggle re-shows PV', await page.get_attribute('[data-testid="vp-legend-pv"]', 'aria-pressed') == 'true')
    tk = await ticks(page, '[data-testid="vp-multiline-chart"]')
    ytexts = [i['t'] for i in tk['y']]
    check('M live Y compact (no W)', ytexts and all('W' not in t for t in ytexts), ytexts)
    check('M live X no overlap', not overlaps(tk['x']), [i['t'] for i in tk['x']])
    await page.locator('[data-testid="vp-multiline-chart"]').scroll_into_view_if_needed()
    bb = await box(page, 'vp-multiline-chart')
    await page.touchscreen.tap(bb['x'] + bb['width'] * 0.5, bb['y'] + bb['height'] / 2)
    await page.wait_for_timeout(400)
    check('M live tooltip on tap', await page.locator('[data-testid="vp-tooltip"]').count() > 0)
    for r in ['6h', '24h']:
        await page.click(f'[data-testid="vp-range-{r}"]')
        await page.wait_for_timeout(1500)
        tk = await ticks(page, '[data-testid="vp-multiline-chart"]')
        check(f'M live X no overlap {r}', tk and not overlaps(tk['x']), [i['t'] for i in tk['x']] if tk else None)
    await page.screenshot(path='/app/test_reports/m_verlauf_live.png', quality=40, type='jpeg')
    await page.click('[data-testid="vp-range-1h"]')


async def mobile_day(page):
    await page.goto(BASE + '/verlauf?tag=2026-11-28&vergleich=2026-11-27', wait_until='networkidle')
    await page.click('[data-testid="vp-view-multi"]')
    await page.wait_for_selector('[data-testid="vd-multi-chart"]', timeout=15000)
    bb = await box(page, 'vd-multi-chart')
    check('M day multi chart ~280px', abs(bb['height'] - 280) < 3, bb['height'])
    leg = await page.locator('[data-testid="vd-legend"]').inner_text()
    check('M day legend no tags', 'AC+DC' not in leg, repr(leg))
    tk = await ticks(page, '[data-testid="vd-multi-chart"]')
    xt = [i['t'] for i in tk['x']]
    check('M day X ticks 00/06/12/18/00', xt == ['00:00', '06:00', '12:00', '18:00', '24:00'] or xt == ['00:00', '06:00', '12:00', '18:00', '00:00'], xt)
    check('M day X no overlap', not overlaps(tk['x']), xt)
    yt = [i['t'] for i in tk['y']]
    check('M day Y compact', yt and all('W' not in t for t in yt) and any('k' in t for t in yt), yt)
    await page.locator('[data-testid="vd-multi-chart"]').scroll_into_view_if_needed()
    cb = await box(page, 'vd-multi-chart')
    await page.touchscreen.tap(cb['x'] + cb['width'] * 0.5, cb['y'] + cb['height'] / 2)
    await page.wait_for_timeout(400)
    check('M day tooltip on tap', await page.locator('[data-testid="vd-tooltip"]').count() > 0)
    check('M day multi no overflow', await overflow(page) <= 0, await overflow(page))
    await page.screenshot(path='/app/test_reports/m_verlauf_day_multi.png', quality=40, type='jpeg')
    # Tagesbilanz Karten
    scr = page.locator('[data-testid="vd-balance-screen"]')
    check('M balance layout cards', await scr.get_attribute('data-layout') == 'cards')
    head = await scr.inner_text()
    check('M balance head text', 'Δ = Tag − Vergleich' in head)
    ca = (await page.locator('[data-testid="vd-balance-col-a"]').inner_text()).strip()
    cbb = (await page.locator('[data-testid="vd-balance-col-b"]').inner_text()).strip()
    check('M balance col labels', bool(ca) and bool(cbb) and ca != cbb, f"{ca} / {cbb}")
    dpv = (await page.locator('[data-testid="vd-balance-d-pv_kwh"]').inner_text()).replace('\n', ' ')
    apv = (await page.locator('[data-testid="vd-balance-a-pv_kwh"]').inner_text())
    bpv = (await page.locator('[data-testid="vd-balance-b-pv_kwh"]').inner_text())
    print(f"INFO pv a={apv} b={bpv} d={dpv}")
    check('M balance PV delta signed', re.match(r'^[+−±]\d', dpv) is not None, dpv)
    dpct = (await page.locator('[data-testid="vd-balance-d-autarky_pct"]').inner_text()).replace('\n', ' ')
    check('M balance % uses %-Pkt.', '%-Pkt.' in dpct, dpct)
    dconv = (await page.locator('[data-testid="vd-balance-d-conversion_diff_kwh"]').inner_text()).replace('\n', ' ')
    check('M balance conversion no %', '%' not in dconv, dconv)
    dself = (await page.locator('[data-testid="vd-balance-d-self_consumption_pct"]').inner_text()).replace('\n', ' ')
    bself = await page.locator('[data-testid="vd-balance-b-self_consumption_pct"]').inner_text()
    print(f"INFO self_consumption_pct b={bself!r} d={dself!r}")
    # Karte: Δ oben rechts, Tag/Vergleich darunter
    row = await box(page, 'vd-balance-row-pv_kwh')
    d, a, b = await box(page, 'vd-balance-d-pv_kwh'), await box(page, 'vd-balance-a-pv_kwh'), await box(page, 'vd-balance-b-pv_kwh')
    check('M card delta top-right, a/b below', d['y'] < a['y'] and d['x'] + d['width'] > row['x'] + row['width'] - 30 and b['x'] > a['x'] and abs(a['y'] - b['y']) < 3, f"row={row} d={d} a={a} b={b}")
    sub = await box(page, 'vd-balance-row-pv_hoymiles_kwh')
    check('M davon card indented', sub['x'] > row['x'] + 5, f"{sub['x']} vs {row['x']}")
    # Überlappung innerhalb Karten (Label vs. Δ)
    bad = await page.evaluate("""() => Array.from(document.querySelectorAll('[data-testid^="vd-balance-row-"]')).filter(r => r.scrollWidth > r.clientWidth + 1).map(r => r.dataset.testid)""")
    check('M balance cards no internal overflow', not bad, bad)
    await scr.scroll_into_view_if_needed()
    await page.screenshot(path='/app/test_reports/m_balance_cards.png', quality=40, type='jpeg')
    # 4 Kanäle
    await page.click('[data-testid="vp-view-four"]')
    await page.wait_for_selector('[data-testid="vd-channel-akku"] .recharts-surface', timeout=10000)
    for c in ['pv', 'haus', 'akku', 'netz']:
        h = await page.evaluate(f"""() => document.querySelector('[data-testid="vd-channel-{c}"] .recharts-responsive-container').getBoundingClientRect().height""")
        check(f'M channel {c} ~180px', abs(h - 180) < 3, h)
    tk = await ticks(page, '[data-testid="vd-channel-akku"]')
    ys = tk['y']
    xs = tk['x']
    right = [i for i in ys if '%' in i['t']]
    left = [i for i in ys if '%' not in i['t']]
    check('M akku SoC axis right present', len(right) >= 3, [i['t'] for i in right])
    ovl = max((i['r'] for i in left), default=0) < min((i['l'] for i in right), default=9999)
    check('M akku left/right axes no overlap', ovl)
    # SoC labels vs x-labels / container
    cont = await box(page, 'vd-channel-akku')
    check('M akku SoC labels inside card', all(i['r'] <= cont['x'] + cont['width'] for i in right), [round(i['r']) for i in right])
    check('M akku X no overlap', not overlaps(xs), [i['t'] for i in xs])
    check('M four no overflow', await overflow(page) <= 0)
    await page.locator('[data-testid="vd-channel-akku"]').scroll_into_view_if_needed()
    await page.screenshot(path='/app/test_reports/m_four.png', quality=40, type='jpeg')
    await page.click('[data-testid="vp-view-multi"]')
    # ohne Vergleich -> Tabelle
    await page.goto(BASE + '/verlauf?tag=2026-11-28', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vd-balance-screen"]')
    check('M no compare -> table', await page.get_attribute('[data-testid="vd-balance-screen"]', 'data-layout') == 'table')
    check('M no compare: no d/b cells', await page.locator('[data-testid="vd-balance-d-pv_kwh"]').count() == 0 and await page.locator('[data-testid="vd-balance-b-pv_kwh"]').count() == 0)
    check('M no compare overflow', await overflow(page) <= 0)


async def mobile_print(page):
    await page.goto(BASE + '/verlauf-druck?tag=2026-11-28&vergleich=2026-11-27', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vd-print-sheet"]')
    await page.wait_for_timeout(1000)
    z = float(await page.get_attribute('[data-testid="vd-print-sheet"]', 'data-zoom'))
    check('M print zoom ~0.47', 0.44 <= z <= 0.5, z)
    check('M print no overflow', await overflow(page) <= 0, await overflow(page))
    sb = await box(page, 'vd-print-sheet')
    check('M print sheet within viewport', sb['x'] >= 0 and sb['x'] + sb['width'] <= 390, sb)
    for tid in ['vd-print-back', 'vd-print-button']:
        bb = await box(page, tid)
        check(f'M print {tid} visible in viewport', await page.locator(f'[data-testid="{tid}"]').is_visible() and bb['x'] + bb['width'] <= 390, bb)
    check('M print balance stays table', await page.get_attribute('[data-testid="vd-balance-print"]', 'data-layout') == 'table')
    await page.screenshot(path='/app/test_reports/m_print.png', quality=40, type='jpeg')


async def mobile_pages(page):
    for p in ['/', '/verlauf', '/steuerung', '/geraete', '/diagnose', '/integrationen', '/doku']:
        await page.goto(BASE + p, wait_until='networkidle')
        await page.wait_for_timeout(1200)
        ov = await overflow(page)
        clipped = await page.evaluate("""() => Array.from(document.querySelectorAll('button,a,input,select,[role=tab]')).filter(e => {
            const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
            if (!r.width || s.visibility === 'hidden' || e.closest('[aria-hidden=true]')) return false;
            let p = e.parentElement; while (p) { const ps = getComputedStyle(p); if (/(auto|scroll)/.test(ps.overflowX)) return false; p = p.parentElement; }
            return r.right > window.innerWidth + 1 || r.left < -1;
        }).map(e => (e.dataset.testid || e.textContent.trim().slice(0, 30)))""")
        check(f'M page {p} no h-overflow', ov <= 0, ov)
        check(f'M page {p} no clipped controls', not clipped, clipped[:8])
        await page.screenshot(path=f"/app/test_reports/m_page{p.replace('/', '_') or '_root'}.png", quality=40, type='jpeg')


async def desktop(page):
    await page.goto(BASE + '/verlauf', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vp-title"]')
    title = (await page.locator('[data-testid="vp-title"]').inner_text()).strip()
    check('D full title', title == 'Energie-Analyse · Zeitverlauf & Tageswahl', repr(title))
    gl, vt, rt = await box(page, 'grafana-link'), await box(page, 'vp-view-toggle'), await box(page, 'vp-range-toggle')
    check('D order grafana < view < range same row', gl['x'] < vt['x'] < rt['x'] and abs(gl['y'] + gl['height'] / 2 - (vt['y'] + vt['height'] / 2)) < 8 and abs(vt['y'] - rt['y']) < 8, f"{gl} {vt} {rt}")
    tb = await box(page, 'vp-title')
    check('D title and controls one row', abs(tb['y'] + tb['height'] / 2 - (vt['y'] + vt['height'] / 2)) < 15, f"{tb} {vt}")
    gtxt = (await page.locator('[data-testid="grafana-link"]').inner_text()).strip()
    check('D grafana text', 'grafana' in gtxt.lower(), gtxt)
    await page.click('[data-testid="vp-view-four"]')
    await page.click('[data-testid="vp-range-6h"]')
    await page.wait_for_timeout(400)
    check('D aria-pressed four/6h', await page.get_attribute('[data-testid="vp-view-four"]', 'aria-pressed') == 'true' and await page.get_attribute('[data-testid="vp-range-6h"]', 'aria-pressed') == 'true' and await page.get_attribute('[data-testid="vp-range-1h"]', 'aria-pressed') == 'false')
    await page.reload(wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vp-view-four"]')
    ls = await page.evaluate("() => [localStorage.getItem('vp-view'), localStorage.getItem('vp-range')]")
    check('D persist after reload', await page.get_attribute('[data-testid="vp-view-four"]', 'aria-pressed') == 'true' and await page.get_attribute('[data-testid="vp-range-6h"]', 'aria-pressed') == 'true', ls)
    await page.click('[data-testid="vp-view-multi"]')
    await page.click('[data-testid="vp-range-1h"]')
    await page.goto(BASE + '/verlauf?tag=2026-11-28&vergleich=2026-11-27', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vd-multi-chart"]', timeout=15000)
    bb = await box(page, 'vd-multi-chart')
    check('D day multi 360px', abs(bb['height'] - 360) < 3, bb['height'])
    tk = await ticks(page, '[data-testid="vd-multi-chart"]')
    xt = [i['t'] for i in tk['x']]
    check('D X ticks every 3h', len(xt) >= 8 and '03:00' in xt and '21:00' in xt, xt)
    yt = [i['t'] for i in tk['y']]
    check('D Y axis with W', yt and all('W' in t for t in yt), yt)
    leg = await page.locator('[data-testid="vd-legend"]').inner_text()
    print(f"INFO desktop legend {leg!r}")
    check('D balance table layout', await page.get_attribute('[data-testid="vd-balance-screen"]', 'data-layout') == 'table')
    check('D balance d cell present', await page.locator('[data-testid="vd-balance-d-pv_kwh"]').count() == 1)
    await page.screenshot(path='/app/test_reports/d_day.png', quality=40, type='jpeg')
    await page.click('[data-testid="vp-view-four"]')
    await page.wait_for_selector('[data-testid="vd-channel-pv"] .recharts-responsive-container')
    h = await page.evaluate("""() => document.querySelector('[data-testid="vd-channel-pv"] .recharts-responsive-container').getBoundingClientRect().height""")
    check('D channel 210px', abs(h - 210) < 3, h)
    await page.click('[data-testid="vp-view-multi"]')
    await page.goto(BASE + '/verlauf-druck?tag=2026-11-28&vergleich=2026-11-27', wait_until='networkidle')
    await page.wait_for_selector('[data-testid="vd-print-sheet"]')
    z = await page.get_attribute('[data-testid="vd-print-sheet"]', 'data-zoom')
    w = (await box(page, 'vd-print-sheet'))['width']
    check('D print zoom 1.00 and ~794px', z == '1.00' and abs(w - 793.7) < 3, f"{z} {w}")


async def main():
    import requests
    cfg = requests.get(BASE + '/api/config', timeout=15).json()
    gurl = cfg.get('grafana_url')
    print('INFO grafana_url', gurl)
    async with async_playwright() as p:
        br = await p.chromium.launch()
        for fn, vp, touch in [(mobile_header, MOB, True), (mobile_live_charts, MOB, True), (mobile_day, MOB, True),
                              (mobile_print, MOB, True), (mobile_pages, MOB, True), (desktop, DESK, False)]:
            ctx = await br.new_context(viewport=vp, has_touch=touch, is_mobile=touch, device_scale_factor=1)
            page = await ctx.new_page()
            try:
                if fn is mobile_header:
                    await fn(page, gurl)
                elif fn is mobile_live_charts:
                    await page.goto(BASE + '/verlauf', wait_until='networkidle')
                    await fn(page)
                else:
                    await fn(page)
            except Exception as e:
                check(f'{fn.__name__} exception', False, repr(e)[:400])
            await ctx.close()
        await br.close()
    ok = sum(1 for _, r in RES if r)
    print(f"\nRESULT {ok}/{len(RES)} passed")
    for n, r in RES:
        if not r:
            print('  FAILED:', n)


if __name__ == '__main__':
    asyncio.run(main())
