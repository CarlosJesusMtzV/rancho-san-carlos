import config
import apiauth
import json, datetime, urllib.request, urllib.error, subprocess, sys
R = config.API; V = '/sales'; DB = sys.argv[1]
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
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {str(extra)[:300]}' if not cond else '')); fails += 0 if cond else 1
det = lambda b: (b or {}).get('detail', '') if isinstance(b, dict) else ''
def sql(q): return config.psql(DB, q).stdout.strip()

# Datos: hato, sanidad, ordeña, quesería, matanza
_, cb = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'}); _, bb = call('POST', '/herd/breeds', {'speciesId': 1, 'name': 'Hereford', 'purpose': 'meat'})
A = {}
for tag, sp, sex, born in [('CAB-1', 2, 'F', '2021-01-01'), ('CAB-2', 2, 'F', '2021-01-01'), ('BEC-1', 1, 'M', ago(240)), ('BEC-2', 1, 'M', ago(240)), ('KID-1', 2, 'M', ago(60)), ('KID-2', 2, 'M', ago(70))]:
    A[tag] = call('POST', '/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': cb['id'] if sp == 2 else bb['id'], 'sex': sex, 'birthDate': born})[1]['id']
call('POST', f"/herd/animals/{A['BEC-1']}/weights", {'weighedOn': ago(3), 'weightKg': 150})
_, med = call('POST', '/animal-health/medications', {'supplyTypeId': 1, 'commercialName': 'Oxitetraciclina', 'defaultMilkWithdrawalDays': 4, 'defaultMeatWithdrawalDays': 28})
call('POST', '/animal-health/events', {'animalIds': [A['BEC-2']], 'eventDate': ago(2), 'eventType': 'illness', 'treatments': [{'supplyId': med['id'], 'dose': '5 ml'}]})
for tag in ['CAB-1', 'CAB-2']:
    call('POST', '/reproduction/births', {'damId': A[tag], 'birthDate': '2024-03-01', 'stillbornCount': 1})
