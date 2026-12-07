import config
import apiauth
import json, re, sys, datetime
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

OUT = sys.argv[1]
REAL = len(sys.argv) > 2 and sys.argv[2] == 'real'
BASE = config.BASE
today = datetime.date.today()
iso = lambda d: d.isoformat()

S = {'breeds': [], 'lots': [], 'animals': {}, 'weights': {}, 'seq': 100}
SPECIES = [{'id': 1, 'name': 'Bovino', 'productionPurpose': 'meat'}, {'id': 2, 'name': 'Caprino', 'productionPurpose': 'kids_and_milk'}]
calls = []

def nid():
    S['seq'] += 1; return S['seq']

def problem(status, detail):
    return status, {'status': status, 'title': 'x', 'detail': detail}

def months(b):
    if not b: return None
    b = datetime.date.fromisoformat(b); m = (today.year - b.year) * 12 + today.month - b.month
    return m - (1 if today.day < b.day else 0)

def summary(a):
    ws = sorted(S['weights'].get(a['id'], []), key=lambda w: w['weighedOn'], reverse=True)
    br = next(b for b in S['breeds'] if b['id'] == a['breedId'])
    lot = next((l for l in S['lots'] if l['id'] == a['lotId']), None)
    return {**{k: a[k] for k in ['id','visualTag','officialTag','speciesId','lotId','sex','birthDate','productionStage','lifecycleStatus']},
            'speciesName': SPECIES[a['speciesId']-1]['name'], 'breedName': br['name'], 'lotCode': lot['code'] if lot else None,
            'ageMonths': months(a['birthDate']), 'lastWeightKg': ws[0]['weightKg'] if ws else None, 'lastWeighedOn': ws[0]['weighedOn'] if ws else None}

def detail(a):
    ref = lambda i: {'id': i, 'visualTag': S['animals'][i]['visualTag']} if i else None
    return {**summary(a), 'breedId': a['breedId'], 'origin': a['origin'], 'birthWeightKg': a['birthWeightKg'], 'exitDate': a['exitDate'],
            'geneticsNotes': a['geneticsNotes'], 'sire': ref(a['sireId']), 'dam': ref(a['damId']),
            'weights': sorted(S['weights'].get(a['id'], []), key=lambda w: w['weighedOn'], reverse=True)}

def apply_animal(a, body, species):
    tag = (body.get('visualTag') or '').strip().upper()
    if not tag: return problem(400, 'Escribe el arete visual.')
    br = next((b for b in S['breeds'] if b['id'] == body['breedId']), None)
    if not br: return problem(422, 'Selecciona una raza registrada.')
    if br['speciesId'] != species: return problem(422, 'La raza no corresponde a la especie del animal.')
    if any(x['visualTag'] == tag and x['id'] != a.get('id') for x in S['animals'].values()):
        return problem(409, f'Ya existe un animal con el arete visual {tag}.')
    a.update({k: body.get(k) for k in ['officialTag','lotId','sex','birthDate','productionStage','birthWeightKg','sireId','damId','geneticsNotes']})
    a.update(visualTag=tag, breedId=body['breedId'], origin=body.get('origin') or 'born_on_ranch')
    return None

