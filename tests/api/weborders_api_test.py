import config
import apiauth
import json, datetime, urllib.request, urllib.error, subprocess, sys
R = config.API; DB = sys.argv[1]
today = datetime.date.today(); iso = lambda d: d.isoformat(); ago = lambda n: iso(today - datetime.timedelta(days=n)); ahead = lambda n: iso(today + datetime.timedelta(days=n))
fails = 0
anon = urllib.request.build_opener()
def call(method, path, body=None, public=False, headers=None):
    h = {'Content-Type': 'application/json', **(headers or {})}
    req = urllib.request.Request(R + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers=h)
    try:
        with (anon.open(req) if public else urllib.request.urlopen(req)) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: return e.code, (json.loads(raw) if raw else None)
        except Exception: return e.code, raw.decode()
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {str(extra)[:300]}' if not cond else '')); fails += 0 if cond else 1
det = lambda b: (b or {}).get('detail', '') if isinstance(b, dict) else str(b)
def sql(q): return config.psql(DB, q).stdout.strip()
ipn = [0]
def pub(method, path, body=None):
    ipn[0] += 1
    return call(method, path, body, public=True, headers={'X-Forwarded-For': f'10.0.0.{ipn[0]}'})
base = lambda **kw: {'customerName': 'Laura Gómez', 'phone': '866 123 4567', 'deliveryType': 'pickup', 'items': [{'sku': 'QSO-PAN', 'quantity': 2}], **kw}

# Existencias: una tanda con canasta (piezas) y panela
_, cb = call('POST', '/herd/breeds', {'speciesId': 2, 'name': 'Criolla', 'purpose': 'milk'})
_, g = call('POST', '/herd/animals', {'visualTag': 'CAB-1', 'speciesId': 2, 'breedId': cb['id'], 'sex': 'F', 'birthDate': '2021-01-01'})
call('POST', '/reproduction/births', {'damId': g['id'], 'birthDate': '2024-03-01', 'stillbornCount': 1})
_, d1 = call('POST', '/milking/days', {'collectionDate': ago(1), 'totalLiters': 100, 'goatIds': [g['id']]})
_, cat = call('GET', '/cheese/catalog'); own = {p['sku']: p['id'] for p in cat['ownCheeses']}
s, batch = call('POST', '/cheese/batches', {'milkLotId': d1['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 12, 'pieces': 3}, {'productId': own['QSO-PAN'], 'quantity': 6}]})
check(s == 201, 'Tanda de apoyo', batch)

# Reglas públicas
s, rules = pub('GET', '/public/cheese-orders/rules')
check(s == 200 and rules['maxDaysAhead'] == 30 and 'immediateMaxKg' not in rules and rules['deliveryCities'] == ['Monclova', 'Frontera'] and {p['sku'] for p in rules['products']} == {'QSO-CAN', 'QSO-PAN', 'QSO-ASA'}, 'W1 reglas sin sesión', rules)
s, b = call('GET', '/web-orders', public=True); check(s == 401, 'W2 la bandeja pide sesión', b)

# Validaciones
s, b = pub('POST', '/public/cheese-orders', base(customerName=' ')); check(s == 400, 'W3 sin nombre', b)
s, b = pub('POST', '/public/cheese-orders', base(phone='123')); check(s == 400, 'W3 teléfono corto', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[])); check(s == 400, 'W3 sin quesos', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'GAN-CAB', 'quantity': 1}])); check(s == 400 and 'ganado' in det(b), 'W3 ganado no se pide desde la página', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-PAN', 'quantity': 1.5}])); check(s == 400 and 'piezas enteras' in det(b), 'W3 panela en piezas enteras', b)
s, b = pub('POST', '/public/cheese-orders', base(website='http://spam')); check(s == 400, 'W3 campo trampa', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-CAN', 'quantity': 6}], requestedDate=ahead(31))); check(s == 422, 'W4 fecha a más de 30 días', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-CAN', 'quantity': 6}], requestedDate=ago(1))); check(s == 422, 'W4 fecha pasada', b)
s, b = pub('POST', '/public/cheese-orders', base(deliveryType='delivery', deliveryCity='Monclova', deliveryAddress='Calle 1')); check(s == 422 and 'más de 6 kg' in det(b), 'W5 envío solo con más de 6 kg', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-CAN', 'quantity': 8}], requestedDate=ahead(1), deliveryType='delivery', deliveryCity='Saltillo', deliveryAddress='Calle 1')); check(s == 422 and 'Monclova' in det(b), 'W5 solo Monclova o Frontera', b)

# Pedido chico (≤ 4 kg): 2 panelas + 1.5 kg de canasta = 3.5 kg
s, small = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'qso-pan', 'quantity': 2}, {'sku': 'QSO-CAN', 'quantity': 1.5}], notes='Paso en la tarde'))
check(s == 201 and small['folio'].startswith('SC-') and small['status'] == 'pending' and small['totalKg'] == 3.5 and 'Te confirmamos' in small['message'] and small['lines'][0]['productName'], 'W6 pedido sin fecha, con folio y sus quesos', small)
s, mid = pub('POST', '/public/cheese-orders', base(customerName='Pedro Ruiz', phone='(866) 555-0101', items=[{'sku': 'QSO-CAN', 'quantity': 8}], requestedDate=ahead(1), deliveryType='delivery', deliveryCity='monclova', deliveryAddress='Col. Centro 45'))
check(s == 201 and mid['deliveryCity'] == 'Monclova' and mid['requestedDate'] == ahead(1) and mid['folio'][-3:] == '002', 'W7 pedido mediano con envío y fecha', mid)
s, big = pub('POST', '/public/cheese-orders', base(customerName='Tienda La Esquina', phone='8661110000', items=[{'sku': 'QSO-CAN', 'quantity': 20}]))
check(s == 201 and big['requestedDate'] is None and big['totalKg'] == 20, 'W8 pedido grande sin regla de kilos', big)

