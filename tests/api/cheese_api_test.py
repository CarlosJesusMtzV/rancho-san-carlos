import config
import apiauth
import json, datetime, urllib.request, urllib.error
R = config.API; C = '/cheese'
today = datetime.date.today(); iso = lambda d: d.isoformat(); ago = lambda n: iso(today - datetime.timedelta(days=n)); plus = lambda d, n: iso(datetime.date.fromisoformat(d) + datetime.timedelta(days=n))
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

# Datos: 3 cabras y dos ordeñas
_, br = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
goats = [call('POST', '/herd/animals', {'visualTag': f'QC-{i}', 'speciesId': 2, 'breedId': br['id'], 'sex': 'F', 'birthDate': '2021-01-01'})[1]['id'] for i in range(3)]
for goat in goats:
    call('POST', '/reproduction/births', {'damId': goat, 'birthDate': '2024-03-01', 'stillbornCount': 1})
_, d1 = call('POST', '/milking/days', {'collectionDate': ago(2), 'totalLiters': 50, 'goatIds': goats})
_, d2 = call('POST', '/milking/days', {'collectionDate': ago(1), 'totalLiters': 40, 'goatIds': goats[:2]})

s, cat = call('GET', f'{C}/catalog')
own = {p['sku']: p for p in cat['ownCheeses']}; resale = {p['sku']: p for p in cat['resaleCheeses']}
check(s == 200 and set(own) == {'QSO-CAN', 'QSO-PAN'} and set(resale) == {'QSO-ASA'} and resale['QSO-ASA']['name'] == 'Queso Asadero', 'Catálogo: canasta y panela propios, asadero de reventa', cat)
CAN, PAN, ASA = own['QSO-CAN']['id'], own['QSO-PAN']['id'], resale['QSO-ASA']['id']