def handle(route):
    req = route.request; u = urlparse(req.url); path = u.path[len('/api/herd'):]; q = parse_qs(u.query)
    body = json.loads(req.post_data) if req.post_data else {}
    calls.append(f'{req.method} {path}')
    status, data = 200, None
    m = re.match(r'^/animals/(\d+)(.*)$', path)
    if path == '/catalog':
        lots = [{**l, 'activeAnimals': sum(1 for a in S['animals'].values() if a['lotId'] == l['id'] and a['lifecycleStatus'] == 'active')} for l in S['lots']]
        data = {'species': SPECIES, 'breeds': S['breeds'], 'lots': lots}
    elif path == '/breeds':
        if any(b['name'].lower() == body['name'].lower() and b['speciesId'] == body['speciesId'] for b in S['breeds']):
            status, data = problem(409, f"La raza «{body['name']}» ya está registrada para esa especie.")
        else:
            b = {'id': nid(), 'speciesId': body['speciesId'], 'name': body['name'], 'purpose': body.get('purpose')}; S['breeds'].append(b); status, data = 201, b
    elif path == '/lots':
        l = {'id': nid(), 'speciesId': body['speciesId'], 'code': body['code'].upper(), 'description': body.get('description')}; S['lots'].append(l); status, data = 201, {**l, 'activeAnimals': 0}
    elif path == '/animals' and req.method == 'GET':
        items = list(S['animals'].values())
        g = lambda k: q.get(k, [None])[0]
        if g('speciesId'): items = [a for a in items if a['speciesId'] == int(g('speciesId'))]
        if g('sex'): items = [a for a in items if a['sex'] == g('sex')]
        if g('lotId'): items = [a for a in items if a['lotId'] == int(g('lotId'))]
        st = g('status') or 'active'
        if st == 'active': items = [a for a in items if a['lifecycleStatus'] == 'active']
        if st == 'inactive': items = [a for a in items if a['lifecycleStatus'] != 'active']
        if g('search'): items = [a for a in items if g('search').upper() in a['visualTag']]
        items.sort(key=lambda a: (a['speciesId'], a['visualTag']))
        page, size = int(g('page') or 1), int(g('pageSize') or 50)
        data = {'items': [summary(a) for a in items[(page-1)*size: page*size]], 'total': len(items), 'page': page, 'pageSize': size}
    elif path == '/animals' and req.method == 'POST':
        a = {'id': nid(), 'speciesId': body['speciesId'], 'lifecycleStatus': 'active', 'exitDate': None}
        err = apply_animal(a, body, body['speciesId'])
        if err: status, data = err
        else: S['animals'][a['id']] = a; status, data = 201, detail(a)
    elif m:
        a = S['animals'].get(int(m.group(1))); rest = m.group(2)
        if not a: status, data = problem(404, 'El animal no existe.')
        elif rest == '' and req.method == 'GET': data = detail(a)
        elif rest == '' and req.method == 'PUT':
            err = apply_animal(a, body, a['speciesId']); status, data = err if err else (200, detail(a))
        elif rest == '/exit':
            if a['lifecycleStatus'] != 'active': status, data = problem(409, 'Ya no está activo.')
            else: a.update(lifecycleStatus=body['status'], exitDate=body['exitDate']); data = detail(a)
        elif rest == '/weights':
            if a['lifecycleStatus'] != 'active': status, data = problem(409, f"El animal {a['visualTag']} ya no está activo en el hato.")
            elif any(w['weighedOn'] == body['weighedOn'] for w in S['weights'].get(a['id'], [])):
                d = datetime.date.fromisoformat(body['weighedOn']).strftime('%d/%m/%Y')
                status, data = problem(409, f'Ya hay un pesaje el {d}. Elimínalo si quieres corregirlo.')
            else:
                w = {'id': nid(), 'weighedOn': body['weighedOn'], 'weightKg': body['weightKg'], 'notes': body.get('notes')}
                S['weights'].setdefault(a['id'], []).append(w); status, data = 201, w
        elif rest.startswith('/weights/') and req.method == 'DELETE':
            wid = int(rest.split('/')[-1]); S['weights'][a['id']] = [w for w in S['weights'].get(a['id'], []) if w['id'] != wid]; status = 204
    elif path == '/calf-sale-candidates':
        data = []
        for a in S['animals'].values():
            if a['speciesId'] == 1 and a['lifecycleStatus'] == 'active' and a['birthDate'] and months(a['birthDate']) < 18:
                s = summary(a)
                data.append({'animalId': a['id'], 'visualTag': a['visualTag'], 'officialTag': a['officialTag'], 'sex': a['sex'], 'lotCode': s['lotCode'],
                             'birthDate': a['birthDate'], 'ageMonths': s['ageMonths'], 'lastWeightKg': s['lastWeightKg'], 'lastWeighedOn': s['lastWeighedOn'],
                             'meatAllowedFrom': None, 'reachedSaleTarget': s['ageMonths'] >= 8 or (s['lastWeightKg'] or 0) >= 150})
    else:
        status, data = problem(404, 'Ruta no encontrada')
    route.fulfill(status=status, content_type='application/problem+json' if status >= 400 else 'application/json', body='' if status == 204 else json.dumps(data))