# Canasta por piezas
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-PAN', 'pieces': 2}])); check(s == 400, 'W21 panela no va por «pieces»', b)
s, b = pub('POST', '/public/cheese-orders', base(items=[{'sku': 'QSO-CAN', 'pieces': 1, 'quantity': 5}])); check(s == 400, 'W21 canasta: piezas o kilos, no ambos', b)
s, pz = pub('POST', '/public/cheese-orders', base(customerName='Piezas', phone='8669990000', items=[{'sku': 'QSO-CAN', 'pieces': 3}]))
check(s == 201 and pz['totalKg'] == 15, 'W21 canasta por piezas: 3 piezas son unos 15 kg', pz)
s, r2 = call('GET', '/public/cheese-orders/rules', public=True); check(next(p for p in r2['products'] if p['sku'] == 'QSO-CAN')['approxPieceKg'] == 5, 'W21 reglas con el peso aproximado de la pieza', r2)

# Consulta pública
s, b = pub('GET', f"/public/cheese-orders/{small['folio'].lower()}?phone=8661234567"); check(s == 200 and b['folio'] == small['folio'], 'W9 consulta por folio y teléfono', b)
s, b = pub('GET', f"/public/cheese-orders/{small['folio']}?phone=8660000000"); check(s == 404, 'W9 teléfono que no coincide', b)

# Bandeja
s, summ = call('GET', '/web-orders/summary'); check(summ == {'pending': 4, 'confirmed': 0, 'dueToday': 0, 'offered': 0}, 'W10 resumen', summ)
s, lst = call('GET', '/web-orders?status=pending'); check(s == 200 and len(lst) == 4 and all(x['lines'] for x in lst) and next(x for x in lst if x['customerName'] == 'Piezas')['lines'][0]['pieces'] == 3, 'W10 lista de recibidos (con piezas)', lst)
sm = next(x for x in lst if x['folio'] == small['folio']); md = next(x for x in lst if x['folio'] == mid['folio']); bg = next(x for x in lst if x['folio'] == big['folio'])
check(sm['total'] == sum(l['total'] for l in sm['lines']) and sm['lines'][0]['kg'] > 0 and 'rule' not in sm and sm['short'] is False and sm['customerNotes'] == 'Paso en la tarde', 'W10 total, sin regla y alcanza', sm)
check(bg['short'] is True and bg['lines'][0]['available'] == 12, 'W10 el grande no alcanza (hay 12 kg)', bg)

