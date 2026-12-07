import config
import json, datetime, urllib.request, urllib.error, subprocess, sys
import apiauth
R = apiauth.API; DB = sys.argv[1]
today = datetime.date.today(); iso = lambda d: d.isoformat(); ago = lambda n: iso(today - datetime.timedelta(days=n))
fails = 0
def call(method, path, body=None, headers=None):
    req = urllib.request.Request(R + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        with urllib.request.urlopen(req) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None)
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {str(extra)[:260]}' if not cond else '')); fails += 0 if cond else 1
det = lambda b: (b or {}).get('detail', '') if isinstance(b, dict) else ''
def sql(q): return config.psql(DB, q).stdout.strip()

# 1. Sin sesión
apiauth.logout()
codes = {p: call('GET', p)[0] for p in ['/herd/animals', '/animal-health/visits', '/reproduction/females', '/milking/days', '/cheese/stock', '/slaughter/runs', '/sales/orders', '/users', '/auth/me']}
check(all(c == 401 for c in codes.values()) and call('GET', '/health')[0] == 200, 'A1 sin sesión todo responde 401 y /health 200', codes)
s, b = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'X', 'purpose': 'milk'}); check(s == 401 and det(b) == 'Inicia sesión para continuar.', 'A1 escribir sin sesión 401 en español', b)
# 2. Dueño, contraseña temporal y usuarios
s, b = apiauth.login('dueno', 'mala'); check(s == 401 and det(b) == 'Usuario o contraseña incorrectos.', 'Contraseña incorrecta 401', b)
s, b2 = apiauth.login('nadie', 'mala12345'); check(s == 401 and det(b2) == det(b), 'Usuario inexistente: mismo mensaje', b2)
me = apiauth.owner(); check(me['roles'][0]['code'] == 'owner' and len(me['permissions']) == 25 and 'users.manage' in me['permissions'], 'A2 el dueño tiene los 25 permisos', me)
s, roles = call('GET', '/users/roles'); check(s == 200 and [r['code'] for r in roles] == ['owner', 'livestock_admin', 'cowboy', 'milking_supervisor', 'cheese_admin', 'cheesemaker', 'cheese_seller'] and roles[2]['division'] == 'livestock', 'Los 7 roles por negocio', roles)
s, u = call('POST', '/users', {'username': 'Pedro.Vaquero', 'fullName': 'Pedro Ramos', 'roleCodes': ['cowboy'], 'password': 'Temporal456'})
check(s == 201 and u['username'] == 'pedro.vaquero' and u['mustChangePassword'] and u['roles'][0]['name'] == 'Vaquero', 'A2 crear vaquero', u); pedro = u
s, b = call('POST', '/users', {'username': 'pedro.vaquero', 'fullName': 'Otro', 'roleCodes': ['cowboy'], 'password': 'Temporal456'}); check(s == 409, 'A1 usuario repetido 409', b)
s, b = call('POST', '/users', {'username': 'ab', 'fullName': 'Otro', 'roleCodes': ['cowboy'], 'password': 'Temporal456'}); check(s == 400, 'Usuario muy corto 400', b)
s, b = call('POST', '/users', {'username': 'otro', 'fullName': 'Otro', 'roleCodes': ['cowboy'], 'password': 'corta1'}); check(s == 400 and '8 a 128' in det(b), 'A2 contraseña débil 400', b)
s, b = call('POST', '/users', {'username': 'otro', 'fullName': 'Otro', 'roleCodes': [], 'password': 'Temporal456'}); check(s == 400, 'A5 sin roles 400', b)
s, b = call('POST', '/users', {'username': 'otro', 'fullName': 'Otro', 'roleCodes': ['mago'], 'password': 'Temporal456'}); check(s == 400, 'Rol inexistente 400', b)
check(sql("select password_hash like 'AQAAAA%' and password_hash not like '%Temporal%' from users where username = 'pedro.vaquero'") == 't', 'A2 solo se guarda el hash de la contraseña')
# Contraseña temporal
s, b = apiauth.login('pedro.vaquero', 'Temporal456'); check(s == 200 and b['mustChangePassword'], 'Entra con contraseña temporal', b)
s, b = call('GET', '/herd/animals'); check(s == 403 and 'temporal' in det(b), 'A4 con contraseña temporal no usa los módulos', b)
s, b = call('POST', '/auth/change-password', {'currentPassword': 'mala', 'newPassword': 'Vaquero2026'}); check(s == 400, 'Cambiar con contraseña actual incorrecta 400', b)
s, b = call('POST', '/auth/change-password', {'currentPassword': 'Temporal456', 'newPassword': 'Temporal456'}); check(s == 400, 'Contraseña nueva igual 400', b)
s, b = call('POST', '/auth/change-password', {'currentPassword': 'Temporal456', 'newPassword': 'Vaquero2026'}); check(s == 200 and not b['mustChangePassword'], 'A4 cambia su contraseña', b)
# 3. Vaquero
s, br = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'}); check(s == 201, 'A3 vaquero crea raza', br)
A = {}
for tag, sex, born in [('CAB-1', 'F', '2021-01-01'), ('KID-1', 'M', ago(60)), ('KID-2', 'M', ago(70))]:
    s, a = call('POST', '/herd/animals', {'visualTag': tag, 'speciesId': 2, 'breedId': br['id'], 'sex': sex, 'birthDate': born}); A[tag] = a['id']
