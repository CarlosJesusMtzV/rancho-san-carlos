import config
import apiauth
import re, sys, json, datetime, urllib.request
from playwright.sync_api import sync_playwright
# Asistencia del ganado bovino en el navegador: pasar lista, faltantes y la ficha del animal.
OUT = sys.argv[1]; BASE = config.BASE; API = config.API
today = datetime.date.today(); ago = lambda n: (today - datetime.timedelta(days=n))
fails = 0
def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg); fails += 0 if cond else 1
def api(path, body=None):
    req = urllib.request.Request(API + path, method='POST' if body is not None else 'GET', data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req).read())

cat = api('/herd/catalog')
lim = next(b['id'] for b in cat['breeds'] if b['name'] == 'Limousin'); saa = next(b['id'] for b in cat['breeds'] if b['name'] == 'Saanen')
ids = {}
for tag, name in [('505366961', 'La Escolar'), ('504766187', 'La Chonguitos'), ('503927750', 'La Chicoteada')]:
    ids[tag] = api('/herd/animals', {'visualTag': tag, 'speciesId': 1, 'breedId': lim, 'sex': 'F', 'birthDate': '2020-06-01', 'name': name})['id']
api('/herd/animals', {'visualTag': 'SA-C01', 'speciesId': 2, 'breedId': saa, 'sex': 'F', 'birthDate': '2021-01-01'})
# Un pase de lista anterior donde La Chicoteada faltó
api('/herd/attendance', {'checkDate': ago(3).isoformat(), 'feed': 'Pollinaza', 'animals': [{'animalId': i, 'present': t != '503927750'} for t, i in ids.items()]})

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)
    main = lambda: pg.locator('main').inner_text()

    pg.goto(f'{BASE}/panel', wait_until='networkidle')
    pg.locator('nav', has_text='Hato').get_by_text('Hato', exact=True).first.click(); pg.wait_for_timeout(200)
    pg.get_by_role('link', name='Asistencia', exact=True).first.click(); pg.wait_for_url(re.compile(r'/panel/hato/asistencia$')); pg.wait_for_timeout(400)
    txt = main()
    check('Faltaron en su último pase de lista' in txt and 'La Chicoteada' in txt and 'Faltó 1 vez' in txt, 'Lista: La Chicoteada faltó la vez pasada')
    check('Pollinaza' in txt, 'Lista: el pase anterior con su alimento')
    pg.screenshot(path=f'{OUT}/asistencia-lista.png', full_page=True)

    pg.get_by_role('link', name='Pasar lista').click(); pg.wait_for_url(re.compile('asistencia/nueva')); pg.wait_for_timeout(500)
    txt = main()
    check('SA-C01' not in txt and '505366961' in txt, 'Pasar lista: solo bovinos')
    check('3 vinieron' in txt.replace('\n', ' ') and 'Faltó la vez pasada' in txt, 'Todos empiezan en «Vino» y avisa quién faltó la vez pasada')
    pg.get_by_label('Alimento que se le echó').fill('4 bultos de pollinaza')
    pg.get_by_role('group', name='503927750: ¿vino?').get_by_role('button', name='Faltó').click()
    pg.get_by_role('group', name='504766187: ¿vino?').get_by_role('button', name='Faltó').click()
    check('2 faltaron' in main().replace('\n', ' '), 'Contador: 2 faltaron')
    pg.get_by_role('button', name='Solo los que faltaron').click(); pg.wait_for_timeout(100)
    check('505366961' not in pg.locator('.at-list').inner_text(), 'Filtro: solo los que faltaron')
    pg.screenshot(path=f'{OUT}/asistencia-pasar-lista.png', full_page=True)
    pg.get_by_role('button', name='Guardar pase de lista').click(); pg.wait_for_url(re.compile(r'asistencia/\d+')); pg.wait_for_timeout(600)
    check('vinieron 1 y faltaron 2' in pg.locator('body').inner_text(), 'Guardado con aviso')
    # Corregir: La Chonguitos sí vino
    pg.get_by_role('group', name='504766187: ¿vino?').get_by_role('button', name='Vino').click()
    pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(600)
    check('2 vinieron' in main().replace('\n', ' '), 'Corrección guardada')

    pg.goto(f'{BASE}/panel/hato/asistencia', wait_until='networkidle'); pg.wait_for_timeout(300)
    txt = main()
    check('Faltó 2 veces seguidas' in txt and 'Chonguitos' not in txt.split('Pases de lista')[0], 'Lista: La Chicoteada lleva 2 faltas seguidas; La Chonguitos ya no')

    pg.goto(f"{BASE}/panel/hato/{ids['503927750']}", wait_until='networkidle'); pg.wait_for_timeout(400)
    check('Vino a 0 de sus últimos 2 pases de lista' in main(), 'Ficha del animal: su asistencia')
    pg.screenshot(path=f'{OUT}/asistencia-ficha.png', full_page=True)

    # Celular
    c2 = b.new_context(viewport={'width': 390, 'height': 844}, ignore_https_errors=True); apiauth.browser_login(c2, BASE); p2 = c2.new_page()
    for u in ['/panel/hato/asistencia', '/panel/hato/asistencia/nueva']:
        p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(300)
        ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
        check(ov == 0, f'celular {u}: sin desbordamiento ({ov}px)')
        p2.screenshot(path=f"{OUT}/celular-{u.strip('/').replace('/', '_')}.png", full_page=True)
    c2.close()
    check(not errors, f'Sin errores de consola: {errors[:3]}')
print('FALLAS:', fails); sys.exit(1 if fails else 0)