s, b = call('POST', f"/web-orders/{sm['id']}/offer", {'offerDate': ahead(1)}); check(s == 409 and 'alcanza' in det(b), 'W22 no se propone si alcanza todo', b)

# Confirmar chico: hay queso, se aparta en un encargo
s, c1 = call('POST', f"/web-orders/{sm['id']}/confirm", {});
check(s == 200 and c1['status'] == 'confirmed' and c1['scheduledDate'] == iso(today) and c1['orderId'] is not None and c1['customerId'] is not None, 'W11 confirmar aparta el queso', c1)
check(sql(f"select order_status from orders where id = {c1['orderId']}") == 'confirmed', 'W11 encargo creado en ventas')
check(sql(f"select legal_name from customers where id = {c1['customerId']}") == 'Laura Gómez', 'W11 cliente creado por teléfono')
s, b = pub('GET', f"/public/cheese-orders/{small['folio']}?phone=866-123-4567"); check(b['status'] == 'confirmed' and 'recoger' in b['message'], 'W11 el cliente ve la confirmación', b)
s, b = call('POST', f"/web-orders/{sm['id']}/confirm", {}); check(s == 409, 'W11 no se confirma dos veces', b)

# Mediano con envío: falta el costo
s, b = call('POST', f"/web-orders/{md['id']}/confirm", {}); check(s == 400 and 'envío' in det(b), 'W12 envío sin costo', b)
s, c2 = call('POST', f"/web-orders/{md['id']}/confirm", {'shippingCost': 150, 'responseNotes': 'Lo llevamos en la mañana'})
check(s == 200 and c2['scheduledDate'] == ahead(1) and c2['shippingCost'] == 150 and c2['orderId'] is not None and c2['total'] == c2['lines'][0]['total'] + 150, 'W12 confirmar con envío cotizado', c2)
# Grande: no alcanza (12 kg de canasta menos 9.5 apartados = 2.5 kg): se proponen opciones
s, b = call('POST', f"/web-orders/{bg['id']}/offer", {}); check(s == 400 and 'día' in det(b), 'W22 propuesta sin día', b)
s, o = call('POST', f"/web-orders/{bg['id']}/offer", {'offerDate': ahead(3), 'responseNotes': 'El jueves sale tanda'})
check(s == 200 and o['status'] == 'offered' and o['offerDate'] == ahead(3) and o['lines'][0]['offeredQuantity'] == 2.5, 'W22 propuesta con lo que hay', o)
s, b = pub('GET', f"/public/cheese-orders/{big['folio']}?phone=8661110000")
check(b['status'] == 'offered' and b['availableKg'] == 2.5 and b['lines'][0]['available'] == 2.5 and b['offerDate'] == ahead(3) and '2.5 kg de 20 kg' in b['message'], 'W22 el cliente ve las opciones', b)
s, b = pub('POST', f"/public/cheese-orders/{big['folio']}/choice", {'phone': '8660000000', 'choice': 'split'}); check(s == 404, 'W23 elegir con otro teléfono', b)
s, b = pub('POST', f"/public/cheese-orders/{big['folio']}/choice", {'phone': '8661110000', 'choice': 'todo'}); check(s == 400, 'W23 opción inválida', b)
s, ch = pub('POST', f"/public/cheese-orders/{big['folio']}/choice", {'phone': '8661110000', 'choice': 'split'})
check(s == 200 and ch['status'] == 'confirmed' and ch['totalKg'] == 2.5 and ch['originalKg'] == 20 and ch['followUpFolio'] == big['folio'] + '-R' and ch['scheduledDate'] == iso(today) and ch['offerChoice'] == 'split', 'W23 lo que hay ahora y el resto después', ch)
s, rest = pub('GET', f"/public/cheese-orders/{big['folio']}-R?phone=8661110000")
check(s == 200 and rest['status'] == 'confirmed' and rest['totalKg'] == 17.5 and rest['scheduledDate'] == ahead(3) and rest['parentFolio'] == big['folio'], 'W23 el complemento queda para el día propuesto', rest)
s, b = pub('POST', f"/public/cheese-orders/{big['folio']}/choice", {'phone': '8661110000', 'choice': 'later'}); check(s == 409, 'W23 no se elige dos veces', b)
s, bgd = call('GET', f"/web-orders/{bg['id']}"); check(bgd['orderId'] is not None and bgd['followUpFolio'] == big['folio'] + '-R', 'W23 lo de hoy quedó apartado en ventas', bgd)
check(sql(f"select sum(quantity) from order_items where order_id = {bgd['orderId']}") in ('2.500', '2.5', '2.500000'), 'W23 el encargo lleva 2.5 kg')
_, lst2 = call('GET', '/web-orders'); rid_rest = next(x for x in lst2 if x['folio'] == big['folio'] + '-R')
check(rid_rest['parentFolio'] == big['folio'] and rid_rest['orderId'] is None, 'W23 el complemento en la bandeja', rid_rest)