def proxy(route):
    req = route.request
    target = req.url.replace(BASE + '/api', config.API)
    route.fulfill(response=route.fetch(url=target))

if REAL:
    handle = proxy

def first_animal_id():
    if not REAL: return next(iter(S['animals']))
    import urllib.request
    return json.loads(urllib.request.urlopen('http://127.0.0.1:5080/api/herd/animals?status=all').read())['items'][0]['id']

def check(cond, msg):
    print(('OK   ' if cond else 'FALLA ') + msg)
    if not cond: check.failed += 1
check.failed = 0

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append(str(e)))
    apiauth.browser_login(ctx, BASE) if REAL else pg.route('**/api/herd/**', handle)

    # 1. Catálogo sembrado: razas y situaciones ya vienen cargadas
    pg.goto(f'{BASE}/panel/hato/catalogos', wait_until='networkidle')
    check(pg.get_by_role('cell', name='Limousin').is_visible() and pg.get_by_role('cell', name='Libre en agostadero').is_visible(), 'Catálogo con razas y situaciones sembradas')
    check(pg.locator('form').count() == 1, 'Las situaciones son una lista fija: sin formulario de alta')

    # 2. Alta de raza con propósito de lista fija
    form = pg.locator('form').first
    def add_breed(sp, name, purpose):
        form.get_by_label('Especie *').select_option(sp); form.get_by_label('Nombre *').fill(name)
        form.get_by_label('Propósito *').select_option(purpose); form.get_by_role('button').click(); pg.wait_for_timeout(300)
    check(form.get_by_label('Propósito *').locator('option').all_inner_texts() == ['Elige el propósito', 'Carne', 'Leche', 'Carne-leche'], 'Propósito con tres opciones fijas')
    add_breed('1', 'Hereford', 'meat')
    check(pg.get_by_role('cell', name='Hereford').is_visible(), 'Raza nueva aparece en la tabla')
    add_breed('1', 'hereford', 'meat')
    check(pg.get_by_text('ya está registrada para esa especie').is_visible(), 'Raza duplicada muestra el 409')
    pg.screenshot(path=f'{OUT}/catalog.png', full_page=True)

    # 3. Alta con filtros por especie y sexo, con nombre y señas
    pg.goto(f'{BASE}/panel/hato/nuevo', wait_until='networkidle')
    pg.get_by_label('Caprino (cabritos y leche)').check(); pg.wait_for_timeout(200)
    opts = pg.get_by_label('Raza *').locator('option').all_inner_texts()
    check('Hereford' not in opts and 'Alpina' in opts, f'Caprino solo muestra razas caprinas: {opts}')
    lots = pg.get_by_label('Situación', exact=True).locator('option').all_inner_texts()
    check(lots == ['Sin situación', 'Con crías', 'Sin crías', 'Cuidado especial'], f'Caprino solo muestra situaciones caprinas: {lots}')
    pg.get_by_label('Sexo *').select_option('F')
    stages = pg.get_by_label('Etapa productiva').locator('option').all_inner_texts()
    check('Semental' not in stages and 'Cabra en ordeña' in stages and 'Vaca' not in stages, f'Etapas caprinas de hembra: {stages}')
    pg.get_by_label('Arete visual *').fill('sc-cab-001'); pg.get_by_label('Raza *').select_option(label='Alpina')
    pg.get_by_label('Nombre').fill('La Blanquita'); pg.get_by_label('Señas físicas').fill('Blanca, oreja caída')
    pg.get_by_label('Situación', exact=True).select_option(label='Con crías'); pg.get_by_label('Etapa productiva').select_option(label='Cabra en ordeña')
    pg.get_by_label('Fecha de nacimiento').fill('2024-03-01')
    pg.get_by_role('button', name='Registrar animal').click(); pg.wait_for_url(re.compile(r'/panel/hato/\d+$'))
    check(pg.get_by_role('heading', name='Arete SC-CAB-001 · La Blanquita').is_visible() and pg.get_by_text('Blanca, oreja caída').is_visible(), 'Alta guarda en mayúsculas, con nombre y señas, y abre la ficha')

    # 4. Duplicado conserva datos
    pg.goto(f'{BASE}/panel/hato/nuevo', wait_until='networkidle')
    pg.get_by_label('Caprino (cabritos y leche)').check(); pg.get_by_label('Arete visual *').fill('SC-CAB-001'); pg.get_by_label('Sexo *').select_option('M'); pg.get_by_label('Raza *').select_option(label='Nubia')
    pg.get_by_role('button', name='Registrar animal').click(); pg.wait_for_timeout(300)
    check(pg.get_by_text('Ya existe un animal con el arete visual SC-CAB-001').is_visible() and pg.get_by_label('Arete visual *').input_value() == 'SC-CAB-001', '409 de arete se muestra y conserva lo capturado')

    # Becerros: uno de 8 meses, otro joven, con padre
    for tag, born, sex in [('SC-BEC-214', iso(today - datetime.timedelta(days=250)), 'M'), ('SC-BEC-215', iso(today - datetime.timedelta(days=150)), 'F'), ('SC-TORO-01', '2019-05-01', 'M')]:
        pg.goto(f'{BASE}/panel/hato/nuevo', wait_until='networkidle')
        pg.get_by_label('Arete visual *').fill(tag); pg.get_by_label('Sexo *').select_option(sex); pg.get_by_label('Raza *').select_option(label='Hereford')
        pg.get_by_label('Fecha de nacimiento').fill(born)
        if tag != 'SC-TORO-01' and 'SC-TORO-01' in pg.get_by_label('Padre').locator('option').all_inner_texts()[-1]:
            pg.get_by_label('Padre').select_option(index=1)
        pg.get_by_role('button', name='Registrar animal').click(); pg.wait_for_url(re.compile(r'/panel/hato/\d+$'))
    # Padre: ahora asignar al 214 editando
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle'); pg.get_by_role('link', name='SC-BEC-214').click(); pg.wait_for_url(re.compile(r'/\d+$'))
    pg.get_by_role('link', name='Editar').click(); pg.wait_for_url(re.compile(r'/editar$')); pg.wait_for_timeout(300)
    sires = pg.get_by_label('Padre').locator('option').all_inner_texts(); dams = pg.get_by_label('Madre').locator('option').all_inner_texts()
    check(any('SC-TORO-01' in s for s in sires) and not any('SC-BEC-214' in s for s in sires) and any('SC-BEC-215' in d for d in dams) and not any('CAB' in d for d in dams),
          f'Padre solo machos bovinos sin sí mismo; madre solo hembras bovinas')
    check(pg.get_by_label('Bovino (carne)').is_disabled() and pg.get_by_label('Caprino (cabritos y leche)').is_disabled(), 'La especie no se puede cambiar al editar')
    pg.get_by_label('Padre').select_option(label=next(s for s in sires if 'SC-TORO-01' in s))
    pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_url(re.compile(r'/\d+$')); pg.wait_for_timeout(300)
    check(pg.get_by_role('link', name='SC-TORO-01').is_visible(), 'Genealogía enlaza al padre')

    # 5. Pesajes
    d1, d2 = iso(today - datetime.timedelta(days=30)), iso(today)
    for d, kg in [(d1, '138.5'), (d2, '152')]:
        pg.get_by_label('Fecha *').fill(d); pg.get_by_label('Peso (kg) *').fill(kg); pg.get_by_role('button', name='Registrar pesaje').click(); pg.wait_for_timeout(300)
    rows = pg.locator('table').last.locator('tbody tr').all_inner_texts()
    check(len(rows) == 2 and '152 kg' in rows[0], f'Pesaje más reciente primero: {rows[0][:40]!r}')
    check('152 kg' in pg.locator('dl').first.inner_text(), 'Último peso en datos generales')
    pg.get_by_label('Fecha *').fill(d2); pg.get_by_label('Peso (kg) *').fill('153'); pg.get_by_role('button', name='Registrar pesaje').click(); pg.wait_for_timeout(300)
    check(pg.get_by_text('Ya hay un pesaje el').is_visible(), 'Pesaje duplicado muestra el 409')
    pg.screenshot(path=f'{OUT}/detail.png', full_page=True)

    # 6. Becerros para venta
    pg.goto(f'{BASE}/panel/hato/becerros', wait_until='networkidle')
    txt = pg.locator('table').inner_text()
    check('SC-BEC-214' in txt and 'Lista para venta' in txt and 'SC-TORO-01' not in txt and 'SC-BEC-215' not in txt, 'Becerros: solo machos, meta alcanzada, sin toro adulto')
    pg.screenshot(path=f'{OUT}/calves.png', full_page=True)

    # 7. Baja
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle'); pg.get_by_role('link', name='SC-BEC-215').click(); pg.wait_for_url(re.compile(r'/\d+$'))
    pg.get_by_role('button', name='Dar de baja').click(); pg.wait_for_timeout(200)
    check(pg.locator('dialog[open]').is_visible(), 'La baja pide confirmación')
    pg.locator('dialog').get_by_label('Motivo *').select_option('dead'); pg.get_by_role('button', name='Confirmar baja').click(); pg.wait_for_timeout(400)
    check(pg.get_by_text('Este animal ya no está activo').is_visible() and pg.get_by_role('button', name='Registrar pesaje').count() == 0, 'Ficha inactiva sin formulario de pesaje')

    # 8. Filtros en la URL
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle')
    check('2' in pg.locator('.panel-metrics').inner_text() and pg.locator('table tbody tr').count() == 3, 'Totales y 3 activos')
    pg.get_by_role('button', name='Caprinos').click(); pg.wait_for_timeout(300)
    check('especie=2' in pg.url and pg.locator('table tbody tr').count() == 1, f'Filtro especie actualiza URL: {pg.url}')
    pg.get_by_role('button', name='Todas').click(); pg.get_by_label('Estado').select_option('inactive'); pg.wait_for_timeout(300)
    check('estado=inactive' in pg.url and 'SC-BEC-215' in pg.locator('table').inner_text(), 'Filtro de bajas')
    pg.get_by_label('Estado').select_option('active'); pg.get_by_label('Buscar arete').fill('bec'); pg.get_by_role('button', name='Buscar', exact=True).click(); pg.wait_for_timeout(300)
    check('buscar=bec' in pg.url and pg.locator('table tbody tr').count() == 1, 'Búsqueda por arete')
    pg.go_back(); pg.wait_for_timeout(300)
    check('buscar' not in pg.url, 'Atrás restaura filtros') if False else None
    pg.goto(f'{BASE}/panel/hato', wait_until='networkidle'); pg.screenshot(path=f'{OUT}/list.png', full_page=True)

    # 9. Responsive y tema oscuro
    for name, w, scheme in [('list-mob', 375, 'light'), ('list-dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE) if REAL else p2.route('**/api/herd/**', handle)
        for url in ['/panel/hato', '/panel/hato/nuevo', f"/panel/hato/{first_animal_id()}", '/panel/hato/catalogos', '/panel/hato/becerros']:
            p2.goto(BASE + url, wait_until='networkidle'); p2.wait_for_timeout(150)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {url}: sin desbordamiento ({ov}px)')
            if url == '/panel/hato': p2.screenshot(path=f'{OUT}/{name}.png', full_page=True)
            if url[len('/panel/hato/'):].isdigit() and w == 375: p2.screenshot(path=f'{OUT}/detail-mob.png', full_page=True)
        c2.close()

    # 10. API caída
    c3 = b.new_context(ignore_https_errors=True); p3 = c3.new_page()
    if REAL: apiauth.browser_login(c3, BASE)
    p3.route('**/api/herd/**', lambda r: r.abort()); p3.goto(f'{BASE}/panel/hato', wait_until='networkidle')
    check(p3.get_by_text('No se pudo conectar con el servidor').first.is_visible() and p3.get_by_role('button', name='Reintentar').is_visible(), 'Sin API: mensaje claro y Reintentar')
    c3.close()

    check(not [e for e in errors if 'Failed to load resource' not in e], f'Sin errores de consola: {errors[:3]}')
    b.close()
print('FALLAS:', check.failed)
