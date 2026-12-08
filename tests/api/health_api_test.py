import config
import apiauth
import json, datetime, urllib.request, urllib.error, subprocess
R = config.API
today = datetime.date.today(); iso = lambda d: d.isoformat()
fails = 0
def call(method, path, body=None):
    req = urllib.request.Request(R + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None)
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {extra}' if not cond else ''))
    fails += 0 if cond else 1
def sql(q):
    return config.psql('sanidad', q)

# Datos del hato
_, bov = call('POST', '/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'}); _, cap = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
_, lot = call('POST', '/herd/lots', {'speciesId': 2, 'code': 'CAP-ORDENA'})
goats = []
for i in range(4):
    _, g = call('POST', '/herd/animals', {'visualTag': f'SC-CAB-00{i+1}', 'speciesId': 2, 'breedId': cap['id'], 'lotId': lot['id'], 'sex': 'F', 'birthDate': '2024-03-01', 'productionStage': 'milking_doe'})
    goats.append(g)
call('POST', f"/herd/animals/{goats[3]['id']}/exit", {'status': 'sold', 'exitDate': iso(today)})
_, calf = call('POST', '/herd/animals', {'visualTag': 'SC-BEC-214', 'speciesId': 1, 'breedId': bov['id'], 'sex': 'M', 'birthDate': iso(today - datetime.timedelta(days=250))})

