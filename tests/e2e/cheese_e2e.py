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

br = api('/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
goats = [api('/herd/animals', {'visualTag': f'CAB-{i}', 'speciesId': 2, 'breedId': br['id'], 'sex': 'F', 'birthDate': '2021-01-01'})['id'] for i in range(3)]
for _g in goats: api('/reproduction/births', {'damId': _g, 'birthDate': '2024-03-01', 'stillbornCount': 1})
d1 = api('/milking/days', {'collectionDate': ago(2).isoformat(), 'totalLiters': 50, 'goatIds': goats})
d2 = api('/milking/days', {'collectionDate': ago(1).isoformat(), 'totalLiters': 40, 'goatIds': goats[:2]})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)
    row = lambda text: pg.locator('table tbody tr', has_text=text)

    pg.goto(f'{BASE}/panel', wait_until='networkidle')
    pg.locator('summary', has_text='Quesería').first.click(); pg.get_by_role('link', name='Existencias', exact=True).click(); pg.wait_for_url(re.compile(r'/queseria$')); pg.wait_for_timeout(400)
    m = pg.locator('.panel-metrics').inner_text()
    check('0 kg' in m and '0 piezas' in m and 'De proveedor, leche de vaca' in m and pg.get_by_text('No hay queso en existencia').is_visible(), 'Menú lleva a Quesería vacía con métricas por producto')

    # Tanda
    pg.get_by_role('link', name='Registrar tanda').first.click(); pg.wait_for_url(re.compile('tandas/nueva')); pg.wait_for_timeout(400)
    L1, L2 = f"Litros de {d1['code']}", f"Litros de {d2['code']}"
    check(pg.get_by_label(L1).input_value() == '50' and pg.get_by_label(L2).input_value() == '40', 'Hoy: aparecen las dos ordeñas marcadas con sus litros')
    pg.get_by_label('Fecha de elaboración *').fill(ago(2).isoformat()); pg.wait_for_timeout(600)
    check(pg.get_by_label(L1).input_value() == '50' and pg.get_by_label(L2).count() == 0 and pg.get_by_label('Caducidad *').count() == 0, 'Con fecha de hace 2 días solo sale esa ordeña; sin caducidad')
    pg.get_by_label('Queso Canasta de Cabra (piezas)').fill('2'); pg.get_by_label('Queso Canasta de Cabra (kg en total)').fill('9.5')
    pg.get_by_label('Queso Panela Artesanal (piezas de 1 kg)').fill('12'); pg.get_by_label(L1).fill('60')
    pg.get_by_role('button', name='Registrar tanda').click(); pg.wait_for_timeout(200)
    check(pg.locator('.message').filter(has_text='quedan 50 L').count() == 1 and pg.get_by_label('Queso Canasta de Cabra (kg en total)').input_value() == '9.5', 'Valida litros contra la ordeña y conserva lo capturado')
    pg.get_by_label(L1).fill('50')
    pg.screenshot(path=f'{OUT}/batch-form.png', full_page=True)
    pg.get_by_role('button', name='Registrar tanda').click(); pg.wait_for_url(re.compile(r'/queseria(\?|$)')); pg.wait_for_timeout(500)
    code = 'QF-' + ago(2).strftime('%Y%m%d')
    check(pg.get_by_text(f'Tanda {code} registrada: 9.5 kg y 12 piezas.').is_visible(), 'Tanda registrada con aviso')
    check(row('Queso Panela').count() == 1 and '12 piezas' in row('Queso Panela').inner_text() and 'caduca' not in pg.locator('main').inner_text(), 'Existencias sin caducidad')
    # Venta de 3 panelas (en lugar de merma: ya no se registran salidas que no son venta)
    check(row('Queso Panela').get_by_role('button', name='Merma').count() == 0 and 'ACCIONES' not in pg.locator('table').last.inner_text().upper(), 'Existencias sin columna de acciones ni merma')
    cust = api('/sales/customers', {'name': 'Mostrador de prueba', 'customerTypeId': 3})
    pan = next(x for x in api(f'/sales/available?date={today.isoformat()}')['cheese'] if x['code'] == code and 'Panela' in x['productName'])
    sale = api('/sales/orders', {'customerId': cust['id'], 'orderDate': today.isoformat(), 'deliveryType': 'pickup', 'items': [{'kind': 'cheese', 'source': pan['source'], 'sourceId': pan['sourceId'], 'quantity': 3}], 'deliverNow': {'paymentMethod': 'cash'}})
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(400)
    check('9 piezas' in row('Queso Panela').inner_text(), 'Vendidas 3: quedan 9')
    # Compra
    pg.get_by_role('link', name='Comprar asadero').first.click(); pg.wait_for_url(re.compile('compras/nueva')); pg.wait_for_timeout(400)
    pg.get_by_role('button', name='Nuevo proveedor').click(); pg.get_by_label('Nombre *').fill('Quesos La Laguna'); pg.get_by_label('Teléfono').fill('866 123 4567')
    pg.get_by_role('button', name='Agregar proveedor').click(); pg.wait_for_timeout(400)
    check('Quesos La Laguna' in pg.get_by_label('Proveedor *').locator('option:checked').inner_text(), 'Proveedor nuevo queda elegido')
    pg.get_by_label('Piezas *').fill('20'); pg.get_by_label('Costo por pieza (MXN) *').fill('55'); pg.wait_for_timeout(100)
    check('$1,100.00' in pg.locator('main').inner_text() and 'son 10 kg' in pg.locator('main').inner_text().replace('piezas son', 'son'), 'Total y kilos (piezas de medio kilo) antes de guardar')
    pg.screenshot(path=f'{OUT}/purchase-form.png', full_page=True)
    pg.get_by_role('button', name='Registrar compra').click(); pg.wait_for_url(re.compile(r'/queseria(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text('20 piezas de Queso Asadero por $1,100.00').is_visible() and 'De proveedor' in row('Queso Asadero').inner_text(), 'Compra registrada y marcada de proveedor')
    m = pg.locator('.panel-metrics').inner_text()
    check('9.5 kg' in m and '9 piezas' in m and '20 piezas' in m, f'Métricas: {m!r}')
    pg.screenshot(path=f'{OUT}/overview.png', full_page=True)
    # Edición de tanda
    row('Queso Panela').get_by_role('link', name=code).click(); pg.wait_for_url(re.compile(r'tandas/\d+$')); pg.wait_for_timeout(500)
    check(pg.get_by_text('Ya salieron 3 piezas: no puede ser menos.').is_visible(), 'La edición muestra lo consumido')
    pg.get_by_label('Queso Panela Artesanal (piezas de 1 kg)').fill('2'); pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('ya salieron 3 piezas; la tanda no puede quedar en menos').is_visible(), 'Bajar de lo consumido: error de la API')
    pg.get_by_label('Queso Panela Artesanal (piezas de 1 kg)').fill('14'); pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('Tanda actualizada.').is_visible(), 'Tanda actualizada')
    pg.get_by_role('button', name='Eliminar').first.click(); pg.get_by_role('button', name='Eliminar tanda').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('ya tiene ventas; no se puede eliminar').is_visible(), 'Eliminar con ventas explica el motivo')
    pg.get_by_role('button', name='Cancelar').last.click()
    # Historial
    pg.goto(f'{BASE}/panel/queseria/historial', wait_until='networkidle'); pg.wait_for_timeout(300)
    txt = pg.locator('main').inner_text()
    check('Queso Canasta de Cabra' in txt and '9.5 kg' in txt and '14 piezas' in txt and 'Mermas' not in txt, 'Historial: tandas con lo que salió de cada una, sin mermas')
    pg.screenshot(path=f'{OUT}/history.png', full_page=True)
    pg.get_by_role('button', name=re.compile('Compras de asadero')).click(); pg.wait_for_timeout(200); txt = pg.locator('main').inner_text()
    check('Quesos La Laguna' in txt and '$1,100.00' in txt, 'Historial: compras de asadero')
    pg.get_by_role('button', name=re.compile(r'^Tandas')).click(); pg.wait_for_timeout(200)
    api(f"/sales/orders/{sale['id']}/cancel", {})
    pg.get_by_role('link', name=code).click(); pg.wait_for_timeout(500)
    pg.get_by_role('button', name='Eliminar').first.click(); pg.get_by_role('button', name='Eliminar tanda').click(); pg.wait_for_url(re.compile(r'/queseria(\?|$)')); pg.wait_for_timeout(400)
    check(pg.get_by_text(f'Tanda {code} eliminada; su leche queda libre.').is_visible(), 'Cancelada la venta, la tanda se elimina')
    # Desde Ordeña
    pg.goto(f"{BASE}/panel/ordena/{d2['id']}", wait_until='networkidle'); pg.wait_for_timeout(300)
    pg.get_by_role('link', name='Hacer tanda de queso con esta leche').click(); pg.wait_for_url(re.compile('ordena=')); pg.wait_for_timeout(400)
    check(pg.get_by_label(f"Litros de {d2['code']}").input_value() == '40' and pg.get_by_label(f"Litros de {d1['code']}").count() == 0
          and pg.get_by_label('Fecha de elaboración *').input_value() == ago(1).isoformat(), 'Desde la ordeña, la tanda viene con su leche y fecha')
    pg.get_by_label('Queso Canasta de Cabra (kg en total)').fill('4.75'); pg.get_by_role('button', name='Registrar tanda').click(); pg.wait_for_url(re.compile(r'/queseria(\?|$)')); pg.wait_for_timeout(300)
    pg.goto(f"{BASE}/panel/ordena/{d2['id']}", wait_until='networkidle'); pg.wait_for_timeout(300)
    check(pg.get_by_text('Leche usada en quesería').is_visible() and 'QF-' + ago(1).strftime('%Y%m%d') in pg.locator('main').inner_text(), 'La ordeña muestra su tanda')
    pg.get_by_role('button', name='Eliminar').first.click(); pg.get_by_role('button', name='Eliminar ordeña').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('elimina la tanda primero en Quesería').is_visible(), 'No se elimina una ordeña con tanda')
    # Sitio público
    pg.goto(f'{BASE}/', wait_until='networkidle'); pg.wait_for_timeout(300)
    site = pg.locator('body').inner_text().lower()
    check('asadero de cabra' not in site and 'queso asadero artesanal' not in site and 'leche de vaca' in site and 'de proveedor' in site and 'queso canasta y panela de cabra' in site, 'Sitio: asadero de proveedor y de vaca, no de cabra')
    # Responsive y oscuro
    batch_id = api('/cheese/batches')[0]['id']; purchase_id = api('/cheese/purchases')[0]['id']
    urls = ['/panel/queseria', '/panel/queseria/tandas/nueva', f'/panel/queseria/tandas/{batch_id}', '/panel/queseria/compras/nueva', f'/panel/queseria/compras/{purchase_id}', '/panel/queseria/historial', f"/panel/ordena/{d2['id']}", '/']
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE)
        for u in urls:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(200)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            if u != '/': p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    bad = [e for e in errors if not re.search(r'status of (409|422)', e)]
    check(not bad, f'Sin errores de consola salvo 409/422 esperados: {bad[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
