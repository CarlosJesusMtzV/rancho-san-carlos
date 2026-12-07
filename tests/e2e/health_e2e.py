import config
import apiauth
import re, sys, json, datetime, urllib.request
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; BASE = config.BASE
today = datetime.date.today(); dmy = lambda d: d.strftime('%d/%m/%Y')
fails = 0
def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg); fails += 0 if cond else 1
def proxy(route):
    route.fulfill(response=route.fetch(url=route.request.url.replace(BASE + '/api', config.API)))
def pick(locator, text):
    # Elige la opción cuyo texto contiene `text` (select_option no acepta regex).
    label = next(o for o in locator.locator('option').all_inner_texts() if text in o)
    locator.select_option(label=label)
def api(path): return json.loads(urllib.request.urlopen(config.API + path).read())

with sync_playwright() as p:
    b = p.chromium.launch(**config.CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1366, 'height': 900}, ignore_https_errors=True)
    pg = ctx.new_page(); errors = []
    pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('PAGEERROR ' + str(e)))
    apiauth.browser_login(ctx, BASE)

    # 1. Medicamentos
    pg.goto(f'{BASE}/panel/sanidad/medicamentos', wait_until='networkidle')
    def add_med(type_label, name, milk, meat):
        pg.get_by_label('Tipo *').select_option(label=type_label); pg.get_by_label('Nombre comercial *').fill(name)
        pg.get_by_label('Retiro de leche (días)').fill(milk); pg.get_by_label('Retiro de carne (días)').fill(meat)
        pg.get_by_role('button', name='Agregar medicamento').click(); pg.wait_for_timeout(400)
    add_med('Medicamento', 'Oxitetraciclina', '4', '28'); add_med('Desparasitante', 'Ivermectina 1%', '2', '35'); add_med('Vacuna', 'Bacterina triple', '0', '0')
    add_med('Medicamento', 'oxitetraciclina', '1', '1')
    check(pg.get_by_text('Ya existe un insumo llamado').is_visible(), 'Medicamento repetido muestra 409')
    pg.get_by_role('button', name='Editar Ivermectina 1%').click(); pg.get_by_label('Retiro de carne (días)').fill('30'); pg.get_by_role('button', name='Guardar cambios').click(); pg.wait_for_timeout(400)
    check('30 días' in pg.locator('table').first.inner_text() and len(api('/animal-health/catalog')['medications']) == 3, 'Editar retiro de Ivermectina a 30')
    pg.screenshot(path=f'{OUT}/meds.png', full_page=True)

    # 2. Visita
    pg.goto(f'{BASE}/panel/sanidad/visitas/nueva', wait_until='networkidle')
    pg.get_by_label('Solo registrar la visita').check()
    opts = pg.get_by_label('Veterinario *').locator('option').all_inner_texts()
    check('MVZ Jorge Salinas' in opts and 'MVZ Laura Treviño' in opts and 'MVZ Ricardo Garza' in opts and opts[-1].startswith('Otro'), 'Lista de veterinarios con «Otro»')
    pg.get_by_label('Veterinario *').select_option(label='MVZ Laura Treviño'); pg.wait_for_timeout(100)
    check(pg.get_by_text('Tel. 866 120 5060').is_visible(), 'Muestra el teléfono del elegido')
    pg.get_by_label('Veterinario *').select_option('other'); pg.get_by_label('Nombre del veterinario *').fill('MVZ Juan Pérez'); pg.get_by_label('Honorarios ($)').fill('500'); pg.get_by_label('Medicamentos ($)').fill('320.50')
    check('$820.50' in pg.locator('form').inner_text(), 'Total de la visita al capturar')
    pg.get_by_role('button', name='Registrar visita', exact=True).click(); pg.wait_for_url(re.compile(r'/visitas/\d+$')); pg.wait_for_timeout(300)
    check(pg.get_by_text('Visita registrada').is_visible(), 'Visita creada abre su detalle con aviso')
    check(pg.get_by_label('Veterinario *').locator('option:checked').inner_text() == 'MVZ Juan Pérez', 'El «Otro» quedó en la lista y elegido en la visita')

    # Catálogo de veterinarios
    vurl = pg.url
    pg.goto(f'{BASE}/panel/sanidad/veterinarios', wait_until='networkidle')
    pg.get_by_label('Nombre *').fill('MVZ Ramón Ochoa'); pg.get_by_label('Teléfono').fill('866 555 0000'); pg.get_by_role('button', name='Agregar a la lista').click(); pg.wait_for_timeout(500)
    check('MVZ Ramón Ochoa' in pg.locator('table').inner_text(), 'Veterinario agregado a la lista')
    pg.locator('tr', has_text='MVZ Ricardo Garza').get_by_role('button', name='Dar de baja').click(); pg.wait_for_timeout(500)
    check('De baja' in pg.locator('tr', has_text='MVZ Ricardo Garza').inner_text(), 'Dar de baja')
    pg.screenshot(path=f'{OUT}/veterinarios.png', full_page=True)
    pg.goto(f'{BASE}/panel/sanidad/visitas/nueva', wait_until='networkidle')
    opts = pg.get_by_label('Veterinario *').locator('option').all_inner_texts()
    check('MVZ Ricardo Garza' not in opts and 'MVZ Ramón Ochoa' in opts, 'El de baja ya no sale al registrar visita')
    pg.goto(vurl, wait_until='networkidle'); pg.wait_for_timeout(300)

    # 3. Evento de lote desde la visita
    pg.get_by_role('link', name='Registrar evento en esta visita').first.click(); pg.wait_for_url(re.compile(r'eventos/nuevo\?visita=')); pg.wait_for_timeout(400)
    check(pg.get_by_label('Fecha *').is_disabled() and pg.get_by_label('Fecha *').input_value() == today.isoformat(), 'Con visita la fecha queda fija')
    pg.get_by_label('Toda una situación').check(); pick(pg.get_by_label('Situación *'), 'CAP-ORDENA')
    pg.get_by_label('Tipo *').select_option('illness'); pg.get_by_label('Diagnóstico o motivo').fill('Mastitis')
    pg.get_by_label('Medicamento 1', exact=True).select_option(label='Oxitetraciclina (Medicamento)'); pg.wait_for_timeout(100)
    check(pg.get_by_label('Retiro leche (días)').input_value() == '4' and pg.get_by_label('Retiro carne (días)').input_value() == '28', 'Elegir medicamento llena retiros sugeridos')
    pg.get_by_label('Dosis').fill('5 ml IM'); pg.get_by_label('Retiro carne (días)').fill('30')
    pg.get_by_role('button', name=re.compile('^Registrar')).last.click(); pg.wait_for_url(re.compile(r'/visitas/\d+$')); pg.wait_for_timeout(400)
    txt = pg.locator('table').inner_text()
    check('SC-CAB-001' in txt and dmy(today + datetime.timedelta(days=4)) in txt and dmy(today + datetime.timedelta(days=30)) in txt, 'Evento en la visita con retiros (carne cambiada a 30)')
    check(pg.get_by_text('1 evento registrado').is_visible(), 'Aviso de eventos registrados')
    pg.screenshot(path=f'{OUT}/visit.png', full_page=True)

    # 4. Vacunación sin medicamento
    pg.goto(f'{BASE}/panel/sanidad/eventos/nuevo', wait_until='networkidle')
    pg.get_by_role('checkbox', name=re.compile('SC-BEC-214')).check(); pg.get_by_label('Tipo *').select_option('vaccination')
    pg.get_by_role('button', name=re.compile('^Registrar')).last.click(); pg.wait_for_timeout(200)
    check(pg.get_by_text('necesita al menos un medicamento').is_visible() and api('/animal-health/events?type=vaccination')['total'] == 0, 'Vacunación sin medicamento no se envía')

    # 5. Resumen
    pg.goto(f'{BASE}/panel/sanidad', wait_until='networkidle')
    row = pg.locator('table').first.locator('tr', has_text='SC-CAB-001').inner_text()
    check(dmy(today + datetime.timedelta(days=4)) in row, 'Resumen: cabra con retiro de leche')

    # 6. Desde la ficha de Hato
    calf = next(a for a in api('/herd/animals')['items'] if a['visualTag'] == 'SC-BEC-214')
    pg.goto(f"{BASE}/panel/hato/{calf['id']}", wait_until='networkidle'); pg.get_by_role('link', name='Evento sanitario').click(); pg.wait_for_url(re.compile(r'animal=')); pg.wait_for_timeout(400)
    check(pg.get_by_role('checkbox', name=re.compile('SC-BEC-214')).is_checked(), 'Desde la ficha el animal viene seleccionado')
    pg.get_by_label('Tipo *').select_option('deworming'); pg.get_by_label('Medicamento 1', exact=True).select_option(label='Ivermectina 1% (Desparasitante)'); pg.get_by_label('Dosis').fill('1 ml/50 kg')
    pg.get_by_role('button', name=re.compile('^Registrar')).last.click(); pg.wait_for_url(re.compile(r'historial')); pg.wait_for_timeout(500)
    hist = pg.locator('table').inner_text()
    check(f"animal={calf['id']}" in pg.url and 'Desparasitación' in hist and 'No aplica' in hist and 'Familia' in hist, 'Historial del becerro: sin visita, leche No aplica')
    pg.screenshot(path=f'{OUT}/history.png', full_page=True)

    # 7. Eliminar el evento de la cabra
    pg.goto(f'{BASE}/panel/sanidad/historial', wait_until='networkidle')
    pg.get_by_role('button', name=re.compile('Eliminar enfermedad de SC-CAB-001')).click(); pg.wait_for_timeout(200)
    check(pg.locator('dialog[open]').is_visible(), 'Eliminar pide confirmación')
    pg.get_by_role('button', name='Eliminar evento').click(); pg.wait_for_timeout(500)
    pg.goto(f'{BASE}/panel/sanidad', wait_until='networkidle')
    check('SC-CAB-001' not in pg.locator('main').inner_text().split('Últimas visitas')[0], 'Sin el evento la cabra sale de retiros')

    # 8. Sin laboratorio
    check('Laboratorio' not in pg.locator('nav').first.inner_text(), 'El menú ya no tiene Laboratorio')

    # 9. Responsive y oscuro
    visit_id = api('/animal-health/visits')[0]['id']
    urls = ['/panel/sanidad', '/panel/sanidad/eventos/nuevo', '/panel/sanidad/historial', '/panel/sanidad/visitas', f'/panel/sanidad/visitas/{visit_id}', '/panel/sanidad/medicamentos', '/panel/hato', f"/panel/hato/{calf['id']}"]
    for name, w, scheme in [('mob', 375, 'light'), ('dark', 1366, 'dark')]:
        c2 = b.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme, ignore_https_errors=True); p2 = c2.new_page(); apiauth.browser_login(c2, BASE)
        for u in urls:
            p2.goto(BASE + u, wait_until='networkidle'); p2.wait_for_timeout(150)
            ov = p2.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(ov == 0, f'{name} {u}: sin desbordamiento ({ov}px)')
            if u in ('/panel/sanidad/eventos/nuevo', '/panel/sanidad'): p2.screenshot(path=f"{OUT}/{name}-{u.strip('/').replace('/', '_')}.png", full_page=True)
        c2.close()
    bad = [e for e in errors if not re.search(r'status of 409', e)]
    check(not bad, f'Sin errores de consola salvo 409 esperados: {bad[:3]}')
    b.close()
print('FALLAS:', fails)
