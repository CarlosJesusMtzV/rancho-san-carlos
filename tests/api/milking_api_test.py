import config
import apiauth
import json, datetime, urllib.request, urllib.error
R = config.API
today = datetime.date.today(); iso = lambda d: d.isoformat(); ago = lambda n: iso(today - datetime.timedelta(days=n))
fails = 0
def call(method, path, body=None):
    req = urllib.request.Request(R + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None)
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {extra}' if not cond else '')); fails += 0 if cond else 1

_, cap = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'}); _, bov = call('POST', '/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
g = {}
for tag, sex, sp in [('CAB-1', 'F', 2), ('CAB-2', 'F', 2), ('CAB-3', 'F', 2), ('CAB-4', 'F', 2), ('CAB-5', 'F', 2), ('CAB-6', 'F', 2), ('MACHO', 'M', 2), ('VACA', 'F', 1), ('CAB-VEND', 'F', 2)]:
    _, a = call('POST', '/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': cap['id'] if sp == 2 else bov['id'], 'sex': sex, 'birthDate': '2023-01-01', 'productionStage': 'milking_doe' if tag.startswith('CAB-') and tag != 'CAB-VEND' else None})
    g[tag] = a['id']
# Partos: CAB-1..4 hace un año (ya dan leche), CAB-6 ayer (calostro); CAB-5 nunca ha parido (cabrilla)
for tag in ['CAB-1', 'CAB-2', 'CAB-3', 'CAB-4']:
    call('POST', '/reproduction/births', {'damId': g[tag], 'birthDate': iso(today - datetime.timedelta(days=365)), 'stillbornCount': 1})