H = '/animal-health'
# 1
s, cat = call('GET', f'{H}/catalog')
check(s == 200 and [t['name'] for t in cat['supplyTypes']] == ['Medicamento', 'Vacuna', 'Desparasitante'] and cat['medications'] == [], 'A1 catálogo inicial', cat)
s, oxi = call('POST', f'{H}/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'activeIngredient': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
check(s == 201 and oxi['supplyTypeName'] == 'Medicamento' and oxi['defaultMeatWithdrawalDays'] == 28, 'A1 crear medicamento 201', oxi)
s, b = call('POST', f'{H}/medications', {'supplyTypeId': 1, 'commercialName': 'oxitetraciclina'})
check(s == 409, 'A1 nombre repetido 409', b)
s, b = call('POST', f'{H}/medications', {'supplyTypeId': 1, 'commercialName': 'X', 'defaultMilkWithdrawalDays': 400})
check(s == 400, 'Retiro mayor a 365 400', b)
s, ivo = call('POST', f'{H}/medications', {'supplyTypeId': 3, 'commercialName': 'Ivermectina 1%', 'defaultMilkWithdrawalDays': 0, 'defaultMeatWithdrawalDays': 35})
s, vac = call('POST', f'{H}/medications', {'supplyTypeId': 2, 'commercialName': 'Bacterina triple'})
s, ivo2 = call('PUT', f"{H}/medications/{ivo['id']}", {'supplyTypeId': 3, 'commercialName': 'Ivermectina 1%', 'defaultMilkWithdrawalDays': 2, 'defaultMeatWithdrawalDays': 35})
check(s == 200 and ivo2['defaultMilkWithdrawalDays'] == 2, 'Editar medicamento', ivo2)
# 2
s, visit = call('POST', f'{H}/visits', {'visitDate': iso(today), 'vetName': ' MVZ Juan Pérez ', 'serviceFee': 500, 'medicationCost': 320.50})
check(s == 201 and visit['total'] == 820.5 and visit['vetName'] == 'MVZ Juan Pérez' and visit['eventCount'] == 0, 'A2 visita con total 820.50', visit)
s, b = call('POST', f'{H}/visits', {'visitDate': iso(today), 'vetName': 'X', 'serviceFee': 1.005})
check(s == 422, 'Importe con tres decimales 422', b)
s, b = call('POST', f'{H}/visits', {'visitDate': iso(today + datetime.timedelta(days=1)), 'vetName': 'X'})
check(s == 422, 'Visita futura 422', b)
# 3
s, b = call('POST', f'{H}/events', {'animalIds': [calf['id']], 'eventDate': iso(today), 'eventType': 'vaccination', 'treatments': []})
check(s == 422 and 'al menos un producto' in b['detail'], 'A3 vacunación sin tratamiento 422', b)
# 4
s, b = call('POST', f'{H}/events', {'animalIds': [calf['id']], 'eventDate': iso(today - datetime.timedelta(days=1)), 'eventType': 'checkup', 'vetVisitId': visit['id'], 'treatments': []})
check(s == 422 and 'la de la visita' in b['detail'], 'A4 fecha distinta a la visita 422', b)
s, b = call('POST', f'{H}/events', {'animalIds': [calf['id']], 'lotId': lot['id'], 'eventDate': iso(today), 'eventType': 'checkup'})
check(s == 400, 'Animales y lote a la vez 400', b)
s, b = call('POST', f'{H}/events', {'animalIds': [goats[3]['id']], 'eventDate': iso(today), 'eventType': 'checkup'})
check(s == 409 and 'SC-CAB-004' in b['detail'], 'Animal vendido 409', b)
s, b = call('POST', f'{H}/events', {'animalIds': [calf['id']], 'eventDate': '2020-01-01', 'eventType': 'checkup'})
check(s == 422 and 'SC-BEC-214' in b['detail'], 'Antes del nacimiento 422', b)
s, b = call('POST', f'{H}/events', {'animalIds': [calf['id']], 'eventDate': iso(today), 'eventType': 'checkup', 'treatments': [{'supplyId': oxi['id'], 'dose': ''}]})
check(s == 400 and 'dosis' in b['detail'], 'Tratamiento sin dosis 400', b)
# 5
two_days = iso(today - datetime.timedelta(days=2))
s, ev = call('POST', f'{H}/events', {'lotId': lot['id'], 'eventDate': two_days, 'eventType': 'deworming', 'diagnosis': 'Desparasitación de rutina', 'treatments': [{'supplyId': ivo['id'], 'dose': '1 ml/50 kg'}]})
check(s == 201 and ev['created'] == 3 and sorted(e['visualTag'] for e in ev['events']) == ['SC-CAB-001', 'SC-CAB-002', 'SC-CAB-003'], 'A5 lote con 3 activos crea 3 eventos', ev)
# 6
t = ev['events'][0]['treatments'][0]
check(t['milkWithdrawalDays'] == 2 and t['meatWithdrawalDays'] == 35 and t['medicationName'] == 'Ivermectina 1%', 'A6 retiros sugeridos del medicamento', t)
s, b = call('POST', f'{H}/events', {'lotId': lot['id'], 'eventDate': two_days, 'eventType': 'deworming', 'treatments': [{'supplyId': ivo['id'], 'dose': '1 ml'}]})
s2, cnt = call('GET', f'{H}/events?type=deworming')
check(s == 409 and cnt['total'] == 3, 'A5 repetir el lote 409 sin crear', (s, b, cnt['total']))
# 7 cabra con 4 días de retiro de leche (Oxitetraciclina), en la visita
s, ox = call('POST', f'{H}/events', {'animalIds': [goats[0]['id']], 'eventDate': iso(today), 'eventType': 'illness', 'diagnosis': 'Mastitis', 'vetVisitId': visit['id'], 'treatments': [{'supplyId': oxi['id'], 'dose': '5 ml IM'}, {'supplyId': vac['id'], 'dose': '2 ml', 'meatWithdrawalDays': 0}]})
e = ox['events'][0] if s == 201 else {}
check(s == 201 and e['milkAllowedFrom'] == iso(today + datetime.timedelta(days=4)) and e['meatAllowedFrom'] == iso(today + datetime.timedelta(days=28)) and e['vetName'] == 'MVZ Juan Pérez', 'A6/A7 retiros por evento', (s, ox))
s, wd = call('GET', f'{H}/withdrawals')
w = {x['visualTag']: x for x in wd}
check(w.get('SC-CAB-001', {}).get('milkAllowedFrom') == iso(today + datetime.timedelta(days=4)) and w['SC-CAB-001']['lotCode'] == 'CAP-ORDENA', 'A7 retiro de leche en /withdrawals', wd)
check(w.get('SC-CAB-002', {}).get('meatAllowedFrom') == iso(today + datetime.timedelta(days=33)), 'Retiro de carne del desparasitante (35 días desde hace 2)', w.get('SC-CAB-002'))
sql("INSERT INTO milk_lots (code, collection_date, total_liters) VALUES ('LL-T', CURRENT_DATE, 10)")
r = sql(f"INSERT INTO milk_records (animal_id, milk_lot_id) VALUES ({goats[0]['id']}, (SELECT id FROM milk_lots WHERE code='LL-T'))")
check('retiro de leche' in r.stderr, 'A7 la base rechaza la ordeña de la cabra tratada', r.stderr.strip()[:100])
# 8
s, _ = call('DELETE', f"{H}/events/{e['id']}")
s2, wd = call('GET', f'{H}/withdrawals'); w = {x['visualTag']: x for x in wd}
r = sql(f"INSERT INTO milk_records (animal_id, milk_lot_id) VALUES ({goats[0]['id']}, (SELECT id FROM milk_lots WHERE code='LL-T'))")
check(s == 204 and w.get('SC-CAB-001', {}).get('milkAllowedFrom') is None and r.returncode == 0 and not r.stderr, 'A8 borrar el evento quita el retiro y permite ordeñar', (s, w.get('SC-CAB-001'), r.stderr))
# 9
s, vd = call('GET', f"{H}/visits/{visit['id']}")
check(vd['eventCount'] == 0, 'Visita sin eventos tras borrar', vd['eventCount'])
call('POST', f'{H}/events', {'animalIds': [calf['id'], goats[1]['id']], 'eventDate': iso(today), 'eventType': 'checkup', 'vetVisitId': visit['id']})
s, vd = call('GET', f"{H}/visits/{visit['id']}")
check(vd['eventCount'] == 2 and vd['animalCount'] == 2, 'Visita con 2 eventos', vd)
s, b = call('PUT', f"{H}/visits/{visit['id']}", {'visitDate': iso(today - datetime.timedelta(days=1)), 'vetName': 'MVZ Juan Pérez', 'serviceFee': 500, 'medicationCost': 320.5})
check(s == 409, 'A9 cambiar fecha con eventos 409', b)
s, b = call('PUT', f"{H}/visits/{visit['id']}", {'visitDate': iso(today), 'vetName': 'MVZ Juan Pérez López', 'serviceFee': 600, 'medicationCost': 320.5, 'notes': 'Pagado en efectivo'})
check(s == 200 and b['total'] == 920.5 and b['notes'] == 'Pagado en efectivo', 'A9 cambiar veterinario y montos 200', b)
s, vl = call('GET', f'{H}/visits?from={iso(today)}&to={iso(today)}')
check(len(vl) == 1 and vl[0]['eventCount'] == 2, 'Listado de visitas por rango', vl)
s, b = call('GET', f'{H}/visits?from={iso(today)}&to=2020-01-01'); check(s == 400, 'Rango invertido 400', b)
# Historial
s, p = call('GET', f"{H}/events?animalId={goats[1]['id']}")
check(p['total'] == 2 and p['items'][0]['eventType'] == 'checkup', 'Historial por animal, más reciente primero', p)
s, p = call('GET', f"{H}/events?lotId={lot['id']}&pageSize=2&page=2"); check(p['total'] == 4 and len(p['items']) == 2, 'Historial por lote y paginación', p)
s, b = call('GET', f'{H}/events?type=x'); check(s == 400, 'Tipo inválido 400', b)
# 10
s, b = call('GET', f'{H}/lab-tests'); check(s == 404, 'A10 el laboratorio ya no existe (404)', b)
s, b = call('POST', f'{H}/events', {'animalIds': [goats[0]['id']], 'eventDate': iso(today), 'eventType': 'vitamins', 'treatments': []}); check(s == 422 and 'al menos un producto' in b['detail'], 'A10 vitaminas sin producto 422', b)
s, b = call('GET', '/animal-health/events/1'); check(s in (404, 405), 'Ruta inexistente no expone errores', s)
# Visita del veterinario en un solo paso
vd = iso(today - datetime.timedelta(days=3))
s, vis = call('POST', f'{H}/visits', {'visitDate': vd, 'vetName': 'MVZ Uno', 'serviceFee': 500, 'attention': {'allActive': True, 'speciesId': 2, 'eventType': 'deworming', 'treatments': [{'supplyId': ivo['id'], 'dose': '1 ml'}]}})
check(s == 201 and vis['eventCount'] == 3 and vis['animalCount'] == 3, 'V1 visita + desparasitar a todas las chivas activas en un paso', vis)
s, vis2 = call('POST', f'{H}/visits', {'visitDate': vd, 'vetName': 'MVZ Dos', 'attention': {'animalIds': [calf['id']], 'eventType': 'checkup', 'diagnosis': 'Revisión general'}})
check(s == 201 and vis2['eventCount'] == 1, 'V2 visita con animal elegido', vis2)
s, vis3 = call('POST', f'{H}/visits', {'visitDate': vd, 'vetName': 'MVZ Tres'})
check(s == 201 and vis3['eventCount'] == 0, 'V3 visita sin atención sigue funcionando', vis3)
s, vis7 = call('POST', f'{H}/visits', {'visitDate': iso(today - datetime.timedelta(days=4)), 'vetName': 'MVZ Uno', 'attention': {'lotId': lot['id'], 'eventType': 'checkup', 'diagnosis': 'Revisión de las chivas de ordeña'}})
check(s == 201 and vis7['eventCount'] == 3 and vis7['animalCount'] == 3, 'V7 visita a toda una situación (lotId)', vis7)
before = len(call('GET', f'{H}/visits')[1])
s, b = call('POST', f'{H}/visits', {'visitDate': vd, 'vetName': 'MVZ Cuatro', 'attention': {'animalIds': [calf['id']], 'allActive': True, 'eventType': 'checkup'}})
after = len(call('GET', f'{H}/visits')[1])
check(s == 400 and 'solo una opción' in b['detail'] and before == after, 'V4 dos destinos 400 y la visita no se crea', (s, b, before, after))
s, b = call('POST', f'{H}/visits', {'visitDate': vd, 'vetName': 'MVZ Cinco', 'attention': {'allActive': True, 'speciesId': 2, 'eventType': 'deworming', 'treatments': [{'supplyId': ivo['id'], 'dose': '1 ml'}]}})
after2 = len(call('GET', f'{H}/visits')[1])
check(s == 409 and after2 == after, 'V5 evento repetido ese día 409 y la visita no se crea', (s, b, after2))
s, ev = call('POST', f'{H}/events', {'allActive': True, 'speciesId': 1, 'eventDate': iso(today - datetime.timedelta(days=2)), 'eventType': 'other'})
check(s == 201 and ev['created'] == 1, 'V6 evento a todos los bovinos activos', ev)
# Almacén de medicamentos por envase
s, m = call('POST', f'{H}/medications', {'supplyTypeId': 1, 'commercialName': 'Bolfo spray', 'activeIngredient': 'Propoxur', 'packageDescription': 'Lata de 400 ml', 'defaultMilkWithdrawalDays': 3, 'defaultMeatWithdrawalDays': 7})
check(s == 201 and m['packageDescription'] == 'Lata de 400 ml' and m['inStorage'] == 0 and m['inUse'] == 0, 'M1 medicamento con envase y almacén en cero', m)
mv = lambda body: call('POST', f"{H}/medications/{m['id']}/movements", body)
s, p1 = mv({'movementType': 'purchase', 'quantity': 3, 'unitCost': 95.5}); check(s == 201 and p1['quantity'] == 3 and p1['unitCost'] == 95.5, 'M2 compra de 3 envases', p1)
s, b = mv({'movementType': 'take_out', 'quantity': 1}); check(s == 201, 'M3 se saca uno al lugar de trabajo', b)
s, b = mv({'movementType': 'finished', 'quantity': 2}); check(s == 422 and 'en uso' in b['detail'], 'M4 terminar más de los que están en uso 422', b)
s, b = mv({'movementType': 'take_out', 'quantity': 5}); check(s == 422 and 'guardados' in b['detail'], 'M4 sacar más de los guardados 422', b)
s, b = mv({'movementType': 'take_out', 'quantity': 1, 'unitCost': 10}); check(s == 422 and 'Solo la compra' in b['detail'], 'M4 costo fuera de compra 422', b)
s, b = mv({'movementType': 'finished', 'quantity': 1}); check(s == 201, 'M5 se acabó el que estaba en uso', b)
s, cat = call('GET', f'{H}/catalog'); row = next(x for x in cat['medications'] if x['id'] == m['id'])
check(row['inStorage'] == 2 and row['inUse'] == 0, 'M6 quedan 2 guardados y 0 en uso', row)
s, hist = call('GET', f"{H}/storage-movements?medicationId={m['id']}"); check(s == 200 and len(hist) == 3 and hist[-1]['movementType'] == 'purchase', 'M7 historial de movimientos', hist)
s, b = mv({'movementType': 'take_out', 'quantity': 2}); s, b = call('DELETE', f"{H}/storage-movements/{p1['id']}"); check(s == 409, 'M8 borrar la compra dejaría negativo 409', b)
# Veterinarios
det = lambda b: (b or {}).get('detail', '') if isinstance(b, dict) else ''
s, vl = call('GET', f'{H}/veterinarians'); names = [v['fullName'] for v in vl]
check(s == 200 and {'MVZ Jorge Salinas', 'MVZ Laura Treviño', 'MVZ Ricardo Garza'} <= set(names) and any(n.startswith('MVZ Juan Pérez') for n in names), 'V1 los 3 de ejemplo y los que se escribieron en visitas', names)
check(vl[0]['visitCount'] == max(v['visitCount'] for v in vl), 'V1 el que más viene va primero', vl[:2])
lt = next(v for v in vl if v['fullName'] == 'MVZ Laura Treviño')
s, v2 = call('POST', f'{H}/visits', {'visitDate': iso(today), 'veterinarianId': lt['id'], 'serviceFee': 500})
check(s == 201 and v2['vetName'] == 'MVZ Laura Treviño' and v2['veterinarianId'] == lt['id'], 'V2 visita eligiendo de la lista (no vino el de siempre)', v2)
s, v3 = call('POST', f'{H}/visits', {'visitDate': iso(today), 'vetName': ' mvz laura treviño '}); check(s == 201 and v3['veterinarianId'] == lt['id'], 'V3 «Otro» con un nombre que ya está no lo repite', v3)
s, v4 = call('POST', f'{H}/visits', {'visitDate': iso(today), 'vetName': 'MVZ Nuevo Suplente'}); 
s, vl = call('GET', f'{H}/veterinarians'); check(any(v['fullName'] == 'MVZ Nuevo Suplente' for v in vl), 'V4 «Otro» nuevo queda en la lista', [v['fullName'] for v in vl])
s, b = call('POST', f'{H}/visits', {'visitDate': iso(today)}); check(s == 400, 'V5 sin veterinario 400', b)
s, b = call('POST', f'{H}/visits', {'visitDate': iso(today), 'veterinarianId': 9999}); check(s == 404, 'V5 veterinario inexistente 404', b)
s, rg = call('POST', f'{H}/veterinarians', {'fullName': 'MVZ Ramón Ochoa', 'phone': '866 555 0000'}); check(s == 201 and rg['active'] and rg['visitCount'] == 0, 'V6 agregar a la lista', rg)
s, b = call('POST', f'{H}/veterinarians', {'fullName': 'mvz ramón ochoa'}); check(s == 409, 'V6 nombre repetido 409', b)
s, b = call('PUT', f"{H}/veterinarians/{lt['id']}", {'fullName': 'MVZ Laura Treviño', 'phone': '866 000 1111', 'active': False}); check(s == 200 and not b['active'] and b['phone'] == '866 000 1111', 'V7 dar de baja', b)
s, vl = call('GET', f'{H}/veterinarians'); check(all(v['id'] != lt['id'] for v in vl), 'V7 de baja no sale en la lista de la visita', [v['fullName'] for v in vl])
s, vall = call('GET', f'{H}/veterinarians?all=true'); check(any(v['id'] == lt['id'] for v in vall), 'V7 con all=true sí sale', len(vall))
s, b = call('POST', f'{H}/visits', {'visitDate': iso(today), 'veterinarianId': lt['id']}); check(s == 422 and 'de baja' in det(b), 'V7 no se elige uno de baja', b)
s, b = call('PUT', f"{H}/visits/{v2['id']}", {'visitDate': iso(today), 'veterinarianId': lt['id'], 'serviceFee': 500}); check(s == 200, 'V7 su visita anterior se edita sin cambiarlo', b)
s, b = call('PUT', f"{H}/visits/{v2['id']}", {'visitDate': iso(today), 'veterinarianId': rg['id'], 'serviceFee': 500}); check(s == 200 and b['vetName'] == 'MVZ Ramón Ochoa', 'V8 cambiar quién vino en una visita', b)
print('FALLAS:', fails)
