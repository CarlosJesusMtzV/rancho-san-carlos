import config
import apiauth
import re, sys, json, datetime, urllib.request
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; BASE = config.BASE; API = config.API
today = datetime.date.today(); ago = lambda n: (today - datetime.timedelta(days=n))
fails = 0
def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg); fails += 0 if cond else 1
def api(path, body=None, method=None):
    req = urllib.request.Request(API + path, method=method or ('POST' if body is not None else 'GET'), data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())
pub_opener = urllib.request.build_opener()
def pub(path, body):
    req = urllib.request.Request(API + path, method='POST', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'X-Forwarded-For': '10.1.1.1'})
    return json.loads(pub_opener.open(req).read())

cb = api('/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
g = api('/herd/animals', {'visualTag': 'CAB-1', 'speciesId': 2, 'breedId': cb['id'], 'sex': 'F', 'birthDate': '2021-01-01'})['id']
api('/reproduction/births', {'damId': g, 'birthDate': '2024-03-01', 'stillbornCount': 1})
d1 = api('/milking/days', {'collectionDate': ago(1).isoformat(), 'totalLiters': 100, 'goatIds': [g]})
own = {p['sku']: p['id'] for p in api('/cheese/catalog')['ownCheeses']}
api('/cheese/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 15, 'pieces': 3}, {'productId': own['QSO-PAN'], 'quantity': 10}]})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    errors = []
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True); apiauth.browser_login(ctx, BASE)
    pp = ctx.new_page(); pp.on('pageerror', lambda e: errors.append(str(e)))
    pp.goto(f'{BASE}/panel/ventas/pedidos-web', wait_until='networkidle'); pp.wait_for_timeout(1500)
    o1 = pub('/public/cheese-orders', {'customerName': 'Marta Ríos', 'phone': '8661231234', 'deliveryType': 'pickup', 'items': [{'sku': 'QSO-PAN', 'quantity': 2}]})
    pp.wait_for_timeout(2500)
    check('Nuevo pedido de la página' in pp.locator('.live-notice').inner_text() and o1['folio'] in pp.locator('.live-notice').inner_text(), 'Panel: aviso en vivo del pedido nuevo')
    check(pp.locator('.web-order', has_text=o1['folio']).count() == 1 and 'se actualizó sola' in pp.locator('main').inner_text(), 'Panel: la bandeja se actualizó sin recargar')
    pp.screenshot(path=f'{OUT}/rt_panel.png')

    # Cliente: su navegador recuerda el pedido; el rancho confirma y le llega sin recargar
    cli = b.new_context(viewport={'width': 390, 'height': 844}, ignore_https_errors=True)
    cli.add_init_script(f"localStorage.setItem('rsc-mis-pedidos', JSON.stringify([{{folio: '{o1['folio']}', phone: '8661231234'}}]))")
    pg = cli.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(BASE + '/', wait_until='networkidle'); pg.wait_for_timeout(1500)
    check('Recibido' in pg.locator('.lp-notice').inner_text(), 'Cliente: ve su pedido recibido')
    card = pp.locator('.web-order', has_text=o1['folio'])
    card.get_by_role('button', name='Confirmar y apartar').click(); pp.wait_for_timeout(300)
    pp.locator('dialog[open]').get_by_role('button', name='Confirmar').click(); pp.wait_for_timeout(2500)
    check('Confirmado' in pg.locator('.lp-notice').inner_text(), 'Cliente: la confirmación llegó en vivo')
    pg.screenshot(path=f'{OUT}/rt_cliente.png')

    # Otra pestaña del panel (otro vendedor) ve el cambio
    pp2 = ctx.new_page(); pp2.goto(f'{BASE}/panel/ventas', wait_until='networkidle'); pp2.wait_for_timeout(1200)
    o2 = pub('/public/cheese-orders', {'customerName': 'Luis Peña', 'phone': '8669998888', 'deliveryType': 'pickup', 'items': [{'sku': 'QSO-PAN', 'quantity': 1}]})
    pp2.wait_for_timeout(2500)
    check('1 pedido de la página por confirmar' in pp2.locator('main').inner_text(), 'Ventas: el aviso de pedidos por confirmar se actualizó solo')

    # Bitácora
    pp.goto(f'{BASE}/panel/usuarios/bitacora', wait_until='networkidle'); pp.wait_for_timeout(800)
    txt = pp.locator('main').inner_text()
    check('Pedidos de la página' in txt and 'Alta' in txt and 'Cambio' in txt, 'Bitácora: altas y cambios')
    pp.get_by_label('Tabla').select_option('web_orders'); pp.get_by_label('Acción').select_option('update'); pp.get_by_role('button', name='Buscar').click(); pp.wait_for_timeout(800)
    txt = pp.locator('main').inner_text()
    check('Estado' in txt and 'Confirmado' in txt and 'Dueño' in txt, 'Bitácora: el cambio de estado, en español, con quién lo hizo')
    check('Entró al sistema' not in txt, 'Bitácora: las entradas al sistema se ocultan por omisión')
    pp.screenshot(path=f'{OUT}/rt_bitacora.png', full_page=True)
    check(not errors, f'Sin errores de página {errors[:3]}')
    b.close()
print('\nFALLAS:', fails); sys.exit(1 if fails else 0)