_, d1 = call('POST', '/milking/days', {'collectionDate': ago(1), 'totalLiters': 50, 'goatIds': [A['CAB-1'], A['CAB-2']]})
_, cat = call('GET', '/cheese/catalog'); own = {p['sku']: p['id'] for p in cat['ownCheeses']}
_, batch = call('POST', '/cheese/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 9.5}, {'productId': own['QSO-PAN'], 'quantity': 12}]})
PAN = next(o for o in batch['outputs'] if o['sku'] == 'QSO-PAN')['outputId']; CAN = next(o for o in batch['outputs'] if o['sku'] == 'QSO-CAN')['outputId']
_, run = call('POST', '/slaughter/runs', {'runDate': iso(today), 'slaughterhouse': 'Rastro', 'kids': [{'animalId': A['KID-2'], 'liveWeightKg': 20, 'carcassWeightKg': 10.4}]})
CARC = run['kids'][0]['slaughterId']

s, c = call('GET', f'{V}/catalog'); kinds = {p['sku']: (p['kind'], p['saleUnit']) for p in c['products']}
check(s == 200 and kinds['GAN-BEC'] == ('animal', 'kg') and kinds['CAB-CAN'] == ('carcass', 'kg') and kinds['QSO-ASA'] == ('cheese', 'piece') and len(c['customerTypes']) == 3, 'Catálogo: ganado y canal por kg, tipos de cliente', c)
# Clientes
s, rest = call('POST', f'{V}/customers', {'name': 'Restaurante El Mezquite', 'customerTypeId': 1, 'rfc': 'rem010101ab1', 'phone': '866 111 2233', 'address': 'Calle Hidalgo 12, Castaños'})
check(s == 201 and rest['rfc'] == 'REM010101AB1' and rest['customerTypeName'] == 'Restaurante o tienda', 'V10 cliente con RFC en mayúsculas', rest)
s, buyer = call('POST', f'{V}/customers', {'name': 'Ganadera Los Nogales', 'customerTypeId': 2}); check(s == 201 and buyer['rfc'] is None, 'Comprador sin RFC', buyer)
s, b = call('POST', f'{V}/customers', {'name': 'Otro', 'customerTypeId': 1, 'rfc': 'REM010101AB1'}); check(s == 409, 'V10 RFC repetido 409', b)
s, b = call('POST', f'{V}/customers', {'name': 'Otro', 'customerTypeId': 1, 'rfc': '123'}); check(s == 400, 'RFC inválido 400', b)
s, b = call('POST', f'{V}/customers', {'name': ' ', 'customerTypeId': 1}); check(s == 400, 'Sin nombre 400', b)
s, lst = call('GET', f'{V}/customers?search=mezq'); check([x['name'] for x in lst] == ['Restaurante El Mezquite'], 'Búsqueda de clientes', lst)
s, b = call('PUT', f"{V}/customers/{buyer['id']}", {'name': 'Ganadera Los Nogales', 'customerTypeId': 2, 'phone': '866 999 0000'}); check(s == 200 and b['phone'] == '866 999 0000', 'Editar cliente', b)
# Disponible
s, av = call('GET', f'{V}/available')
tags = [a['visualTag'] for a in av['animals']]; bec2 = next(a for a in av['animals'] if a['visualTag'] == 'BEC-2')
check(s == 200 and len(av['cheese']) == 2 and 'KID-2' not in tags and bec2['meatAllowedFrom'] is not None and next(a for a in av['animals'] if a['visualTag'] == 'BEC-1')['productName'] == 'Becerro en pie' and av['carcasses'][0]['carcassWeightKg'] == 10.4, 'Disponible: queso, animales con retiro y canal', av)
# 1. Venta en el momento
s, o1 = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'deliveryType': 'delivery', 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 2}, {'kind': 'cheese', 'source': 'batch', 'sourceId': CAN, 'quantity': 5.5, 'unitPrice': 125}], 'deliverNow': {'paymentMethod': 'cash'}})
check(s == 201 and o1['status'] == 'delivered' and o1['total'] == 927.5 and o1['payment'] == {'date': iso(today), 'amount': 927.5, 'method': 'cash'} and o1['deliveryAddress'] == 'Calle Hidalgo 12, Castaños' and o1['items'][0]['unitPrice'] == 120, 'A1 venta en el momento con dirección del cliente y precio sugerido', o1)
s, st = call('GET', '/cheese/stock'); check(next(x for x in st if x['sku'] == 'QSO-PAN')['sold'] == 2 and next(x for x in st if x['sku'] == 'QSO-CAN')['available'] == 4, 'A1 existencias descontadas', st)
# 2. Encargo de becerro
s, o2 = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'estimatedDeliveryDate': iso(today + datetime.timedelta(days=1)), 'items': [{'kind': 'animal', 'sourceId': A['BEC-1'], 'quantity': 152, 'unitPrice': 55}]})
check(s == 201 and o2['status'] == 'confirmed' and o2['total'] == 8360 and o2['payment'] is None and o2['items'][0]['label'] == 'Becerro en pie · BEC-1', 'A2 encargo de becerro', o2)
check(sql(f"select lifecycle_status from animals where id = {A['BEC-1']}") == 'active', 'A2 el becerro sigue en el hato')
s, av = call('GET', f'{V}/available'); check('BEC-1' not in [a['visualTag'] for a in av['animals']], 'A2 el becerro apartado no aparece disponible')
s, av = call('GET', f"{V}/available?orderId={o2['id']}"); check('BEC-1' in [a['visualTag'] for a in av['animals']], 'Al editar su encargo sí aparece')
# 3. Errores
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['BEC-2'], 'quantity': 150, 'unitPrice': 55}]}); check(s == 422 and 'retiro de carne' in det(b), 'A3 becerro con retiro 422', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['BEC-1'], 'quantity': 150, 'unitPrice': 55}]}); check(s == 409 and 'apartado' in det(b), 'A3 becerro apartado 409', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 11}]}); check(s == 422 and 'Solo hay 10 piezas' in det(b), 'A3 más queso del disponible 422', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['KID-2'], 'quantity': 20, 'unitPrice': 80}]}); check(s == 422 and 'salió del hato' in det(b), 'Cabrito sacrificado en pie 422', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['KID-1'], 'quantity': 18}]}); check(s == 400 and 'precio' in det(b), 'Ganado sin precio 400', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': []}); check(s == 400, 'Pedido vacío 400', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'deliveryType': 'delivery', 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}]}); check(s == 400 and 'dirección' in det(b), 'V8 a domicilio sin dirección 400', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}, {'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}]}); check(s == 400, 'Renglón repetido 400', b)
s, b = call('POST', f'{V}/orders', {'customerId': 999, 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}]}); check(s == 404, 'Cliente inexistente 404', b)
check(sql('select count(*) from orders') == '2', 'A3 no se guardó nada')
# Canal
s, o3 = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'carcass', 'sourceId': CARC, 'unitPrice': 160}, {'kind': 'animal', 'sourceId': A['KID-1'], 'quantity': 18.5, 'unitPrice': 80}]})
check(s == 201 and o3['total'] == 3144 and o3['items'][0]['quantity'] == 10.4 and 'Canal de KID-2' in o3['items'][0]['label'], 'Encargo de canal por kilo y cabrito en pie', o3)
s, b = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'carcass', 'sourceId': CARC, 'unitPrice': 160}]}); check(s == 409, 'A3 canal ya apartada 409', b)
s, b = call('POST', '/slaughter/runs', {'runDate': iso(today), 'slaughterhouse': 'Rastro', 'kids': [{'animalId': A['KID-1'], 'liveWeightKg': 18, 'carcassWeightKg': 9}]}); check(s == 422 and 'apartado' in det(b), 'No se sacrifica un cabrito apartado', b)
# Editar encargo
s, b = call('PUT', f"{V}/orders/{o3['id']}", {'customerId': rest['id'], 'orderDate': iso(today), 'notes': 'Recoge el sábado', 'items': [{'kind': 'carcass', 'sourceId': CARC, 'unitPrice': 170}, {'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 4}]})
check(s == 200 and b['total'] == 2248 and b['notes'] == 'Recoge el sábado' and len(b['items']) == 2, 'Editar encargo: quitar cabrito, subir precio y agregar queso', b)
s, av = call('GET', f'{V}/available'); check('KID-1' in [a['visualTag'] for a in av['animals']], 'El cabrito quitado vuelve a estar disponible')
s, b = call('PUT', f"{V}/orders/{o1['id']}", {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN, 'quantity': 1}]}); check(s == 409, 'V7 venta entregada no se edita 409', b)
# Entregar becerro
s, b = call('POST', f"{V}/orders/{o2['id']}/deliver", {'deliveredOn': iso(today), 'paymentMethod': 'bitcoin'}); check(s == 400, 'Forma de pago inválida 400', b)
s, b = call('POST', f"{V}/orders/{o2['id']}/deliver", {'deliveredOn': iso(today), 'paymentMethod': 'transfer'})
check(s == 200 and b['status'] == 'delivered' and b['payment']['amount'] == 8360 and b['payment']['method'] == 'transfer', 'A2 entregar y cobrar', b)
check(sql(f"select lifecycle_status || '|' || exit_date from animals where id = {A['BEC-1']}") == f'sold|{iso(today)}', 'A2 becerro vendido con fecha de salida')
s, b = call('POST', f"{V}/orders/{o2['id']}/deliver", {'paymentMethod': 'cash'}); check(s == 409, 'Entregar dos veces 409', b)
# 6. Factura
s, b = call('PUT', f"{V}/orders/{o2['id']}/invoice", {'fiscalFolio': 'A-100', 'issueDate': iso(today)}); check(s == 422 and 'RFC' in det(b), 'A6 factura sin RFC 422', b)
s, b = call('PUT', f"{V}/orders/{o3['id']}/invoice", {'fiscalFolio': 'A-100', 'issueDate': iso(today)}); check(s == 409, 'A6 factura de encargo no entregado 409', b)
s, b = call('PUT', f"{V}/orders/{o1['id']}/invoice", {'fiscalFolio': 'a-100', 'issueDate': iso(today)}); check(s == 200 and b['invoice'] == {'fiscalFolio': 'A-100', 'issueDate': iso(today), 'subtotal': 927.5, 'taxes': 0, 'total': 927.5} and b['invoiceFolio'] == 'A-100', 'A6 factura con folio', b)
s, b = call('POST', f"{V}/orders/{o1['id']}/cancel"); check(s == 409 and 'factura' in det(b), 'A6 con factura no se cancela 409', b)
s, b = call('DELETE', f"{V}/orders/{o1['id']}/invoice"); check(s == 200 and b['invoice'] is None, 'Quitar factura', b)
# 5. Cancelar
s, b = call('POST', f"{V}/orders/{o3['id']}/cancel"); check(s == 200 and b['status'] == 'cancelled', 'A5 cancelar encargo', b)
s, av = call('GET', f'{V}/available'); check(any(c['slaughterId'] == CARC for c in av['carcasses']), 'A5 la canal se libera')
s, b = call('POST', f"{V}/orders/{o2['id']}/cancel"); check(s == 200 and b['payment'] is None, 'A5 cancelar venta entregada anula el pago', b)
check(sql(f"select lifecycle_status || '|' || coalesce(exit_date::text, '-') from animals where id = {A['BEC-1']}") == 'active|-', 'A5 el becerro vuelve al hato')
s, b = call('POST', f"{V}/orders/{o2['id']}/cancel"); check(s == 409, 'Cancelar dos veces 409', b)
# 4. Queso viejo: ya no hay caducidad, se sigue vendiendo
sql(f"UPDATE milk_lots SET collection_date = CURRENT_DATE - 30 WHERE id = {d1['id']}"); sql(f"ALTER TABLE cheese_batches DISABLE TRIGGER tg_cheese_batches_check; UPDATE cheese_batches SET made_on = CURRENT_DATE - 30 WHERE id = {batch['id']}; ALTER TABLE cheese_batches ENABLE TRIGGER tg_cheese_batches_check")
s, av = call('GET', f'{V}/available'); check(any(x['code'] == batch['code'] for x in av['cheese']) and 'expiresOn' not in av['cheese'][0], 'A4 el queso viejo sigue disponible, sin caducidad', av['cheese'])
# 7. Resumen
s, sm = call('GET', f'{V}/summary'); check(s == 200 and sm['monthByKind']['cheese'] == 927.5 and sm['monthByKind']['animal'] == 0 and sm['pendingOrders'] == 0, 'A7 resumen del mes', sm)
s, lst = call('GET', f'{V}/orders'); check(s == 200 and len(lst) == 3, 'Lista de pedidos', [ (x['id'], x['status']) for x in lst])
s, b = call('GET', f'{V}/orders?status=x'); check(s == 400, 'Estado inválido 400', b)
s, b = call('GET', f'{V}/orders/999'); check(s == 404, 'Pedido inexistente 404', b)
# 9. Piezas pesadas y solo cabritos machos
_, d9 = call('POST', '/milking/days', {'collectionDate': iso(today), 'totalLiters': 12, 'goatIds': [A['CAB-1'], A['CAB-2']]})
_, b9 = call('POST', '/cheese/batches', {'milkLotId': d9['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 30}, {'productId': own['QSO-PAN'], 'quantity': 5}]})
CAN9 = next(o for o in b9['outputs'] if o['sku'] == 'QSO-CAN')['outputId']; PAN9 = next(o for o in b9['outputs'] if o['sku'] == 'QSO-PAN')['outputId']
s, o9 = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': CAN9, 'quantity': 15.4, 'unitPrice': 115, 'pieces': 3}]})
check(s == 201 and o9['items'][0]['pieces'] == 3 and o9['items'][0]['total'] == 1771, 'V11 canasta por kilo con piezas pesadas', o9)
s, b = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': PAN9, 'quantity': 2, 'pieces': 2}]}); check(s == 400 and 'por pieza' in det(b), 'V11 panela no lleva piezas aparte 400', b)
s, b = call('POST', f'{V}/orders', {'customerId': rest['id'], 'orderDate': iso(today), 'items': [{'kind': 'cheese', 'source': 'batch', 'sourceId': CAN9, 'quantity': 1, 'pieces': 0}]}); check(s == 422, 'V11 cero piezas 422', b)
s, b = call('POST', f'{V}/orders', {'customerId': buyer['id'], 'orderDate': iso(today), 'items': [{'kind': 'animal', 'sourceId': A['CAB-2'], 'quantity': 40, 'unitPrice': 300}]}); check(s == 422 and 'solo se venden cabritos machos' in det(b), 'V12 cabra hembra no se vende en pie 422', b)
s, av = call('GET', f'{V}/available'); check(all(x['animalId'] not in (A['CAB-1'], A['CAB-2']) for x in av['animals']), 'V12 las cabras hembra no aparecen para venta', av['animals'])
# 10. Exportar: ventas a Excel, nota de venta en PDF y bitácora a Excel
import zipfile, io
def download(path):
    try:
        with urllib.request.urlopen(R + path) as r: return r.status, r.headers.get('Content-Type', ''), r.headers.get('Content-Disposition', ''), r.read()
    except urllib.error.HTTPError as e: return e.code, e.headers.get('Content-Type', ''), '', e.read()
def xlsx_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z: return ' '.join(z.read(n).decode() for n in z.namelist() if n.endswith('sharedStrings.xml') or 'worksheets/' in n)
s, ct, cd, data = download(f'{V}/orders/export?from={ago(30)}&to={iso(today)}')
txt = xlsx_text(data) if s == 200 else ''
check(s == 200 and 'spreadsheetml' in ct and '.xlsx' in cd, 'X1 ventas en Excel', (s, ct, cd))
check('Productos' in txt and 'Restaurante El Mezquite' in txt and 'Queso Canasta de Cabra' in txt and 'Total vendido' in txt, 'X1 el Excel trae ventas, productos y total', txt[:200])
s, ct, cd, data = download(f'{V}/orders/export?from={iso(today)}&to={ago(3)}'); check(s == 400, 'X2 periodo al revés 400', s)
s, ct, cd, data = download(f'{V}/orders/{o9["id"]}/note')
check(s == 200 and ct == 'application/pdf' and data[:5] == b'%PDF-' and f'nota-de-venta-{o9["id"]}.pdf' in cd, 'X3 nota de venta en PDF', (s, ct, cd))
s, ct, cd, data = download(f'{V}/orders/999/note'); check(s == 404, 'X3 nota de un pedido inexistente 404', s)
s, ct, cd, data = download('/audit/export?table=orders')
txt = xlsx_text(data) if s == 200 else ''
check(s == 200 and 'Pedidos y ventas' in txt and 'Alta' in txt and 'Cliente: Restaurante El Mezquite' in txt, 'X4 bitácora en Excel con los filtros', txt[:200])
apiauth.create_user('vaquero_x', ['cowboy'])
apiauth.login('vaquero_x', 'Trabajo2026x')
check(download(f'{V}/orders/export')[0] == 403 and download('/audit/export')[0] == 403, 'X5 sin permiso no se exporta 403')
apiauth.owner()
print('FALLAS:', fails)
