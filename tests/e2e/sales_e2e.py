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
def api(path, body=None, method=None):
    req = urllib.request.Request(API + path, method=method or ('POST' if body is not None else 'GET'), data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())
def pick(locator, text):
    locator.select_option(label=next(o for o in locator.locator('option').all_inner_texts() if text in o))

cb = api('/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'}); bb = api('/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
A = {tag: api('/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': cb['id'] if sp == 2 else bb['id'], 'sex': sx, 'birthDate': born})['id']
     for tag, sp, sx, born in [('CAB-1', 2, 'F', '2021-01-01'), ('BEC-1', 1, 'M', ago(240).isoformat()), ('KID-2', 2, 'M', ago(70).isoformat())]}
for _t in [t for t in A if t.startswith('CAB')]: api('/reproduction/births', {'damId': A[_t], 'birthDate': '2024-03-01', 'stillbornCount': 1})
api(f"/herd/animals/{A['BEC-1']}/weights", {'weighedOn': ago(3).isoformat(), 'weightKg': 150})
d1 = api('/milking/days', {'collectionDate': ago(1).isoformat(), 'totalLiters': 50, 'goatIds': [A['CAB-1']]})
own = {p['sku']: p['id'] for p in api('/cheese/catalog')['ownCheeses']}
api('/cheese/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 9.5}, {'productId': own['QSO-PAN'], 'quantity': 12}]})
api('/slaughter/runs', {'runDate': today.isoformat(), 'slaughterhouse': 'Rastro', 'kids': [{'animalId': A['KID-2'], 'liveWeightKg': 20, 'carcassWeightKg': 10.4}]})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)
    main = lambda: pg.locator('main').inner_text()

    pg.goto(f'{BASE}/panel', wait_until='networkidle')
    pg.locator('summary', has_text='Ventas').first.click(); pg.get_by_role('link', name='Pedidos', exact=True).click(); pg.wait_for_url(re.compile(r'/panel/ventas$')); pg.wait_for_timeout(400)
    check(pg.get_by_text('No hay pedidos con este filtro').is_visible() and '$0.00' in pg.locator('.panel-metrics').inner_text(), 'Menú lleva a Ventas vacía')
    # Venta en el momento
    pg.get_by_role('link', name='Nueva venta').first.click(); pg.wait_for_url(re.compile('ventas/nueva')); pg.wait_for_timeout(500)
    pg.get_by_role('button', name='Nuevo cliente').click(); pg.get_by_label('Nombre o razón social *').fill('Restaurante El Mezquite')
    pg.get_by_label('Dirección de entrega').fill('Calle Hidalgo 12, Castaños'); pg.get_by_label('RFC').fill('rem010101ab1')
    pg.get_by_role('button', name='Agregar cliente').click(); pg.wait_for_timeout(400)
    check('Restaurante El Mezquite' in pg.get_by_label('Cliente *').locator('option:checked').inner_text(), 'Cliente nuevo queda elegido')
    pg.get_by_role('button', name='Agregar queso').click(); pick(pg.get_by_label('Queso (renglón 1) *'), 'Queso Panela')
    check(pg.get_by_label('Precio por pieza (renglón 1) *').input_value() == '120', 'Precio sugerido del catálogo')
    pg.get_by_label('Cantidad en piezas (renglón 1) *').fill('20')
    pg.get_by_role('button', name='Agregar queso').click(); pick(pg.get_by_label('Queso (renglón 2) *'), 'Queso Canasta')
    opts = pg.get_by_label('Queso (renglón 2) *').locator('option').all_inner_texts()
    check(not any('Panela' in o for o in opts), 'Un queso ya elegido no se repite en otro renglón')
    pg.get_by_label('Cantidad en kg (renglón 2) *').fill('5.5')
    pg.get_by_role('button', name='Registrar venta').click(); pg.wait_for_timeout(200)
    check(pg.get_by_text('Renglón 1: solo hay 12 piezas de Queso Panela Artesanal.').is_visible(), 'Más queso del disponible se detiene')
    pg.get_by_label('Cantidad en piezas (renglón 1) *').fill('2')
    pg.get_by_label('Entregar a domicilio (queso)').check(); pg.wait_for_timeout(100)
    check(pg.get_by_label('Dirección de entrega *').input_value() == 'Calle Hidalgo 12, Castaños', 'Dirección del cliente por omisión')
    check('$900.00' in pg.locator('.sl-total').inner_text(), 'Total antes de guardar')
    pg.get_by_label('Forma de pago *').select_option('transfer')
    pg.screenshot(path=f'{OUT}/sale-form.png', full_page=True)
    pg.get_by_role('button', name='Registrar venta').click(); pg.wait_for_url(re.compile(r'/ventas(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text('Venta registrada y cobrada: $900.00. Pedido 1, Restaurante El Mezquite.').is_visible(), 'Venta registrada con aviso')
    # Encargo de becerro y canal
    pg.get_by_role('link', name='Nueva venta').first.click(); pg.wait_for_url(re.compile('ventas/nueva')); pg.wait_for_timeout(500)
    pg.get_by_role('button', name='Nuevo cliente').click(); pg.get_by_label('Nombre o razón social *').fill('Ganadera Los Nogales')
    pg.get_by_label('Tipo *').select_option(label='Comprador de ganado'); pg.get_by_role('button', name='Agregar cliente').click(); pg.wait_for_timeout(400)
    pg.get_by_label('Encargo (se entrega y cobra después)').check(); pg.get_by_label('Entrega estimada').fill((today + datetime.timedelta(days=1)).isoformat())
    pg.get_by_role('button', name='Agregar ganado en pie').click(); pick(pg.get_by_label('Ganado en pie (renglón 1) *'), 'BEC-1')
    check(pg.get_by_label('Kg en pie (renglón 1) *').get_attribute('placeholder') == 'Último: 150', 'Último peso como referencia')
    pg.get_by_label('Kg en pie (renglón 1) *').fill('152'); pg.get_by_label('Precio por kg (renglón 1) *').fill('55')
    pg.get_by_role('button', name='Agregar canal').click(); pick(pg.get_by_label('Cabrito en canal (renglón 2) *'), 'KID-2'); pg.get_by_label('Precio por kg (renglón 2) *').fill('160')
    check('$8,360.00' in main() and '$1,664.00' in main() and '$10,024.00' in pg.locator('.sl-total').inner_text(), 'Ganado y canal por kilo con importes')
    pg.get_by_role('button', name='Registrar encargo').click(); pg.wait_for_url(re.compile(r'/ventas(\?|$)')); pg.wait_for_timeout(500)
    check(pg.get_by_text('Encargo registrado: $10,024.00').is_visible(), 'Encargo registrado')
    m = pg.locator('.panel-metrics').inner_text()
    check('$900.00' in m and re.search(r'Encargos pendientes\s+1', m) is not None, f'Métricas: {m!r}')
    pg.get_by_role('button', name='Encargos').click(); pg.wait_for_timeout(100)
    check(pg.locator('table tbody tr').count() == 1 and dmy(today + datetime.timedelta(days=1)) in pg.locator('table').inner_text(), 'Filtro de encargos con fecha estimada')
    pg.screenshot(path=f'{OUT}/overview.png', full_page=True)
    # Editar y entregar
    pg.get_by_role('link', name='Pedido 2').click(); pg.wait_for_url(re.compile(r'/ventas/2$')); pg.wait_for_timeout(600)
    check(pg.get_by_text('Encargo pendiente').is_visible() and pg.get_by_label('Kg en pie (renglón 1) *').input_value() == '152', 'Encargo editable con sus renglones')
    pg.get_by_label('Precio por kg (renglón 1) *').fill('56'); pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(600)
    check(pg.get_by_text('Encargo actualizado.').is_visible() and '$10,176.00' in pg.locator('.sl-total').inner_text(), 'Encargo actualizado')
    pg.get_by_role('button', name='Entregar y cobrar').first.click(); pg.wait_for_timeout(200); pg.get_by_role('dialog').get_by_role('button', name='Entregar y cobrar').click(); pg.wait_for_timeout(700)
    t = main()
    check(pg.get_by_text('Encargo entregado y cobrado.').is_visible() and 'Entregada' in t and '$10,176.00 · Efectivo' in t, 'Entregado: solo lectura con pago')
    pg.get_by_label('Folio fiscal *').fill('A-200'); pg.get_by_role('button', name='Guardar factura').click(); pg.wait_for_timeout(400)
    check(pg.get_by_text('Ganadera Los Nogales no tiene RFC').is_visible(), 'Factura sin RFC explica el motivo')
    # Factura y cancelación de la primera venta
    pg.goto(f'{BASE}/panel/ventas/1', wait_until='networkidle'); pg.wait_for_timeout(400)
    pg.get_by_label('Folio fiscal *').fill('a-100'); pg.get_by_role('button', name='Guardar factura').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('Folio A-100').is_visible(), 'Factura guardada')
    pg.screenshot(path=f'{OUT}/delivered.png', full_page=True)
    pg.get_by_role('button', name='Cancelar venta').click(); pg.get_by_role('button', name='Sí, cancelar').click(); pg.wait_for_timeout(500)
    check(pg.get_by_text('quítala primero').is_visible(), 'Con factura no se cancela')
    pg.get_by_role('button', name='Volver').last.click(); pg.get_by_role('button', name='Quitar factura').click(); pg.wait_for_timeout(500)
    pg.get_by_role('button', name='Cancelar venta').click(); pg.get_by_role('button', name='Sí, cancelar').click(); pg.wait_for_timeout(600)
    check(pg.get_by_text('Venta cancelada').is_visible() and 'Cancelada' in main(), 'Venta cancelada')
    # Clientes
    pg.goto(f'{BASE}/panel/ventas/clientes', wait_until='networkidle'); pg.wait_for_timeout(300)
    check(pg.locator('table tbody tr').count() == 2, 'Lista de clientes')
    pg.get_by_label('Buscar').fill('nog'); pg.wait_for_timeout(600)
    check(pg.locator('table tbody tr').count() == 1, 'Búsqueda de clientes')
    pg.get_by_role('button', name='Editar Ganadera Los Nogales').click(); pg.get_by_label('RFC').fill('GLN010101AB2'); pg.get_by_role('button', name='Guardar cliente').click(); pg.wait_for_timeout(500)
    check('GLN010101AB2' in pg.locator('table').inner_text(), 'Editar cliente')
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE)
        for u in ['/panel/ventas', '/panel/ventas/nueva', '/panel/ventas/2', '/panel/ventas/clientes']:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(200)
            if u.endswith('nueva'):
                p2.get_by_role('button', name='Agregar queso').click(); p2.get_by_role('button', name='Agregar canal').click(); p2.wait_for_timeout(100)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    bad = [e for e in errors if not re.search(r'status of (409|422)', e)]
    check(not bad, f'Sin errores de consola salvo 409/422 esperados: {bad[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