# Piezas: ya no hay canasta → «solo lo que hay» no se puede; «todo junto» sí (desde el panel)
pzd = next(x for x in lst if x['customerName'] == 'Piezas')
s, o = call('POST', f"/web-orders/{pzd['id']}/offer", {'offerDate': ahead(2)}); check(s == 200 and o['lines'][0]['offeredQuantity'] == 0, 'W24 propuesta sin nada disponible', o)
s, b = call('POST', f"/web-orders/{pzd['id']}/choice", {'choice': 'partial'}); check(s == 409 and 'todo junto' in det(b), 'W24 sin queso no hay «solo lo que hay»', b)
s, b = call('POST', f"/web-orders/{pzd['id']}/choice", {'choice': 'later'}); check(s == 200 and b['status'] == 'confirmed' and b['scheduledDate'] == ahead(2) and b['orderId'] is None and b['totalKg'] == 15, 'W24 todo junto el día propuesto', b)

# Solo lo que hay: 6 panelas y hay 4
s, pp = pub('POST', '/public/cheese-orders', base(customerName='Parcial', phone='8664443333', items=[{'sku': 'QSO-PAN', 'quantity': 6}]))
check(s == 201 and pp['folio'].endswith('-005'), 'W25 el consecutivo no cuenta el complemento', pp)
_, lst3 = call('GET', '/web-orders?status=pending'); ppd = next(x for x in lst3 if x['folio'] == pp['folio'])
call('POST', f"/web-orders/{ppd['id']}/offer", {'offerDate': ahead(1)})
s, b = pub('POST', f"/public/cheese-orders/{pp['folio']}/choice", {'phone': '8664443333', 'choice': 'partial'})
check(s == 200 and b['status'] == 'confirmed' and b['totalKg'] == 4 and b['originalKg'] == 6 and b['followUpFolio'] is None and 'Se ajustó' in b['message'], 'W25 solo lo que hay', b)
s, summ = call('GET', '/web-orders/summary'); check(summ == {'pending': 0, 'confirmed': 6, 'dueToday': 3, 'offered': 0}, 'W13 resumen', summ)
bg = rid_rest