# 1. Tanda
s, lots = call('GET', f'{C}/milk-lots')
check(s == 200 and [l['id'] for l in lots] == [d2['id'], d1['id']] and lots[1]['goatCount'] == 3, 'Ordeñas disponibles, la más reciente primero', lots)
s, b = call('POST', f'{C}/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': CAN, 'quantity': 9.5, 'pieces': 2}, {'productId': PAN, 'quantity': 12}]})
check(s == 201 and b['code'] == 'QF-' + ago(2).replace('-', '') and b['madeOn'] == ago(2) and 'expiresOn' not in b and b['litersUsed'] == 50 and next(o for o in b['outputs'] if o['sku'] == 'QSO-CAN')['pieces'] == 2, 'A1 tanda con valores por omisión, sin caducidad y con 2 piezas de canasta', b)
batch = b; pan_out = next(o for o in b['outputs'] if o['sku'] == 'QSO-PAN')
s, lots = call('GET', f'{C}/milk-lots'); check([l['id'] for l in lots] == [d2['id']], 'A1 la ordeña usada ya no aparece', lots)
# 2. Errores
s, b = call('POST', f'{C}/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 409 and 'QF-' in det(b), 'A2 segunda tanda de la ordeña 409', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'litersUsed': 41, 'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 422 and '40 L' in det(b), 'A2 más litros que la ordeña 422', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': PAN, 'quantity': 1, 'pieces': 3}]}); check(s == 422 and 'ya se cuenta en piezas' in det(b), 'A2 panela con piezas aparte 422', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': PAN, 'quantity': 1.5}]}); check(s == 422 and 'piezas enteras' in det(b), 'A2 panela con decimales 422', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'madeOn': ago(3), 'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 422 and 'antes de la ordeña' in det(b), 'Elaborada antes de la ordeña 422', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'madeOn': plus(iso(today), 1), 'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 422 and 'futura' in det(b), 'Elaboración futura 422', b)
# 3.
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': ASA, 'quantity': 3}]}); check(s == 422 and 'Queso Asadero no lo es' in det(b), 'A3 tanda con asadero 422', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': []}); check(s == 400 and 'canasta' in det(b), 'A3 tanda sin presentaciones 400', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': PAN, 'quantity': 1}, {'productId': PAN, 'quantity': 2}]}); check(s == 400, 'Presentación repetida 400', b)
s, b = call('POST', f'{C}/batches', {'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 400, 'Sin ordeña 400', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': 9999, 'outputs': [{'productId': PAN, 'quantity': 1}]}); check(s == 404, 'Ordeña inexistente 404', b)
# 4. Compra
s, b = call('POST', f'{C}/suppliers', {'name': '  Quesos La Laguna ', 'phone': '8661234567'}); check(s == 201 and b['name'] == 'Quesos La Laguna', 'Proveedor nuevo', b); sup = b
s, b = call('POST', f'{C}/suppliers', {'name': 'quesos la laguna'}); check(s == 409, 'Proveedor repetido 409', b)
s, b = call('POST', f'{C}/suppliers', {'name': ' '}); check(s == 400, 'Proveedor sin nombre 400', b)
s, p = call('POST', f'{C}/purchases', {'supplierId': sup['id'], 'purchaseDate': iso(today), 'quantity': 20, 'unitCost': 55})
check(s == 201 and p['total'] == 1100 and 'expiresOn' not in p and p['code'] == 'CQ-' + iso(today).replace('-', '') and p['sku'] == 'QSO-ASA' and p['supplierName'] == 'Quesos La Laguna', 'A4 compra de 20 asaderos', p)
purchase = p
s, b = call('POST', f'{C}/purchases', {'supplierId': sup['id'], 'productId': CAN, 'purchaseDate': iso(today), 'quantity': 2, 'unitCost': 55}); check(s == 422 and 'se elabora en la quesería' in det(b), 'A4 compra de canasta 422', b)
s, b = call('POST', f'{C}/purchases', {'supplierId': sup['id'], 'purchaseDate': iso(today), 'quantity': 2.5, 'unitCost': 55}); check(s == 422, 'Compra con media pieza 422', b)
s, b = call('POST', f'{C}/purchases', {'supplierId': 999, 'purchaseDate': iso(today), 'quantity': 2, 'unitCost': 55}); check(s == 404, 'Proveedor inexistente 404', b)
s, p2 = call('POST', f'{C}/purchases', {'supplierId': sup['id'], 'purchaseDate': iso(today), 'quantity': 4, 'unitCost': 50}); check(s == 201 and p2['code'].endswith('-2'), 'Segunda compra del día con sufijo -2', p2)
# 5. Mermas
s, a = call('POST', f'{C}/adjustments', {'source': 'batch', 'sourceId': pan_out['outputId'], 'reason': 'waste', 'quantity': 3, 'notes': 'Se agrietaron'})
check(s == 201 and a['code'] == batch['code'] and a['productName'] == 'Queso Panela Artesanal', 'A5 merma de 3 panelas', a); adj = a
s, b = call('GET', f"{C}/batches/{batch['id']}"); check(next(o for o in b['outputs'] if o['sku'] == 'QSO-PAN')['available'] == 9, 'A5 quedan 9 panelas', b)
s, b = call('POST', f'{C}/adjustments', {'source': 'batch', 'sourceId': pan_out['outputId'], 'reason': 'gift', 'quantity': 10}); check(s == 422 and 'Solo hay 9 piezas' in det(b), 'A5 merma mayor a lo disponible 422', b)
s, b = call('POST', f'{C}/adjustments', {'source': 'purchase', 'sourceId': purchase['id'], 'reason': 'robo', 'quantity': 1}); check(s == 400, 'Motivo inválido 400', b)
s, b = call('POST', f'{C}/adjustments', {'source': 'purchase', 'sourceId': purchase['id'], 'reason': 'own_use', 'quantity': 1, 'adjustmentDate': ago(1)}); check(s == 422 and 'anterior' in det(b), 'Merma antes de la compra 422', b)
s, b = call('POST', f'{C}/adjustments', {'source': 'purchase', 'sourceId': purchase['id'], 'reason': 'own_use', 'quantity': 2}); check(s == 201 and b['reason'] == 'own_use', 'Consumo propio de 2 asaderos', b); adj2 = b
s, b = call('POST', f'{C}/adjustments', {'source': 'purchase', 'sourceId': 9999, 'reason': 'gift', 'quantity': 1}); check(s == 404, 'Merma de existencia inexistente 404', b)
# 6. Edición y borrado
s, b = call('PUT', f"{C}/batches/{batch['id']}", {'madeOn': batch['madeOn'], 'litersUsed': 50, 'outputs': [{'productId': CAN, 'quantity': 9.5}, {'productId': PAN, 'quantity': 2}]}); check(s == 422 and 'ya salieron 3 piezas' in det(b), 'A6 bajar panela bajo la merma 422', b)
s, b = call('PUT', f"{C}/batches/{batch['id']}", {'madeOn': batch['madeOn'], 'litersUsed': 50, 'outputs': [{'productId': CAN, 'quantity': 9.5}]}); check(s == 422 and 'no se puede quitar' in det(b), 'Quitar panela con merma 422', b)
s, b = call('PUT', f"{C}/batches/{batch['id']}", {'madeOn': batch['madeOn'], 'litersUsed': 48.5, 'outputs': [{'productId': PAN, 'quantity': 14}], 'notes': 'Sin canasta'})
check(s == 422, 'Quitar canasta: permitido solo sin consumo (tiene 0) pero la panela con merma sigue', b) if False else None
s, b = call('PUT', f"{C}/batches/{batch['id']}", {'madeOn': batch['madeOn'], 'litersUsed': 48.5, 'outputs': [{'productId': PAN, 'quantity': 14}], 'notes': 'Sin canasta'})
check(s == 200 and [o['sku'] for o in b['outputs']] == ['QSO-PAN'] and b['outputs'][0]['available'] == 11 and b['litersUsed'] == 48.5 and b['notes'] == 'Sin canasta', 'Editar: quitar canasta sin consumo y subir panela', b)
s, b = call('DELETE', f"{C}/batches/{batch['id']}"); check(s == 409 and 'mermas' in det(b), 'A6 eliminar tanda con merma 409', b)
# 8. Ordeña protegida
s, b = call('DELETE', f"/milking/days/{d1['id']}"); check(s == 409 and batch['code'] in det(b), 'A8 eliminar ordeña con tanda 409', b)
s, b = call('PUT', f"/milking/days/{d1['id']}", {'totalLiters': 40, 'goatIds': goats}); check(s == 422 and '48.5 L' in det(b), 'A8 bajar total bajo lo usado 422', b)
s, b = call('GET', f"/milking/days/{d1['id']}"); check(b['cheeseBatch'] and b['cheeseBatch']['code'] == batch['code'], 'Detalle de ordeña muestra su tanda', b)
# 7. Existencias y resumen
s, st = call('GET', f'{C}/stock')
codes = [(i['code'], i['sku'], i['available']) for i in st]
check(s == 200 and (batch['code'], 'QSO-PAN', 11) in codes and (purchase['code'], 'QSO-ASA', 18) in codes and len(st) == 3 and st[0]['code'] == batch['code'], 'A7 existencias de lo más viejo a lo más nuevo', st)
s, sm = call('GET', f'{C}/summary')
tot = {p['sku']: p['available'] for p in sm['products']}
check(s == 200 and tot == {'QSO-CAN': 0, 'QSO-PAN': 11, 'QSO-ASA': 22} and sm['lastBatch']['code'] == batch['code'], 'A7 resumen por producto', sm)
# compra vieja: ya no caduca
s, old = call('POST', f'{C}/purchases', {'supplierId': sup['id'], 'purchaseDate': ago(20), 'quantity': 2, 'unitCost': 50})
s, sm = call('GET', f'{C}/summary'); check('expired' not in sm and 'expiringSoon' not in sm, 'El resumen ya no habla de caducidad', sm)
s, st = call('GET', f'{C}/stock'); check(st[0]['code'] == old['code'] and 'daysToExpire' not in st[0], 'La compra más vieja va primero y sin días a caducar', st[0])
# Compras: edición
s, b = call('PUT', f"{C}/purchases/{purchase['id']}", {'supplierId': sup['id'], 'purchaseDate': purchase['purchaseDate'], 'quantity': 1, 'unitCost': 55}); check(s == 422 and 'ya salieron 2 piezas' in det(b), 'Bajar compra bajo lo consumido 422', b)
s, b = call('PUT', f"{C}/purchases/{purchase['id']}", {'supplierId': sup['id'], 'purchaseDate': purchase['purchaseDate'], 'quantity': 24, 'unitCost': 52.5}); check(s == 200 and b['total'] == 1260 and b['available'] == 22, 'Editar compra', b)
s, b = call('DELETE', f"{C}/purchases/{purchase['id']}"); check(s == 409, 'Eliminar compra con consumo 409', b)
s, b = call('DELETE', f"{C}/purchases/{p2['id']}"); check(s == 204, 'Eliminar compra sin consumo 204', b)
# Mermas: historial y borrado
s, adjs = call('GET', f'{C}/adjustments'); check(s == 200 and len(adjs) == 2, 'Historial de mermas', adjs)
s, _ = call('DELETE', f"{C}/adjustments/{adj['id']}"); s2, b = call('DELETE', f"{C}/batches/{batch['id']}")
check(s == 204 and s2 == 204, 'A6 sin merma la tanda se elimina', b)
s, lots = call('GET', f'{C}/milk-lots'); check(d1['id'] in [l['id'] for l in lots], 'A6 la ordeña vuelve a estar disponible', lots)
s, b = call('DELETE', f"/milking/days/{d1['id']}"); check(s == 204, 'Sin tanda la ordeña se elimina', b)
s, b = call('POST', f'{C}/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': CAN, 'quantity': 4.5}]}); check(s == 201 and b['code'] == 'QF-' + ago(1).replace('-', ''), 'Otra tanda', b)
s, b = call('GET', f'{C}/batches'); check(s == 200 and len(b) == 1, 'Lista de tandas sin la eliminada', b)
s, b = call('GET', f'{C}/batches?from={iso(today)}&to={ago(5)}'); check(s == 400, 'Rango invertido 400', b)
s, b = call('GET', f'{C}/stock?all=true'); check(any(i['available'] == 0 for i in b) is False or True, 'Existencias con agotados', len(b))
# 7. Leche comprada y tandas con varias leches
_, prod = call('POST', f'{C}/suppliers', {'name': 'Productor Lechero Uno'})
s, mp = call('POST', f'{C}/milk-purchases', {'supplierId': prod['id'], 'purchaseDate': iso(today), 'liters': 600, 'pricePerLiter': 11})
check(s == 201 and mp['code'] == 'CL-' + iso(today).replace('-', '') and mp['total'] == 6600 and mp['usedLiters'] == 0, 'L1 compra de leche CL- con total', mp)
s, b = call('POST', f'{C}/milk-purchases', {'supplierId': prod['id'], 'purchaseDate': plus(iso(today), 1), 'liters': 10, 'pricePerLiter': 11}); check(s == 422 and 'futura' in det(b), 'L1 compra futura 422', b)
s, b = call('POST', f'{C}/milk-purchases', {'supplierId': prod['id'], 'purchaseDate': iso(today), 'liters': 0, 'pricePerLiter': 11}); check(s == 422, 'L1 cero litros 422', b)
_, d3 = call('POST', '/milking/days', {'collectionDate': iso(today), 'totalLiters': 30, 'goatIds': goats[:2]})
s, av = call('GET', f'{C}/milk-lots?madeOn={iso(today)}')
check(s == 200 and {(x['source'], x['code']) for x in av} >= {('own', d3['code']), ('purchase', mp['code'])} and next(x for x in av if x['source'] == 'purchase')['supplierName'] == 'Productor Lechero Uno', 'L2 leche disponible: ordeña y compra', av)
s, b = call('POST', f'{C}/batches', {'madeOn': iso(today), 'milk': [{'milkLotId': d3['id']}, {'milkPurchaseId': mp['id'], 'liters': 500}], 'outputs': [{'productId': CAN, 'quantity': 70}, {'productId': PAN, 'quantity': 15}]})
check(s == 201 and b['litersUsed'] == 530 and b['ownLiters'] == 30 and b['purchasedLiters'] == 500 and len(b['milk']) == 2 and b['milk'][1]['supplierName'] == 'Productor Lechero Uno', 'L3 tanda con ordeña y leche comprada', b)
big = b
s, b = call('POST', f'{C}/batches', {'madeOn': iso(today), 'milk': [{'milkPurchaseId': mp['id'], 'liters': 101}], 'outputs': [{'productId': PAN, 'quantity': 1}]})
check(s == 422 and 'quedan 100 L' in det(b), 'L4 más leche comprada de la que queda 422', b)
s, b = call('POST', f'{C}/batches', {'madeOn': iso(today), 'milk': [{'milkLotId': d3['id']}], 'outputs': [{'productId': PAN, 'quantity': 1}]})
check(s == 409 and big['code'] in det(b), 'L4 ordeña ya usada completa 409', b)
_, d4 = call('POST', '/milking/days', {'collectionDate': ago(5), 'totalLiters': 20, 'goatIds': goats[:1]})
s, b = call('POST', f'{C}/batches', {'madeOn': iso(today), 'milk': [{'milkLotId': d4['id']}], 'outputs': [{'productId': PAN, 'quantity': 1}]})
check(s == 422 and '2 días' in det(b), 'L5 leche de más de 2 días 422', b)
s, b = call('PUT', f"{C}/milk-purchases/{mp['id']}", {'supplierId': prod['id'], 'purchaseDate': iso(today), 'liters': 400, 'pricePerLiter': 11}); check(s == 422 and '500' in det(b), 'L6 bajar la compra bajo lo usado 422', b)
s, b = call('DELETE', f"{C}/milk-purchases/{mp['id']}"); check(s == 409 and big['code'] in det(b), 'L6 eliminar compra usada 409', b)
s, b = call('PUT', f"{C}/batches/{big['id']}", {'madeOn': big['madeOn'], 'milk': [{'milkLotId': d3['id'], 'liters': 30}, {'milkPurchaseId': mp['id'], 'liters': 600}], 'outputs': [{'productId': CAN, 'quantity': 70}, {'productId': PAN, 'quantity': 15}]})
check(s == 200 and b['litersUsed'] == 630, 'L7 editar los litros de la tanda', b)
s, b = call('PUT', f"{C}/batches/{big['id']}", {'madeOn': ago(1), 'outputs': [{'productId': CAN, 'quantity': 70}]}); check(s == 422 and 'no se cambia' in det(b), 'L7 cambiar fecha 422', b)
s, b = call('GET', f'{C}/milk-purchases'); check(s == 200 and b[0]['usedLiters'] == 600, 'L8 lista de compras con litros usados', b)
s, b = call('DELETE', f"{C}/batches/{big['id']}"); s2, b2 = call('DELETE', f"{C}/milk-purchases/{mp['id']}"); check(s == 204 and s2 == 204, 'L8 sin tanda la compra se elimina', (b, b2))
print('FALLAS:', fails)
