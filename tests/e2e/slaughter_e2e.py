import config
import apiauth
import re, sys, json, datetime, urllib.request
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; BASE = config.BASE; API = config.API
today = datetime.date.today(); ago = lambda n: (today - datetime.timedelta(days=n)); dmy = lambda d: d.strftime('%d/%m/%Y')
fails = 0
def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg); fails += 0 if cond else 1
def proxy(route): route.fulfill(response=route.fetch(url=route.request.url.replace(BASE + '/api', API)))
def api(path, body=None):
    req = urllib.request.Request(API + path, method='POST' if body is not None else 'GET', data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())

br = api('/herd/breeds', {'speciesId': 2, 'name': 'Cabruna', 'purpose': 'milk'})
A = {tag: api('/herd/animals', {'visualTag': tag, 'speciesId': 2, 'breedId': br['id'], 'sex': 'M', 'birthDate': ago(d).isoformat()})['id'] for tag, d in [('CAB-1', 70), ('CAB-2', 80), ('CAB-3', 60)]}
med = api('/animal-health/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
api('/animal-health/events', {'animalIds': [A['CAB-3']], 'eventDate': ago(2).isoformat(), 'eventType': 'illness', 'treatments': [{'supplyId': med['id'], 'dose': '5 ml'}]})
api(f"/herd/animals/{A['CAB-1']}/weights", {'weighedOn': ago(5).isoformat(), 'weightKg': 17.5})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)
    box = lambda tag: pg.locator('label.sl-kid', has_text=tag).locator('input')

    pg.goto(f'{BASE}/panel', wait_until='networkidle')
    pg.get_by_role('link', name='Matanza de cabritos').first.click(); pg.wait_for_url(re.compile(r'/panel/matanza$')); pg.wait_for_timeout(400)
    check(pg.get_by_text('No hay canales disponibles').is_visible() and pg.get_by_text('Aún no hay matanzas registradas').is_visible(), 'Menú lleva a Matanza vacía')
    pg.get_by_role('link', name='Registrar matanza').first.click(); pg.wait_for_url(re.compile('matanza/nueva')); pg.wait_for_timeout(500)
    lst = pg.locator('.sl-list').inner_text()
    check(lst.index('CAB-3') < lst.index('CAB-1') < lst.index('CAB-2') and box('CAB-3').is_disabled() and f'retiro de carne hasta el {dmy(ago(2) + datetime.timedelta(days=28))}' in lst and 'último peso 17.5 kg' in lst, 'Cabritos del más joven al más viejo, retiro y último peso')
    pg.get_by_label('Rastro o matancero *').fill('Rastro Municipal de Castaños'); pg.get_by_label('Pago total (MXN)').fill('300')
    box('CAB-1').check(); box('CAB-2').check(); pg.wait_for_timeout(100)
    check(pg.get_by_label('Peso vivo de CAB-1 (kg) *').get_attribute('placeholder') == 'Último: 17.5', 'Pesos por cabrito con último peso de referencia')
    pg.get_by_label('Peso vivo de CAB-1 (kg) *').fill('18'); pg.get_by_label('Canal de CAB-1 (kg) *').fill('9.5')
    pg.get_by_label('Peso vivo de CAB-2 (kg) *').fill('9'); pg.get_by_label('Canal de CAB-2 (kg) *').fill('10.4')
    pg.get_by_role('button', name='Registrar matanza').click(); pg.wait_for_timeout(200)
    check(pg.get_by_text('CAB-2: la canal no puede pesar más que el cabrito vivo.').is_visible() and pg.get_by_label('Canal de CAB-1 (kg) *').input_value() == '9.5', 'Canal más pesada se detiene y conserva lo capturado')
    pg.get_by_label('Peso vivo de CAB-2 (kg) *').fill('20'); pg.wait_for_timeout(100)
    t = pg.locator('main').inner_text()
    check('38 kg vivo, 19.9 kg en canal (52.4 %) · $150.00 por cabrito' in t and '52.8 %' in t, 'Totales, rendimiento y pago por cabrito antes de guardar')
    pg.screenshot(path=f'{OUT}/form.png', full_page=True)
    pg.get_by_role('button', name='Registrar matanza').click(); pg.wait_for_url(re.compile(r'/matanza(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text(f'Matanza del {dmy(today)} registrada: 2 cabritos, 19.9 kg en canal.').is_visible(), 'Matanza registrada con aviso')
    m = pg.locator('.panel-metrics').inner_text()
    check('19.9 kg' in m and '52.4 %' in m and pg.locator('table').first.locator('tbody tr').count() == 2, f'Canales disponibles y rendimiento: {m!r}')
    pg.screenshot(path=f'{OUT}/overview.png', full_page=True)
    # Editar
    pg.locator('table').nth(1).get_by_role('link', name=dmy(today)).click(); pg.wait_for_url(re.compile(r'/matanza/\d+$')); pg.wait_for_timeout(500)
    check(pg.get_by_label('Fecha *').is_disabled() and box('CAB-1').is_checked() and pg.get_by_label('Canal de CAB-2 (kg) *').input_value() == '10.4', 'Edición con fecha fija y pesos cargados')
    box('CAB-2').uncheck(); pg.get_by_label('Pago total (MXN)').fill('200'); pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(600)
    check(pg.get_by_text('Matanza actualizada.').is_visible() and not box('CAB-2').is_checked() and box('CAB-2').is_enabled() and '$200.00 por cabrito' in pg.locator('main').inner_text(), 'Quitar un cabrito: vuelve a la lista como disponible')
    # Eliminar
    pg.get_by_role('button', name='Eliminar').first.click(); pg.get_by_role('button', name='Eliminar matanza').click(); pg.wait_for_url(re.compile(r'/matanza(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text('sus cabritos vuelven al hato').is_visible() and pg.get_by_text('No hay canales disponibles').is_visible(), 'Eliminada: sin canales')
    run_id = api('/slaughter/runs', {'runDate': today.isoformat(), 'slaughterhouse': 'Matancero', 'cost': 150, 'kids': [{'animalId': A['CAB-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9}]})['id']
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE)
        for u in ['/panel/matanza', '/panel/matanza/nueva', f'/panel/matanza/{run_id}']:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(200)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    check(not errors, f'Sin errores de consola: {errors[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