# Concluir
s, b = call('POST', f"/web-orders/{sm['id']}/complete", {'handoff': 'shipped', 'paymentMethod': 'cash'}); check(s == 422, 'W14 para recoger no se marca enviado', b)
s, d = call('POST', f"/web-orders/{sm['id']}/complete", {'handoff': 'pickup', 'paymentMethod': 'cash'})
check(s == 200 and d['status'] == 'completed' and d['handoff'] == 'pickup', 'W14 se dejó aquí', d)
check(sql(f"select order_status from orders where id = {d['orderId']}") == 'delivered', 'W14 venta entregada y cobrada')
s, d = call('POST', f"/web-orders/{md['id']}/complete", {'handoff': 'shipped', 'paymentMethod': 'transfer'}); check(s == 200 and d['handoff'] == 'shipped', 'W14 se envió', d)
s, b = call('POST', f"/web-orders/{bg['id']}/complete", {'handoff': 'pickup', 'paymentMethod': 'cash'}); check(s == 409 and 'No alcanza' in det(b), 'W15 sin queso no se concluye (complemento)', b)
s, b = pub('GET', f"/public/cheese-orders/{mid['folio']}?phone=8665550101"); check(b['statusLabel'] == 'Enviado', 'W14 el cliente ve «Enviado»', b)

# Canasta por pieza: precio según el peso hasta que el rancho la pesa (W26)
_, rules_now = call('GET', '/public/cheese-orders/rules', public=True)
can_price = next(p for p in rules_now['products'] if p['sku'] == 'QSO-CAN')['unitPrice']
s, b = pub('GET', f"/public/cheese-orders/{pz['folio']}?phone=8669990000")
check(b['pendingWeight'] is True and b['total'] is None and b['lines'][0]['total'] is None and b['lines'][0]['pendingWeight'] is True and 'se decide al pesarla' in b['message'], 'W26 sin pesar: el cliente ve «precio según el peso»', b)
s, b = call('POST', f"/web-orders/{pzd['id']}/complete", {'handoff': 'pickup', 'paymentMethod': 'cash'}); check(s == 400 and 'pesaron las 3 piezas' in det(b), 'W26 no se entrega sin el peso', b)
s, b = call('POST', f"/web-orders/{pzd['id']}/weights", {'weights': [{'productId': own['QSO-CAN'], 'kg': 0}]}); check(s == 422, 'W26 peso en cero', b)
s, b = call('POST', f"/web-orders/{pzd['id']}/weights", {'weights': [{'productId': own['QSO-PAN'], 'kg': 3}]}); check(s == 400, 'W26 solo se pesa la canasta por pieza', b)
s, w = call('POST', f"/web-orders/{pzd['id']}/weights", {'weights': [{'productId': own['QSO-CAN'], 'kg': 14.6}]})
check(s == 200 and w['pendingWeight'] is False and w['totalKg'] == 14.6 and w['lines'][0]['quantity'] == 14.6 and w['lines'][0]['pieces'] == 3, 'W26 peso anotado', w)
s, b = pub('GET', f"/public/cheese-orders/{pz['folio']}?phone=8669990000")
check(b['pendingWeight'] is False and b['total'] == round(14.6 * can_price, 2) and 'Total:' in b['message'], 'W26 el cliente ve cuánto pesó y cuánto cuesta', b)

