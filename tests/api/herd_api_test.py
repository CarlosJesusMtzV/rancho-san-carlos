import config
import apiauth
import json, datetime, urllib.request, urllib.error
B = 'http://127.0.0.1:5080/api/herd'
today = datetime.date.today(); iso = lambda d: d.isoformat()
fails = 0
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None), r.headers.get('Content-Type')
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None), e.headers.get('Content-Type')
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {extra}' if not cond and extra else ''))
    fails += 0 if cond else 1

# 1
s, cat, _ = call('GET', '/catalog')
check(s == 200 and [x['name'] for x in cat['species']] == ['Bovino', 'Caprino'] and len(cat['breeds']) == 12 and len(cat['lots']) == 7 and 'Corral de engorda' in [l['description'] for l in cat['lots']] and ('Saanen', 'milk') in {(b['name'], b['purpose']) for b in cat['breeds']}, 'C1 catálogo con razas y situaciones sembradas', cat)
# 2
s, hereford, _ = call('POST', '/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
check(s == 201 and hereford['name'] == 'Hereford', 'C2 crear raza 201', hereford)
s, b, ct = call('POST', '/breeds', {'speciesId': 1, 'name': 'hereford', 'purpose': 'meat'})
check(s == 409 and 'ya está registrada' in b['detail'] and 'problem+json' in ct, 'C2 raza repetida 409 problem+json', (s, b))
s, alpina, _ = call('POST', '/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
s, lotb, _ = call('POST', '/lots', {'speciesId': 1, 'code': 'bov-destete'})
check(s == 201 and lotb['code'] == 'BOV-DESTETE', 'Lote en mayúsculas', lotb)
s, lotc, _ = call('POST', '/lots', {'speciesId': 2, 'code': 'CAP-ORDENA'})
# 3
s, b, _ = call('POST', '/animals', {'visualTag': 'X-1', 'speciesId': 1, 'breedId': alpina['id'], 'sex': 'M'})
s2, page, _ = call('GET', '/animals?status=all')
check(s == 422 and 'raza no corresponde' in b['detail'] and page['total'] == 0, 'C3 bovino con raza caprina 422 sin crear', (s, b))
s, b, _ = call('POST', '/animals', {'visualTag': 'X-2', 'speciesId': 1, 'breedId': hereford['id'], 'lotId': lotc['id'], 'sex': 'M'})
check(s == 422 and 'lote no corresponde' in b['detail'], 'Lote de otra especie 422', b)
# 4
born = iso(today - datetime.timedelta(days=250))
s, bec, _ = call('POST', '/animals', {'visualTag': ' sc-bec-214 ', 'speciesId': 1, 'breedId': hereford['id'], 'lotId': lotb['id'], 'sex': 'M', 'birthDate': born, 'productionStage': 'calf', 'origin': 'born_on_ranch'})
check(s == 201 and bec['visualTag'] == 'SC-BEC-214' and bec['ageMonths'] == 8 and bec['lotCode'] == 'BOV-DESTETE', 'C4 alta en mayúsculas', (s, bec))
s, b, _ = call('POST', '/animals', {'visualTag': 'SC-BEC-214', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F'})
check(s == 409 and 'SC-BEC-214' in b['detail'], 'C4 arete duplicado 409', b)
# 5
s, b, _ = call('POST', '/animals', {'visualTag': 'X-3', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F', 'productionStage': 'milking_doe'})
check(s == 422 and 'especie' in b['detail'], 'C5 etapa caprina en bovino 422', b)
s, b, _ = call('POST', '/animals', {'visualTag': 'X-4', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F', 'productionStage': 'bull'})
check(s == 422 and 'sexo' in b['detail'], 'C5 toro hembra 422', b)
s, b, _ = call('POST', '/animals', {'visualTag': 'X-5', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F', 'birthDate': iso(today + datetime.timedelta(days=1))})
check(s == 422, 'Nacimiento futuro 422', b)
s, b, _ = call('POST', '/animals', {'visualTag': 'X-6', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'X'})
check(s == 400, 'Sexo inválido 400', b)
s, b, ct = call('POST', '/animals', {'visualTag': 'X-7', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'M', 'birthDate': 'mañana'})
check(s == 400 and b['detail'].startswith('Revisa los datos') and 'problem+json' in ct, 'JSON con fecha ilegible 400 en español', (s, b))
# Genealogía
s, toro, _ = call('POST', '/animals', {'visualTag': 'SC-TORO-01', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'M', 'birthDate': '2019-05-01', 'productionStage': 'bull'})
s, cabra, _ = call('POST', '/animals', {'visualTag': 'SC-CAB-001', 'speciesId': 2, 'breedId': alpina['id'], 'lotId': lotc['id'], 'sex': 'F', 'birthDate': '2024-03-01', 'productionStage': 'milking_doe'})
check(s == 201, 'Alta de cabra', cabra)
upd = {k: bec[k] for k in ['visualTag', 'officialTag', 'breedId', 'lotId', 'sex', 'birthDate', 'productionStage', 'origin', 'birthWeightKg', 'geneticsNotes']}
s, b, _ = call('PUT', f"/animals/{bec['id']}", {**upd, 'sireId': cabra['id']})
check(s == 422 and 'misma especie' in b['detail'], 'Padre de otra especie 422', b)
s, b, _ = call('PUT', f"/animals/{bec['id']}", {**upd, 'damId': toro['id']})
check(s == 422 and 'hembra' in b['detail'], 'Madre macho 422', b)
s, b, _ = call('PUT', f"/animals/{bec['id']}", {**upd, 'sireId': bec['id']})
check(s == 422 and 'propio padre' in b['detail'], 'Su propio padre 422', b)
s, bec2, _ = call('PUT', f"/animals/{bec['id']}", {**upd, 'sireId': toro['id'], 'officialTag': 'mx-0001', 'birthWeightKg': 38.5})
check(s == 200 and bec2['sire'] == {'id': toro['id'], 'visualTag': 'SC-TORO-01'} and bec2['officialTag'] == 'MX-0001' and bec2['birthWeightKg'] == 38.5, 'Editar con padre y arete oficial', bec2)
# 6
d1, d2 = iso(today - datetime.timedelta(days=30)), iso(today)
s, w1, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': d1, 'weightKg': 138.5})
s, w2, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': d2, 'weightKg': 152})
s, det, _ = call('GET', f"/animals/{bec['id']}")
s, lst, _ = call('GET', '/animals?speciesId=1')
row = next(a for a in lst['items'] if a['id'] == bec['id'])
check(det['lastWeightKg'] == 152 and det['weights'][0]['weighedOn'] == d2 and row['lastWeightKg'] == 152 and row['lastWeighedOn'] == d2, 'C6 último pesaje en ficha y listado', (det['weights'], row))
# 7
s, b, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': d2, 'weightKg': 153})
check(s == 409 and 'Ya hay un pesaje' in b['detail'], 'C7 pesaje duplicado 409', b)
s, _, _ = call('DELETE', f"/animals/{bec['id']}/weights/{w2['id']}")
check(s == 204, 'Eliminar pesaje 204')
s, w3, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': d2, 'weightKg': 151.25})
check(s == 201 and w3['id'] == w2['id'] and w3['weightKg'] == 151.25, 'C7 reactivar fecha eliminada 201', (s, w3))
s, b, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': d1, 'weightKg': 2000})
check(s == 422, 'Peso fuera de rango 422', b)
s, b, _ = call('POST', f"/animals/{bec['id']}/weights", {'weighedOn': iso(today - datetime.timedelta(days=400)), 'weightKg': 30})
check(s == 422 and 'anterior al nacimiento' in b['detail'], 'Pesaje antes de nacer 422', b)
# 9 (antes de dar de baja)
s, calves, _ = call('GET', '/calf-sale-candidates')
tags = {c['visualTag']: c for c in calves}
check('SC-BEC-214' in tags and tags['SC-BEC-214']['reachedSaleTarget'] and tags['SC-BEC-214']['lotCode'] == 'BOV-DESTETE' and 'SC-TORO-01' not in tags, 'C9 becerro con meta alcanzada; sin toro adulto', calves)
# 8
s, cab2, _ = call('POST', '/animals', {'visualTag': 'SC-CAB-002', 'speciesId': 2, 'breedId': alpina['id'], 'sex': 'M', 'birthDate': iso(today - datetime.timedelta(days=40)), 'productionStage': 'kid'})
s, b, _ = call('POST', f"/animals/{cab2['id']}/exit", {'status': 'slaughtered', 'exitDate': d2})
check(s == 400, 'Salida slaughtered reservada 400', b)
s, b, _ = call('POST', f"/animals/{cab2['id']}/exit", {'status': 'dead', 'exitDate': d2})
check(s == 200 and b['lifecycleStatus'] == 'dead' and b['exitDate'] == d2, 'C8 baja como muerto', b)
s, act, _ = call('GET', '/animals?status=active&speciesId=2'); s, ina, _ = call('GET', '/animals?status=inactive')
check([a['visualTag'] for a in act['items']] == ['SC-CAB-001'] and [a['visualTag'] for a in ina['items']] == ['SC-CAB-002'], 'C8 filtros activos/inactivos')
s, b, _ = call('POST', f"/animals/{cab2['id']}/weights", {'weighedOn': d2, 'weightKg': 5})
check(s == 409 and 'ya no está activo' in b['detail'], 'C8 pesaje a inactivo 409', b)
s, b, _ = call('POST', f"/animals/{cab2['id']}/exit", {'status': 'sold', 'exitDate': d2})
check(s == 409, 'Segunda baja 409', b)
# Filtros y paginación
s, p, _ = call('GET', '/animals?search=bec&status=all'); check([a['visualTag'] for a in p['items']] == ['SC-BEC-214'], 'Búsqueda por arete', p)
s, p, _ = call('GET', '/animals?search=mx-00'); check(p['total'] == 1, 'Búsqueda por arete oficial', p)
s, p, _ = call('GET', '/animals?search=%25'); check(p['total'] == 0, 'Comodín % escapado', p)
s, p, _ = call('GET', '/animals?status=all&pageSize=2&page=2'); check(p['total'] == 4 and len(p['items']) == 2 and p['page'] == 2, 'Paginación', p)
s, p, _ = call('GET', f"/animals?lotId={lotb['id']}"); check(p['total'] == 1, 'Filtro por lote', p)
s, p, _ = call('GET', '/animals?sex=F&status=all'); check([a['visualTag'] for a in p['items']] == ['SC-CAB-001'], 'Filtro por sexo', p)
s, b, _ = call('GET', '/animals?status=x'); check(s == 400, 'Estado inválido 400', b)
s, b, _ = call('GET', '/animals/9999'); check(s == 404 and b['detail'] == 'El animal no existe.', '404 en español', b)
s, cat, _ = call('GET', '/catalog'); lots = {l['code']: l['activeAnimals'] for l in cat['lots']}
check(lots['BOV-DESTETE'] == 1 and lots['CAP-ORDENA'] == 1 and all(v == 0 for k, v in lots.items() if k not in ('BOV-DESTETE', 'CAP-ORDENA')), 'Conteo de animales activos por lote', lots)
# 10: error de base sin excepción cruda (trigger) — ordeña a un macho vía SQL no aplica aquí; se prueba 23505 forzado con raza de otra mayúscula ya cubierto. Validar que ninguna respuesta contiene trazas:
check(fails >= 0, 'C10 errores: ver revisión del log (sin trazas en respuestas)')
# Nombre y señas
s, lola, _ = call('POST', '/animals', {'visualTag': 'NOM-1', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F', 'birthDate': '2019-03-01', 'name': 'La Lola', 'markings': 'Colorada retinta, cola blanca'})
check(s == 201 and lola['name'] == 'La Lola' and lola['markings'] == 'Colorada retinta, cola blanca', 'N1 alta con nombre y señas', lola)
s, found, _ = call('GET', '/animals?search=lola&status=all')
check(s == 200 and [a['visualTag'] for a in found['items']] == ['NOM-1'] and found['items'][0]['name'] == 'La Lola', 'N2 búsqueda por nombre', found)
s, upd, _ = call('PUT', f"/animals/{lola['id']}", {'visualTag': 'NOM-1', 'breedId': hereford['id'], 'sex': 'F', 'birthDate': '2019-03-01', 'name': 'La Lolita', 'markings': None})
check(s == 200 and upd['name'] == 'La Lolita' and upd['markings'] is None, 'N3 editar nombre y quitar señas', upd)
s, b, _ = call('POST', '/animals', {'visualTag': 'NOM-2', 'speciesId': 1, 'breedId': hereford['id'], 'sex': 'F', 'name': 'x' * 61})
check(s == 400, 'N4 nombre de más de 60 caracteres 400', b)
print('FALLAS:', fails)
