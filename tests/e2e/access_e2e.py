import config
import apiauth
import re, sys, json, datetime, urllib.request
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; BASE = config.BASE; API = apiauth.API
today = datetime.date.today(); ago = lambda n: (today - datetime.timedelta(days=n))
fails = 0
def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg); fails += 0 if cond else 1
def api(path, body=None, method=None):
    req = urllib.request.Request(API + path, method=method or ('POST' if body is not None else 'GET'), data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read() or 'null')

br = api('/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
goat = api('/herd/animals', {'visualTag': 'CAB-1', 'speciesId': 2, 'breedId': br['id'], 'sex': 'F', 'birthDate': '2021-01-01'})['id']
api('/reproduction/births', {'damId': goat, 'birthDate': '2024-03-01', 'stillbornCount': 1})
day = api('/milking/days', {'collectionDate': ago(1).isoformat(), 'totalLiters': 20, 'goatIds': [goat]})
visit = api('/animal-health/visits', {'visitDate': ago(1).isoformat(), 'vetName': 'Dr. Luna', 'serviceFee': 500, 'medicationCost': 200})
apiauth.create_user('quesero', ['cheesemaker'], 'Quesero Uno'); apiauth.create_user('vendedor', ['cheese_seller'], 'Vendedora Uno')

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    main = lambda: pg.locator('main').inner_text()
    side = lambda: pg.locator('aside').inner_text()
    def sign_in(user, password):
        pg.get_by_label('Usuario').fill(user); pg.get_by_label('Contraseña').fill(password); pg.get_by_role('button', name='Entrar').click(); pg.wait_for_timeout(700)
    def sign_out():
        pg.get_by_role('button', name='Cerrar sesión').click(); pg.wait_for_url(re.compile('/entrar')); pg.wait_for_timeout(200)

    pg.goto(f'{BASE}/', wait_until='networkidle'); check('Rancho San Carlos' in pg.locator('body').inner_text() and '/entrar' not in pg.url, 'El sitio público sigue abierto')
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle'); pg.wait_for_timeout(300)
    check(re.search(r'/entrar\?redirect=%2Fpanel%2Fhato|/entrar\?redirect=/panel/hato', pg.url) is not None and pg.get_by_role('heading', name='Entrar al panel').is_visible(), f'Sin sesión, el panel manda a entrar: {pg.url}')
    sign_in('dueno', 'incorrecta99')
    check(pg.get_by_text('Usuario o contraseña incorrectos.').is_visible() and pg.get_by_label('Contraseña').input_value() == '', 'Contraseña incorrecta: mensaje y campo limpio')
    pg.screenshot(path=f'{OUT}/login.png')
    sign_in('dueno', apiauth.PASSWORD); pg.wait_for_url(re.compile('/panel/hato')); pg.wait_for_timeout(400)
    check('/panel/hato' in pg.url and 'Dueño' in side() and 'Usuarios' in side(), 'El dueño entra y vuelve a donde iba; ve Usuarios')
    # Usuarios
    pg.get_by_role('link', name='Usuarios').click(); pg.wait_for_url(re.compile('/usuarios')); pg.wait_for_timeout(400)
    check(pg.locator('table tbody tr').count() == 3 and '· tú' in main(), 'Lista de cuentas')
    pg.get_by_role('button', name='Nuevo usuario').click(); pg.get_by_label('Nombre completo *').fill('Pedro Ramos'); pg.get_by_label('Usuario *').fill('pedro.ramos'); pg.get_by_label('Contraseña temporal *').fill('Temporal456')
    pg.get_by_role('button', name='Crear usuario').click(); pg.wait_for_timeout(300)
    check(pg.get_by_text('Elige al menos un rol.').is_visible(), 'Pide al menos un rol')
    dialog = pg.get_by_role('dialog')
    check('Ganadería' in dialog.inner_text() and 'Quesería' in dialog.inner_text() and 'Supervisor de ordeña' in dialog.inner_text(), 'Roles agrupados por negocio')
    pg.screenshot(path=f'{OUT}/user-dialog.png')
    dialog.locator('label.us-role', has_text='Vaquero').locator('input').check(); pg.get_by_role('button', name='Crear usuario').click(); pg.wait_for_timeout(600)
    check(pg.get_by_text('Cuenta pedro.ramos creada').is_visible() and 'Contraseña temporal' in pg.locator('table tbody tr', has_text='Pedro Ramos').inner_text(), 'Vaquero creado con contraseña temporal')
    pg.screenshot(path=f'{OUT}/users.png', full_page=True)
    sign_out(); check('/entrar' in pg.url, 'Cerrar sesión regresa a entrar')
    pg.goto(f'{BASE}/panel/usuarios', wait_until='networkidle'); check('/entrar' in pg.url, 'Tras salir, el panel vuelve a pedir entrar')
    # Vaquero con contraseña temporal
    sign_in('pedro.ramos', 'Temporal456'); pg.wait_for_timeout(300)
    check('/panel/cuenta' in pg.url and pg.get_by_text('Cambia tu contraseña temporal').is_visible(), 'Contraseña temporal: va directo a cambiarla')
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle'); check('/panel/cuenta' in pg.url, 'No puede usar el panel hasta cambiarla')
    pg.get_by_label('Contraseña actual *').fill('Temporal456'); pg.get_by_label('Contraseña nueva *', exact=True).fill('Vaquero2026'); pg.get_by_label('Repite la contraseña nueva *').fill('Otra12345')
    pg.get_by_role('button', name='Cambiar contraseña').click(); pg.wait_for_timeout(200)
    check(pg.get_by_text('no coincide').is_visible(), 'Avisa si la repetición no coincide')
    pg.get_by_label('Repite la contraseña nueva *').fill('Vaquero2026'); pg.get_by_role('button', name='Cambiar contraseña').click(); pg.wait_for_url(re.compile(r'/panel$')); pg.wait_for_timeout(400)
    t = main(); s = side();
    check(all(x.lower() in t.lower() for x in ['Registrar parto', 'Sanidad', 'Animales', 'Hato y retiros']) and 'Registrar tanda' not in t and 'Nueva venta' not in t
          and 'cremería' not in t.lower() and 'ventas pendientes' not in t.lower() and 'Pedro Ramos · Vaquero' in t, 'Portada del vaquero: solo sus datos y accesos')
    check('Quesería' not in s and 'Ventas' not in s and 'Usuarios' not in s and 'Hato' in s and 'Vaquero' in s, 'Menú del vaquero sin quesería, ventas ni usuarios')
    pg.screenshot(path=f'{OUT}/cowboy-home.png', full_page=True)
    pg.goto(f'{BASE}/panel/queseria', wait_until='networkidle'); pg.wait_for_timeout(300)
    check(re.search(r'/panel\?sin-permiso', pg.url) is not None and pg.get_by_text('Tu rol no incluye esa sección').is_visible(), 'Abrir quesería sin permiso regresa a la portada con aviso')
    pg.goto(f'{BASE}/panel/sanidad/visitas', wait_until='networkidle'); pg.wait_for_timeout(400)
    t = main(); check(pg.get_by_label('Honorarios ($)').count() == 0 and 'Pagado al veterinario' not in t and '$' not in t and 'Dr. Luna' in t, 'Vaquero: visitas sin honorarios ni pagos')
    pg.goto(f"{BASE}/panel/sanidad/visitas/{visit['id']}", wait_until='networkidle'); pg.wait_for_timeout(400)
    check(pg.get_by_label('Honorarios ($)').count() == 0 and 'Datos de la visita' in main() and pg.get_by_role('button', name='Guardar cambios').is_visible(), 'Vaquero: detalle de visita sin importes, pero editable')
    pg.goto(f'{BASE}/panel/matanza/nueva', wait_until='networkidle'); pg.wait_for_timeout(400)
    check(pg.get_by_label('Pago total (MXN)').count() == 0 and pg.get_by_label('Rastro o matancero *').is_visible(), 'Vaquero: matanza sin pago al rastro')
    pg.goto(f"{BASE}/panel/ordena/{day['id']}", wait_until='networkidle'); pg.wait_for_timeout(400)
    check(pg.get_by_role('button', name='Eliminar').count() == 0 and pg.get_by_role('button', name='Guardar cambios').is_visible() and pg.get_by_text('Hacer tanda').count() == 0, 'Vaquero: corrige la ordeña pero no la elimina')
    # Cuenta desactivada a media sesión
    apiauth.owner(); users = api('/users'); pedro = next(u for u in users if u['username'] == 'pedro.ramos')
    api(f"/users/{pedro['id']}", {'fullName': 'Pedro Ramos', 'roleCodes': ['cowboy'], 'active': False}, 'PUT')
    pg.locator('summary', has_text='Hato').first.click(); pg.get_by_role('link', name='Animales').click(); pg.wait_for_url(re.compile('/entrar')); pg.wait_for_timeout(300)
    check(pg.get_by_text('Tu sesión terminó').is_visible(), 'Cuenta desactivada: la sesión termina y lo explica')
    sign_in('pedro.ramos', 'Vaquero2026'); check(pg.get_by_text('Usuario o contraseña incorrectos.').is_visible(), 'La cuenta desactivada ya no entra')
    # Quesero
    sign_in('quesero', 'Trabajo2026x'); pg.wait_for_url(re.compile(r'/panel')); pg.wait_for_timeout(400)
    s = side(); check('Quesería' in s and 'Hato' not in s and 'Ventas' not in s and 'Comprar asadero' not in s, 'Menú del quesero: solo quesería, sin compras')
    pg.goto(f'{BASE}/panel/queseria', wait_until='networkidle'); pg.wait_for_timeout(400)
    check(pg.get_by_role('link', name='Registrar tanda').first.is_visible() and pg.get_by_role('link', name='Comprar asadero').count() == 0, 'Quesero: registra tandas, no compra asadero')
    pg.goto(f'{BASE}/panel/queseria/compras/nueva', wait_until='networkidle'); check('sin-permiso' in pg.url, 'Quesero: compras de asadero cerradas')
    pg.goto(f'{BASE}/panel/queseria/historial', wait_until='networkidle'); pg.wait_for_timeout(300); check('Compras de asadero' not in main() and 'Tandas' in main(), 'Quesero: historial sin compras')
    sign_out()
    # Vendedor de queso
    sign_in('vendedor', 'Trabajo2026x'); pg.wait_for_url(re.compile(r'/panel')); pg.wait_for_timeout(300)
    pg.goto(f'{BASE}/panel/ventas', wait_until='networkidle'); pg.wait_for_timeout(400)
    check('Vendido en el mes' not in main() and pg.get_by_role('link', name='Nueva venta').first.is_visible(), 'Vendedor: pedidos sin el resumen en dinero')
    pg.goto(f'{BASE}/panel/ventas/nueva', wait_until='networkidle'); pg.wait_for_timeout(500)
    check(pg.get_by_role('button', name='Agregar queso').is_visible() and pg.get_by_role('button', name='Agregar ganado en pie').count() == 0 and pg.get_by_role('button', name='Agregar canal').count() == 0, 'Vendedor de queso: solo puede agregar queso')
    pg.screenshot(path=f'{OUT}/seller-sale.png', full_page=True)
    sign_out()
    # Responsive y oscuro
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page()
        p2.goto(BASE + '/entrar', wait_until='networkidle'); ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
        check(ov == 0, f'{name} /entrar: sin desbordamiento ({ov}px)'); p2.screenshot(path=f'{OUT}/{name}-entrar.png', full_page=True)
        apiauth.browser_login(c2, BASE)
        for u in ['/panel', '/panel/usuarios', '/panel/cuenta']:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(200)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    bad = [e for e in errors if not re.search(r'status of (401|403)', e)]
    check(not bad, f'Sin errores de consola salvo 401/403 esperados: {bad[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