# Pesar después de apartar: el encargo se ajusta al peso real (W27)
_, d2 = call('POST', '/milking/days', {'collectionDate': iso(today), 'totalLiters': 100, 'goatIds': [g['id']]})
call('POST', '/cheese/batches', {'milkLotId': d2['id'], 'outputs': [{'productId': own['QSO-CAN'], 'quantity': 30, 'pieces': 6}]})
s, p2 = pub('POST', '/public/cheese-orders', base(customerName='Peso Después', phone='8661212121', items=[{'sku': 'QSO-CAN', 'pieces': 2}]))
_, l2 = call('GET', '/web-orders?status=pending'); p2d = next(x for x in l2 if x['folio'] == p2['folio'])
s, c2 = call('POST', f"/web-orders/{p2d['id']}/confirm", {}); check(s == 200 and c2['orderId'] and c2['pendingWeight'] is True, 'W27 confirmado y apartado sin pesar', c2)
check(sql(f"select sum(quantity) from order_items where order_id = {c2['orderId']} and deleted_at is null").startswith('10'), 'W27 el encargo aparta el estimado (10 kg)')
s, w2 = call('POST', f"/web-orders/{p2d['id']}/weights", {'weights': [{'productId': own['QSO-CAN'], 'kg': 9.4}]})
check(s == 200 and w2['totalKg'] == 9.4 and w2['orderId'] == c2['orderId'], 'W27 peso anotado después', w2)
check(sql(f"select sum(quantity) from order_items where order_id = {c2['orderId']} and deleted_at is null").startswith('9.4'), 'W27 el encargo quedó con el peso real')
s, w3 = call('POST', f"/web-orders/{p2d['id']}/weights", {'weights': [{'productId': own['QSO-CAN'], 'kg': 9.8}]}); check(s == 200 and w3['totalKg'] == 9.8, 'W27 se puede corregir el peso', w3)
s, done = call('POST', f"/web-orders/{p2d['id']}/complete", {'handoff': 'pickup', 'paymentMethod': 'cash'}); check(s == 200 and done['status'] == 'completed', 'W27 se entrega con el peso real', done)
check(sql(f"select sum(quantity) from order_items where order_id = {done['orderId']} and deleted_at is null").startswith('9.8'), 'W27 la venta lleva 9.8 kg')
# Pesar al confirmar
s, p3 = pub('POST', '/public/cheese-orders', base(customerName='Peso Al Confirmar', phone='8663434343', items=[{'sku': 'QSO-CAN', 'pieces': 1}]))
_, l3 = call('GET', '/web-orders?status=pending'); p3d = next(x for x in l3 if x['folio'] == p3['folio'])
s, c3 = call('POST', f"/web-orders/{p3d['id']}/confirm", {'weights': [{'productId': own['QSO-CAN'], 'kg': 4.85}]})
check(s == 200 and c3['pendingWeight'] is False and c3['totalKg'] == 4.85, 'W27 pesado al confirmar', c3)
check(sql(f"select sum(quantity) from order_items where order_id = {c3['orderId']} and deleted_at is null").startswith('4.85'), 'W27 el encargo aparta el peso real')

# Rechazar y cancelar
s, r = pub('POST', '/public/cheese-orders', base(customerName='Ana', phone='8667778888'))
_, lst = call('GET', '/web-orders?status=pending'); rid = lst[0]['id']
s, b = call('POST', f'/web-orders/{rid}/reject', {}); check(s == 400, 'W16 rechazo sin motivo', b)
s, b = call('POST', f'/web-orders/{rid}/reject', {'responseNotes': 'Ya no hay panela hoy'}); check(s == 200 and b['status'] == 'rejected', 'W16 rechazar', b)
s, b = pub('GET', f"/public/cheese-orders/{r['folio']}?phone=8667778888"); check(b['responseNotes'] == 'Ya no hay panela hoy', 'W16 el cliente ve el motivo', b)
s, b = call('POST', f"/web-orders/{bg['id']}/cancel", {'responseNotes': 'Lo canceló por teléfono'}); check(s == 200 and b['status'] == 'cancelled', 'W17 cancelar confirmado', b)
s, b = call('POST', f"/web-orders/{bg['id']}/cancel", {}); check(s == 409, 'W17 ya cerrado', b)
s, b = call('GET', '/web-orders?status=raro'); check(s == 400, 'W18 estado inválido', b)

# Permisos y límite
apiauth.create_user('ordena', ['cowboy']); apiauth.login('ordena', 'Trabajo2026x')
s, b = call('GET', '/web-orders'); check(s == 403, 'W19 ordeñador no ve la bandeja', b)
apiauth.owner()
codes = [call('POST', '/public/cheese-orders', base(phone='abc'), public=True, headers={'X-Forwarded-For': '10.9.9.9'})[0] for _ in range(10)]
check(codes.count(429) >= 2 and codes[0] == 400, 'W20 límite de envíos por IP', codes)
print('\nFALLAS:', fails); sys.exit(1 if fails else 0)