call('POST', '/reproduction/births', {'damId': g['CAB-6'], 'birthDate': ago(1), 'stillbornCount': 1})
call('POST', f"/herd/animals/{g['CAB-VEND']}/exit", {'status': 'sold', 'exitDate': iso(today)})
_, med = call('POST', '/animal-health/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
call('POST', '/animal-health/events', {'animalIds': [g['CAB-4']], 'eventDate': ago(1), 'eventType': 'illness', 'treatments': [{'supplyId': med['id'], 'dose': '5 ml'}]})
M = '/milking'
# 1
s, goats = call('GET', f'{M}/goats'); by = {x['visualTag']: x for x in goats}
check(sorted(by) == ['CAB-1', 'CAB-2', 'CAB-3', 'CAB-4', 'CAB-5', 'CAB-6'] and by['CAB-4']['canBeMilked'] is False and by['CAB-4']['milkAllowedFrom'] == iso(today + datetime.timedelta(days=3)) and by['CAB-1']['canBeMilked'], 'O1 cabras para ordeñar con retiro marcado', goats)
s, goats_later = call('GET', f'{M}/goats?date={iso(today + datetime.timedelta(days=3))}')
check(next(x for x in goats_later if x['visualTag'] == 'CAB-4')['canBeMilked'], 'Cabra liberada al terminar su retiro')
check(by['CAB-5']['canBeMilked'] is False and 'sin parto' in by['CAB-5']['blockReason'], 'O1b cabrilla sin parto no se ordeña', by['CAB-5'])
check(by['CAB-6']['canBeMilked'] is False and 'calostro' in by['CAB-6']['blockReason'] and by['CAB-6']['milkAllowedFrom'] == iso(today + datetime.timedelta(days=3)), 'O1c calostro: se ordeña desde el parto + 4 días', by['CAB-6'])
check(next(x for x in goats_later if x['visualTag'] == 'CAB-6')['canBeMilked'] and not next(x for x in goats_later if x['visualTag'] == 'CAB-5')['canBeMilked'], 'Calostro termina al 4.º día; cabrilla sigue bloqueada')
s5, b5 = call('POST', f'{M}/days', {'collectionDate': iso(today), 'totalLiters': 3, 'goatIds': [g['CAB-1'], g['CAB-5'], g['CAB-6']]})
check(s5 == 422 and 'CAB-5' in b5['detail'] and 'CAB-6' in b5['detail'] and 'CAB-1' not in b5['detail'], 'O1d ordeñar cabrilla o en calostro 422', b5)
# 2
s, d = call('POST', f'{M}/days', {'collectionDate': iso(today), 'totalLiters': 7.5, 'goatIds': [g['CAB-1'], g['CAB-2'], g['CAB-3']], 'notes': 'Mañana'})
check(s == 201 and d['code'] == f"LL-{today.strftime('%Y%m%d')}" and d['goatCount'] == 3 and d['litersPerGoat'] == 2.5 and [x['visualTag'] for x in d['goats']] == ['CAB-1', 'CAB-2', 'CAB-3'], 'O2 ordeña de hoy con código y litros por cabra', d)
# 3
s, b = call('POST', f'{M}/days', {'collectionDate': iso(today), 'totalLiters': 3, 'goatIds': [g['CAB-1']]}); check(s == 409, 'O3 segunda ordeña el mismo día 409', b)
# 4
s, b = call('POST', f'{M}/days', {'collectionDate': ago(1), 'totalLiters': 6, 'goatIds': [g['CAB-1'], g['CAB-4']]})
s2, lst = call('GET', f'{M}/days')
check(s == 422 and 'CAB-4' in b['detail'] and len(lst) == 1, 'O4 cabra con retiro 422 sin crear', (s, b, len(lst)))
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 6, 'goatIds': [g['VACA']]}); check(s == 422, 'Ordeñar una vaca 422', b)
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 6, 'goatIds': [g['MACHO']]}); check(s == 422, 'Ordeñar un macho 422', b)
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 6, 'goatIds': [g['CAB-VEND']]}); check(s == 422, 'Ordeñar una cabra vendida 422', b)
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 0, 'goatIds': [g['CAB-1']]}); check(s == 422, 'Total 0 422', b)
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 5, 'goatIds': []}); check(s == 400, 'Sin cabras 400', b)
s, b = call('POST', f'{M}/days', {'collectionDate': ago(2), 'totalLiters': 5, 'goatIds': [g['CAB-1'], g['CAB-1']]}); check(s == 400, 'Cabra repetida 400', b)
s, b = call('POST', f'{M}/days', {'collectionDate': iso(today + datetime.timedelta(days=1)), 'totalLiters': 5, 'goatIds': [g['CAB-1']]}); check(s == 422, 'Ordeña futura 422', b)
# 5
s, d2 = call('PUT', f"{M}/days/{d['id']}", {'totalLiters': 6, 'goatIds': [g['CAB-1'], g['CAB-3']], 'notes': None})
check(s == 200 and d2['goatCount'] == 2 and d2['litersPerGoat'] == 3 and d2['notes'] is None, 'O5 editar quitando una cabra', d2)
s, d3 = call('PUT', f"{M}/days/{d['id']}", {'totalLiters': 9, 'goatIds': [g['CAB-1'], g['CAB-2'], g['CAB-3']]})
check(s == 200 and d3['goatCount'] == 3, 'Volver a agregar la cabra quitada', d3)
s, b = call('PUT', f"{M}/days/{d['id']}", {'totalLiters': 9, 'goatIds': [g['CAB-1'], g['CAB-4']]}); check(s == 422 and 'CAB-4' in b['detail'], 'Agregar cabra con retiro al editar 422', b)
# 6
s, _ = call('DELETE', f"{M}/days/{d['id']}")
s2, d4 = call('POST', f'{M}/days', {'collectionDate': iso(today), 'totalLiters': 8, 'goatIds': [g['CAB-1']]})
check(s == 204 and s2 == 201 and d4['code'] == f"LL-{today.strftime('%Y%m%d')}-2", 'O6 borrar libera el día (código con sufijo)', (s, s2, d4))
# 7
for n, liters in [(1, 10), (3, 12), (10, 8), (40, 5)]:
    call('POST', f'{M}/days', {'collectionDate': ago(n), 'totalLiters': liters, 'goatIds': [g['CAB-1'], g['CAB-2']]})
s, sm = call('GET', f'{M}/summary')
check(sm['last7Days'] == {'days': 3, 'liters': 30, 'averagePerDay': 10} and sm['last30Days']['days'] == 4 and sm['last30Days']['liters'] == 38 and sm['previous30Days']['liters'] == 5 and sm['lastDay']['collectionDate'] == iso(today), 'O7 resumen por periodos', sm)
s, lst = call('GET', f'{M}/days?from={ago(5)}&to={iso(today)}'); check([x['collectionDate'] for x in lst] == [iso(today), ago(1), ago(3)], 'Listado por rango, más reciente primero', lst)
s, b = call('GET', f'{M}/days/99999'); check(s == 404, 'Ordeña inexistente 404', b)
print('FALLAS:', fails)
