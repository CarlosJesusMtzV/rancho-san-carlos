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

cap = api('/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'}); bov = api('/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
ids = {}
for tag, sp, sex in [('CAB-1', 2, 'F'), ('CAB-2', 2, 'F'), ('CAB-3', 2, 'F'), ('MACHO-1', 2, 'M'), ('VACA-1', 1, 'F')]:
    ids[tag] = api('/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': cap['id'] if sp == 2 else bov['id'], 'sex': sex, 'birthDate': '2021-01-01'})['id']
for _t, _i in list(ids.items()):
    if _t.startswith('CAB'): api('/reproduction/births', {'damId': _i, 'birthDate': '2024-03-01', 'stillbornCount': 1})
med = api('/animal-health/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
api('/animal-health/events', {'animalIds': [ids['CAB-3']], 'eventDate': ago(1).isoformat(), 'eventType': 'illness', 'treatments': [{'supplyId': med['id'], 'dose': '5 ml'}]})
api('/milking/days', {'collectionDate': ago(2).isoformat(), 'totalLiters': 6, 'goatIds': [ids['CAB-1'], ids['CAB-2'], ids['CAB-3']]})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)
    box = lambda tag: pg.locator('.mk-table tbody tr', has_text=re.compile(rf'^\s*{tag}\b')).locator('input')

    pg.goto(f'{BASE}/panel', wait_until='networkidle')
    pg.get_by_role('link', name='Ordeña').first.click(); pg.wait_for_url(re.compile(r'/panel/ordena$')); pg.wait_for_timeout(400)
    check(True, 'Menú lleva a Ordeña')
    metrics = pg.locator('.panel-metrics').inner_text()
    check('6 L' in metrics and dmy(ago(2)) in metrics, f'Métrica de la última ordeña: {metrics[:80]!r}')
    labels = pg.locator('.mk').inner_text()
    check('MACHO-1' not in labels and 'VACA-1' not in labels, 'Solo cabras hembra en la lista')
    check(box('CAB-1').is_checked() and box('CAB-2').is_checked() and box('CAB-3').count() == 0, 'Solo aparecen las que se pueden ordeñar, marcadas; la tratada no')
    check('1 con retiro de leche' in labels, 'Resume las que no aparecen y por qué')
    check('2 de 2 cabras marcadas' in pg.locator('.mk-head').inner_text(), 'Contador 2 de 2')
    pg.get_by_role('button', name='Registrar ordeña').click(); pg.wait_for_timeout(200)
    check(pg.get_by_text('Indica la fecha y el total de litros.').is_visible(), 'Valida litros vacíos')
    pg.get_by_label('Total de litros *').fill('5.5'); pg.wait_for_timeout(100)
    check('2.75 L por cabra' in pg.locator('.panel-actions').inner_text(), 'Promedio por cabra antes de guardar')
    pg.screenshot(path=f'{OUT}/milking-form.png', full_page=True)
    pg.get_by_role('button', name='Registrar ordeña').click(); pg.wait_for_timeout(600)
    check(pg.get_by_text(f'lote LL-{today:%Y%m%d}').is_visible(), 'Toast con lote del día')
    check(pg.get_by_text('Ese día ya tiene ordeña').is_visible(), 'Hoy ya registrado: aviso en vez de formulario')
    rows = pg.locator('table tbody tr')
    check(rows.count() == 2 and '5.5 L' in rows.first.inner_text() and '2.75 L' in rows.first.inner_text(), 'Tabla con la nueva ordeña arriba')
    pg.screenshot(path=f'{OUT}/milking.png', full_page=True)
    # Fecha pasada con ordeña
    # Editar
    pg.get_by_role('link', name='Editarla').click(); pg.wait_for_url(re.compile(r'/ordena/\d+$')); pg.wait_for_timeout(500)
    check(pg.get_by_role('heading', name=f'Ordeña del {dmy(today)}').is_visible(), 'Detalle con fecha')
    box('CAB-2').uncheck(); pg.get_by_label('Total de litros *').fill('3'); pg.get_by_label('Notas').fill('Una cabra coja')
    pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('Ordeña actualizada.').is_visible() and not box('CAB-2').is_checked(), 'Edición guardada')
    pg.get_by_role('link', name='Volver a ordeña').click(); pg.wait_for_timeout(500)
    r = pg.locator('table tbody tr').first.inner_text()
    check('3 L' in r and 'Una cabra coja' in r and re.search(r'\t1\t', r), f'Tabla refleja edición: {r!r}')
    # Ordeña antigua con CAB-3 (ya en retiro hoy) sigue mostrándola marcada
    pg.get_by_role('link', name=dmy(ago(2))).click(); pg.wait_for_timeout(500)
    check(box('CAB-3').is_checked() and box('CAB-3').is_enabled(), 'Ordeña anterior al tratamiento conserva la cabra')
    # Eliminar
    pg.goto(f'{BASE}/panel/ordena', wait_until='networkidle'); pg.locator('table tbody tr').first.get_by_role('link').click(); pg.wait_for_timeout(400)
    pg.get_by_role('button', name='Eliminar').first.click(); pg.wait_for_timeout(200)
    pg.get_by_role('button', name='Eliminar ordeña').click(); pg.wait_for_url(re.compile(r'/ordena(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text(f'Ordeña del {dmy(today)} eliminada.').is_visible() and pg.get_by_role('button', name='Registrar ordeña').is_visible(), 'Eliminada y formulario disponible de nuevo')
    check(pg.locator('table').last.locator('tbody tr').count() == 1, 'Queda una ordeña')
    # Cambiar fecha a la que ya tiene ordeña
    pg.get_by_label('Fecha *').fill(ago(2).isoformat()); pg.wait_for_timeout(400)
    check(pg.get_by_text('Ese día ya tiene ordeña').is_visible(), 'Fecha con ordeña: aviso')
    pg.get_by_label('Fecha *').fill(ago(5).isoformat()); pg.wait_for_timeout(400)
    check(pg.get_by_role('button', name='Registrar ordeña').is_visible() and box('CAB-3').is_enabled() and box('CAB-3').is_checked(), 'Otra fecha: formulario de nuevo y CAB-3 sin retiro antes del tratamiento')
    # Responsive y oscuro
    day_id = api('/milking/days')[0]['id']
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE)
        for u in ['/panel/ordena', f'/panel/ordena/{day_id}']:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(200)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    check(not errors, f'Sin errores de consola: {errors[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
