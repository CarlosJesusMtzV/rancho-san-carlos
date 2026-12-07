import config
import apiauth
import json, datetime, urllib.request, urllib.error, subprocess, sys
R = config.API; M = '/slaughter'; DB = sys.argv[1] if len(sys.argv) > 1 else 'matanza'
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
det = lambda b: (b or {}).get('detail', '') if isinstance(b, dict) else ''
def sql(q): return config.psql(DB, q).stdout.strip()

_, cb = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Cabruna', 'purpose': 'milk'}); _, bb = call('POST', '/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
A = {}
for tag, sp, born in [('CAB-1', 2, ago(70)), ('CAB-2', 2, ago(80)), ('CAB-3', 2, ago(60)), ('CAB-4', 2, ago(90)), ('BEC-1', 1, ago(90)), ('CHIVA', 2, '2020-01-01')]:
    s, a = call('POST', '/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': cb['id'] if sp == 2 else bb['id'], 'sex': 'M' if tag != 'CHIVA' else 'F', 'birthDate': born}); A[tag] = a['id']
_, med = call('POST', '/animal-health/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
call('POST', '/animal-health/events', {'animalIds': [A['CAB-3']], 'eventDate': ago(2), 'eventType': 'illness', 'treatments': [{'supplyId': med['id'], 'dose': '5 ml'}]})
call('POST', f"/herd/animals/{A['CAB-1']}/weights", {'weighedOn': ago(5), 'weightKg': 17.5})

s, kids = call('GET', f'{M}/kids')
tags = [k['visualTag'] for k in kids]; k3 = next(k for k in kids if k['visualTag'] == 'CAB-3')
check(s == 200 and 'BEC-1' not in tags and tags[0] == 'CAB-3' and not k3['canBeSlaughtered'] and k3['meatAllowedFrom'] == iso(today + datetime.timedelta(days=26)), 'A1 cabritos: sin bovinos, más joven primero, retiro de carne', kids)
check(next(k for k in kids if k['visualTag'] == 'CAB-1')['lastWeightKg'] == 17.5 and next(k for k in kids if k['visualTag'] == 'CAB-1')['ageMonths'] == 2, 'Edad y último peso', kids)

body = lambda kids, **kw: {'runDate': kw.get('date', iso(today)), 'slaughterhouse': kw.get('place', 'Rastro Municipal de Castaños'), 'cost': kw.get('cost', 300), 'notes': kw.get('notes'), 'kids': kids}
s, r = call('POST', f'{M}/runs', body([{'animalId': A['CAB-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.5}, {'animalId': A['CAB-2'], 'liveWeightKg': 20, 'carcassWeightKg': 10.4}]))
check(s == 201 and r['kidCount'] == 2 and r['costPerKid'] == 150 and r['liveWeightKg'] == 38 and r['carcassWeightKg'] == 19.9 and r['yieldPercent'] == 52.4 and [k['yieldPercent'] for k in r['kids']] == [52.8, 52.0], 'A2 jornada con dos cabritos', r)
run = r
check(sql(f"select lifecycle_status, exit_date from animals where id = {A['CAB-1']}") == f'slaughtered|{iso(today)}', 'A2 el cabrito sale del hato con fecha', sql(f"select lifecycle_status, exit_date from animals where id = {A['CAB-1']}"))
s, b = call('POST', f'{M}/runs', body([{'animalId': A['BEC-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9}])); check(s == 422 and 'no es caprino' in det(b), 'A3 bovino 422', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9}])); check(s == 409 and 'ya fue sacrificado' in det(b), 'A3 cabrito ya sacrificado 409', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18, 'carcassWeightKg': 9}, {'animalId': A['CAB-3'], 'liveWeightKg': 18, 'carcassWeightKg': 9}])); check(s == 422 and 'CAB-3 (hasta el' in det(b), 'A3 con retiro de carne 422', b)
check(sql(f"select lifecycle_status from animals where id = {A['CAB-4']}") == 'active' and sql('select count(*) from slaughter_runs') == '1', 'A3 no guarda nada')
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 9, 'carcassWeightKg': 9.5}])); check(s == 422 and 'no puede pesar más' in det(b), 'A4 canal más pesada 422', b)
s, b = call('POST', f'{M}/runs', body([])); check(s == 400, 'Sin cabritos 400', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18}])); check(s == 400, 'Sin peso en canal 400', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18, 'carcassWeightKg': 9}], place=' ')); check(s == 400, 'Sin rastro 400', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18, 'carcassWeightKg': 9}], date=iso(today + datetime.timedelta(days=1)))); check(s == 422, 'Fecha futura 422', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18, 'carcassWeightKg': 9}], date=ago(100))); check(s == 422 and 'nacimiento' in det(b), 'Antes de nacer 422', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': A['CAB-4'], 'liveWeightKg': 18, 'carcassWeightKg': 9}], cost=-5)); check(s == 422, 'Pago negativo 422', b)
s, b = call('POST', f'{M}/runs', body([{'animalId': 9999, 'liveWeightKg': 18, 'carcassWeightKg': 9}])); check(s == 404, 'Animal inexistente 404', b)
# 5. Editar
s, b = call('PUT', f"{M}/runs/{run['id']}", body([{'animalId': A['CAB-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.6}, {'animalId': A['CAB-4'], 'liveWeightKg': 22, 'carcassWeightKg': 11}], place='Matancero Don Juan', cost=450, notes='Pago en efectivo', date=None) | {'runDate': None})
check(s == 200 and sorted(k['visualTag'] for k in b['kids']) == ['CAB-1', 'CAB-4'] and b['slaughterhouse'] == 'Matancero Don Juan' and b['costPerKid'] == 225 and b['notes'] == 'Pago en efectivo', 'A5 editar: quitar uno, agregar otro', b)
check(sql(f"select lifecycle_status || '|' || coalesce(exit_date::text, '-') from animals where id = {A['CAB-2']}") == 'active|-' and sql(f"select lifecycle_status from animals where id = {A['CAB-4']}") == 'slaughtered', 'A5 el que sale vuelve al hato; el nuevo sale')
s, b = call('PUT', f"{M}/runs/{run['id']}", body([{'animalId': A['CAB-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.6}], date=ago(1))); check(s == 422 and 'no se cambia' in det(b), 'Cambiar la fecha 422', b)
# 7. Canales y resumen
s, cs = call('GET', f'{M}/carcasses'); check(s == 200 and sorted(c['visualTag'] for c in cs) == ['CAB-1', 'CAB-4'] and cs[0]['daysSinceSlaughter'] == 0, 'A7 canales disponibles', cs)
s, sm = call('GET', f'{M}/summary'); check(s == 200 and sm['availableCarcasses'] == 2 and sm['availableCarcassKg'] == 20.6 and sm['kidsLast30Days'] == 2 and sm['averageYieldPercent'] == 51.5 and sm['lastRun']['id'] == run['id'], 'A7 resumen', sm)
# 6. Venta bloquea
sql("INSERT INTO customer_types (id, name) VALUES (1, 'Mostrador') ON CONFLICT DO NOTHING; INSERT INTO customers (id, customer_type_id, legal_name) VALUES (1, 1, 'C'); INSERT INTO orders (id, customer_id, order_status) VALUES (1, 1, 'confirmed');")
s, d = call('GET', f"{M}/runs/{run['id']}"); kid1 = next(k for k in d['kids'] if k['visualTag'] == 'CAB-1')
sql(f"INSERT INTO order_items (order_id, product_id, kid_slaughter_id, quantity, unit_price) VALUES (1, (SELECT id FROM products WHERE sku='CAB-CAN'), {kid1['slaughterId']}, 1, 1500);")
s, d = call('GET', f"{M}/runs/{run['id']}"); check(next(k for k in d['kids'] if k['visualTag'] == 'CAB-1')['sold'], 'Canal vendida marcada')
s, cs = call('GET', f'{M}/carcasses'); check([c['visualTag'] for c in cs] == ['CAB-4'], 'La canal vendida sale de disponibles', cs)
s, b = call('PUT', f"{M}/runs/{run['id']}", body([{'animalId': A['CAB-4'], 'liveWeightKg': 22, 'carcassWeightKg': 11}]) | {'runDate': None}); check(s == 422 and 'CAB-1 ya está en un pedido' in det(b), 'Quitar canal vendida 422', b)
s, b = call('DELETE', f"{M}/runs/{run['id']}"); check(s == 409 and 'CAB-1' in det(b), 'A6 eliminar con canal vendida 409', b)
sql("UPDATE orders SET order_status = 'cancelled' WHERE id = 1;")
s, b = call('DELETE', f"{M}/runs/{run['id']}"); check(s == 204, 'A6 con pedido cancelado se elimina', b)
check(sql(f"select count(*) from animals where id in ({A['CAB-1']}, {A['CAB-4']}) and lifecycle_status = 'active' and exit_date is null") == '2', 'A6 los cabritos vuelven al hato')
s, r2 = call('POST', f'{M}/runs', body([{'animalId': A['CAB-1'], 'liveWeightKg': 18.4, 'carcassWeightKg': 9.7}], cost=None))
check(s == 201 and r2['costPerKid'] is None and r2['cost'] is None, 'Se puede volver a sacrificar; pago opcional', r2)
s, lst = call('GET', f'{M}/runs'); check(s == 200 and [x['id'] for x in lst] == [r2['id']], 'Lista sin la jornada eliminada', lst)
s, b = call('GET', f'{M}/runs/999'); check(s == 404, 'Jornada inexistente 404', b)
print('FALLAS:', fails)