check(s == 201 and sql(f"select created_by from animals where id = {A['KID-2']}") == str(pedro['id']), 'A3 y A7: registra animales y queda como autor')
call('POST', '/reproduction/births', {'damId': A['CAB-1'], 'birthDate': '2024-03-01', 'stillbornCount': 1})
s, day = call('POST', '/milking/days', {'collectionDate': ago(1), 'totalLiters': 20, 'goatIds': [A['CAB-1']]}); check(s == 201, 'A3 vaquero registra ordeña', day)
s, visit = call('POST', '/animal-health/visits', {'visitDate': ago(1), 'vetName': 'Dr. Luna', 'serviceFee': 500, 'medicationCost': 200}); check(s == 201 and visit['serviceFee'] is None and visit['total'] is None, 'A3 visita sin importes para el vaquero', visit)
check(sql(f"select service_fee || '|' || medication_cost from vet_visits where id = {visit['id']}") == '0.00|0.00', 'Los importes que manda el vaquero se ignoran')
s, run = call('POST', '/slaughter/runs', {'runDate': iso(today), 'slaughterhouse': 'Rastro', 'cost': 999, 'kids': [{'animalId': A['KID-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.5}]})
check(s == 201 and run['cost'] is None and run['costPerKid'] is None and sql(f"select cost is null from slaughter_runs where id = {run['id']}") == 't', 'A3 matanza sin pago para el vaquero', run)
for method, path, name in [('DELETE', f"/milking/days/{day['id']}", 'eliminar ordeña'), ('DELETE', f"/slaughter/runs/{run['id']}", 'eliminar matanza'), ('DELETE', f"/herd/animals/{A['KID-2']}/weights/1", 'eliminar pesaje'),
                           ('GET', '/cheese/stock', 'quesería'), ('GET', '/sales/orders', 'ventas'), ('GET', '/users', 'usuarios'), ('GET', '/sales/summary', 'resumen de ventas')]:
    s, b = call(method, path); check(s == 403 and det(b) == 'Tu rol no permite esta acción.', f'A3 vaquero: 403 al {name}', (s, b))
# Dueño pone importes; el vaquero edita sin borrarlos
apiauth.owner()
s, b = call('PUT', f"/animal-health/visits/{visit['id']}", {'visitDate': ago(1), 'vetName': 'Dr. Luna', 'serviceFee': 500, 'medicationCost': 200}); check(s == 200 and b['total'] == 700, 'El dueño ve y pone importes', b)
s, b = call('PUT', f"/slaughter/runs/{run['id']}", {'slaughterhouse': 'Rastro', 'cost': 300, 'kids': [{'animalId': A['KID-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.5}]}); check(s == 200 and b['cost'] == 300, 'El dueño pone el pago al rastro', b)
apiauth.login('pedro.vaquero', 'Vaquero2026')
s, b = call('PUT', f"/animal-health/visits/{visit['id']}", {'visitDate': ago(1), 'vetName': 'Dra. Luna', 'serviceFee': 1}); s2, b2 = call('PUT', f"/slaughter/runs/{run['id']}", {'slaughterhouse': 'Rastro Municipal', 'cost': 1, 'kids': [{'animalId': A['KID-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9.6}]})
check(s == 200 and s2 == 200 and b['serviceFee'] is None and sql(f"select service_fee from vet_visits where id = {visit['id']}") == '500.00' and sql(f"select cost || '|' || updated_by from slaughter_runs where id = {run['id']}") == f"300.00|{pedro['id']}", 'El vaquero corrige sin tocar los pagos; queda quién modificó')
# 4. Quesero
apiauth.create_user('quesero', ['cheesemaker']); apiauth.create_user('vendedor', ['cheese_seller']); apiauth.create_user('adm.ganado', ['livestock_admin']); apiauth.create_user('sup.ordena', ['milking_supervisor'])
_, cat = call('GET', '/cheese/catalog'); own = {p['sku']: p['id'] for p in cat['ownCheeses']}; ASA = cat['resaleCheeses'][0]['id']
s, sup = call('POST', '/cheese/suppliers', {'name': 'Quesos La Laguna'}); s, pur = call('POST', '/cheese/purchases', {'supplierId': sup['id'], 'purchaseDate': iso(today), 'quantity': 10, 'unitCost': 55})
apiauth.login('quesero', 'Trabajo2026x')
s, batch = call('POST', '/cheese/batches', {'milkLotId': day['id'], 'outputs': [{'productId': own['QSO-PAN'], 'quantity': 6}]}); check(s == 201, 'A4 quesero registra tanda', batch)
PAN = batch['outputs'][0]['outputId']
s, adj = call('POST', '/cheese/adjustments', {'source': 'batch', 'sourceId': PAN, 'reason': 'waste', 'quantity': 1}); check(s == 201, 'A4 quesero registra merma', adj)
for method, path, body, name in [('GET', '/cheese/purchases', None, 'ver compras de asadero'), ('POST', '/cheese/purchases', {'supplierId': sup['id'], 'purchaseDate': iso(today), 'quantity': 1, 'unitCost': 1}, 'comprar asadero'),
                                 ('GET', '/sales/orders', None, 'ventas'), ('GET', '/herd/animals', None, 'hato'), ('DELETE', f"/cheese/adjustments/{adj['id']}", None, 'eliminar merma'), ('GET', '/milking/days', None, 'ordeñas')]:
    s, b = call(method, path, body); check(s == 403, f'A4 quesero: 403 al {name}', (s, b))
s, st = call('GET', '/cheese/stock'); check(s == 200 and len(st) == 2 and 'unitCost' not in st[0], 'Quesero ve existencias sin costos', st)
# 5. Ventas por negocio
apiauth.login('vendedor', 'Trabajo2026x')
s, cu = call('POST', '/sales/customers', {'name': 'Restaurante El Mezquite', 'customerTypeId': 1, 'rfc': 'REM010101AB1'}); check(s == 201, 'Vendedor da de alta cliente', cu)
s, av = call('GET', '/sales/available'); check(s == 200 and len(av['cheese']) == 2 and av['animals'] == [] and av['carcasses'] == [], 'A5 vendedor de queso solo ve queso disponible', av)
s, o1 = call('POST', '/sales/orders', {'customerId': cu['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 2}], 'deliverNow': {'paymentMethod': 'cash'}}); check(s == 201 and o1['payment']['amount'] == 240, 'A5 vendedor vende y cobra queso', o1)
s, b = call('POST', '/sales/orders', {'customerId': cu['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['KID-2'], 'quantity': 18, 'unitPrice': 80}]}); check(s == 403 and 'ganadería' in det(b), 'A5 vendedor de queso no vende ganado 403', b)
s, b = call('POST', f"/sales/orders/{o1['id']}/cancel"); check(s == 403 and 'administrador' in det(b), 'Vendedor no cancela una venta entregada 403', b)
s, b = call('PUT', f"/sales/orders/{o1['id']}/invoice", {'fiscalFolio': 'A-1', 'issueDate': iso(today)}); check(s == 403, 'Vendedor no factura 403', b)
apiauth.login('adm.ganado', 'Trabajo2026x')
s, av = call('GET', '/sales/available'); check(s == 200 and av['cheese'] == [] and len(av['animals']) >= 1 and len(av['carcasses']) == 1, 'A5 administrador ganadero solo ve ganado y canal', av)
s, o2 = call('POST', '/sales/orders', {'customerId': cu['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['KID-2'], 'quantity': 18, 'unitPrice': 80}]}); check(s == 201, 'A5 administrador ganadero vende ganado', o2)
s, b = call('POST', '/sales/orders', {'customerId': cu['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}]}); check(s == 403 and 'quesería' in det(b), 'A5 administrador ganadero no vende queso 403', b)
s, b = call('POST', f"/sales/orders/{o1['id']}/cancel"); check(s == 403, 'No cancela la venta de queso de otro negocio 403', b)
s, b = call('GET', '/sales/summary'); check(s == 200, 'Administrador ve el resumen de ventas', b)
s, b = call('GET', f"/slaughter/runs/{run['id']}"); check(b['cost'] == 300, 'Administrador ganadero ve el pago al rastro', b)
s, b = call('DELETE', f"/milking/days/{day['id']}"); check(s == 409, 'Administrador puede eliminar ordeña (aquí la frena la tanda: 409, no 403)', (s, b))
apiauth.login('sup.ordena', 'Trabajo2026x')
s, b = call('PUT', f"/milking/days/{day['id']}", {'totalLiters': 21, 'goatIds': [A['CAB-1']]}); s2, b2 = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Cabruna', 'purpose': 'milk'}); s3, _ = call('GET', '/herd/animals')
check(s == 200 and s2 == 403 and s3 == 200, 'Supervisor de ordeña corrige ordeñas, ve el hato y no lo edita', (s, s2, s3))
# 6. Bloqueo y desactivación
for _ in range(5): s, b = apiauth.login('quesero', 'incorrecta1')
s, b = apiauth.login('quesero', 'Trabajo2026x'); check(s == 423 and 'bloqueada' in det(b), 'A6 cinco fallos bloquean la cuenta 423', (s, b))
apiauth.owner(); s, users = call('GET', '/users'); q = next(u for u in users if u['username'] == 'quesero'); check(q['lockedUntil'] is not None, 'El dueño ve la cuenta bloqueada', q)
s, b = call('POST', f"/users/{q['id']}/reset-password", {'password': 'Temporal789'}); check(s == 200 and b['lockedUntil'] is None and b['mustChangePassword'], 'Restablecer contraseña desbloquea', b)
s, b = apiauth.login('quesero', 'Temporal789'); check(s == 200 and b['mustChangePassword'], 'Entra con la contraseña restablecida', b)
apiauth.login('vendedor', 'Trabajo2026x'); cookie = dict(apiauth._Session.cookies)
apiauth.owner(); v = next(u for u in users if u['username'] == 'vendedor')
s, b = call('PUT', f"/users/{v['id']}", {'fullName': 'Vendedor', 'roleCodes': ['cheese_seller', 'cheesemaker'], 'active': False}); check(s == 200 and not b['active'] and len(b['roles']) == 2, 'Desactivar cuenta y darle dos roles', b)
apiauth._Session.cookies.clear(); apiauth._Session.cookies.update(cookie); s, b = call('GET', '/cheese/stock'); check(s == 401, 'A6 la sesión de una cuenta desactivada deja de servir', (s, b))
s, b = apiauth.login('vendedor', 'Trabajo2026x'); check(s == 401, 'Cuenta desactivada no entra', b)
apiauth.owner(); s, b = call('PUT', f"/users/{v['id']}", {'fullName': 'Vendedor', 'roleCodes': ['cheese_seller', 'cheesemaker'], 'active': True})
apiauth.login('vendedor', 'Trabajo2026x'); s, b = call('GET', '/auth/me'); check('cheese.produce' in b['permissions'] and 'sales.cheese' in b['permissions'], 'Dos roles suman permisos', b)
# Reglas del dueño
apiauth.owner(); me = call('GET', '/auth/me')[1]
s, b = call('PUT', f"/users/{me['id']}", {'fullName': 'Dueño', 'roleCodes': ['cowboy']}); check(s == 409, 'A5 el dueño no se quita su rol 409', b)
s, b = call('PUT', f"/users/{me['id']}", {'fullName': 'Dueño', 'roleCodes': ['owner'], 'active': False}); check(s == 409, 'A5 el dueño no se desactiva 409', b)
s, b = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Lechera', 'purpose': 'milk'}, headers={'Origin': 'https://sitio-ajeno.example'}); check(s == 403 and 'no autorizado' in det(b), 'A7 petición desde otro sitio 403', b)
s, b = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Lechera', 'purpose': 'milk'}, headers={'Origin': 'https://localhost:5173'}); check(s == 201, 'Petición del propio sitio pasa', b)
s, _ = call('POST', '/auth/logout', {}); s2, b = call('GET', '/auth/me'); check(s == 204 and s2 == 401, 'Cerrar sesión', (s, s2))
print('FALLAS:', fails)
