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

_, cat = call('GET', '/herd/catalog')
bov = next(b for b in cat['breeds'] if b['name'] == 'Limousin'); bov2 = next(b for b in cat['breeds'] if b['name'] == 'Charbray')
cap = next(b for b in cat['breeds'] if b['name'] == 'Saanen')
def animal(tag, sp, sex, born='2020-01-01', sire=False):
    s, a = call('POST', '/herd/animals', {'visualTag': tag, 'speciesId': sp, 'breedId': bov['id'] if sp == 1 else cap['id'], 'sex': sex, 'birthDate': born, 'isSire': sire}); return s, a

# Sementales
_, vaca = animal('VACA-1', 1, 'F'); _, vaca2 = animal('VACA-2', 1, 'F'); _, toro = animal('TORO-1', 1, 'M', sire=True)
_, torito = animal('TORITO-1', 1, 'M'); _, cabra = animal('CABRA-1', 2, 'F'); _, macho = animal('MACHO-1', 2, 'M', sire=True)
check(toro['isSire'] is True and torito['isSire'] is False, 'S1 casilla de semental en el alta', (toro.get('isSire'), torito.get('isSire')))
s, b = animal('VACA-X', 1, 'F', sire=True); check(s == 400 and 'macho' in b['detail'], 'S2 una hembra no puede ser semental 400', b)
s, sires = call('GET', '/herd/animals?sire=true&pageSize=50')
check(s == 200 and sorted(a['visualTag'] for a in sires['items']) == ['MACHO-1', 'TORO-1'], 'S3 listado solo de sementales', [a['visualTag'] for a in sires['items']])
s, upd = call('PUT', f"/herd/animals/{torito['id']}", {'visualTag': 'TORITO-1', 'breedId': bov['id'], 'sex': 'M', 'birthDate': '2020-01-01', 'isSire': True})
check(s == 200 and upd['isSire'] is True, 'S4 marcar semental al editar', upd.get('isSire') if upd else upd)

# Empadre y diagnóstico ya no existen
for path, method in [('/reproduction/females', 'GET'), ('/reproduction/empadres', 'POST'), ('/reproduction/breedings', 'GET')]:
    s, _ = call(method, path, {} if method == 'POST' else None)
    check(s in (404, 405), f'E1 {method} {path} ya no existe', s)

P = '/reproduction'
# Parto con semental elegido
s, b = call('POST', f'{P}/births', {'damId': vaca['id'], 'sireId': macho['id'], 'birthDate': ago(15), 'offspring': [{'visualTag': 'X1', 'sex': 'M'}]})
check(s == 422 and 'misma especie' in b['detail'], 'P1 padre de otra especie 422', b)
s, b = call('POST', f'{P}/births', {'damId': vaca['id'], 'sireId': vaca2['id'], 'birthDate': ago(15), 'offspring': [{'visualTag': 'X1', 'sex': 'M'}]})
check(s == 422 and 'no es macho' in b['detail'], 'P1 padre hembra 422', b)
s, b = call('POST', f'{P}/births', {'damId': vaca['id'], 'birthDate': ago(15), 'offspring': [{'visualTag': 'BEC-1', 'sex': 'M'}, {'visualTag': 'TORO-1', 'sex': 'F'}]})
s2, bl = call('GET', f'{P}/births'); s3, al = call('GET', '/herd/animals?search=BEC-1')
check(s == 409 and 'Cría 2' in b['detail'] and bl == [] and al['total'] == 0, 'P2 arete repetido 409 sin crear nada', (s, b, len(bl), al['total']))
s, birth = call('POST', f'{P}/births', {'damId': vaca['id'], 'sireId': toro['id'], 'birthDate': ago(15), 'stillbornCount': 1, 'complications': '  ',
    'offspring': [{'visualTag': 'bec-301', 'sex': 'M', 'birthWeightKg': 38.5}, {'visualTag': 'BEC-302', 'sex': 'F', 'breedId': bov2['id']}]})
check(s == 201 and birth['offspringCount'] == 2 and birth['stillbornCount'] == 1 and birth['sireTag'] == 'TORO-1' and birth['complications'] is None, 'P3 parto con semental; complicaciones vacías quedan nulas', birth)
s, c1 = call('GET', f"/herd/animals/{birth['offspring'][0]['animalId']}")
check(c1['dam']['visualTag'] == 'VACA-1' and c1['sire']['visualTag'] == 'TORO-1' and c1['productionStage'] == 'calf' and c1['birthWeightKg'] == 38.5, 'P3 cría con madre, padre y etapa', c1)
s, c2 = call('GET', f"/herd/animals/{birth['offspring'][1]['animalId']}")
check(c2['birthWeightKg'] is None and c2['breedName'] == 'Charbray', 'P4 cría sin peso al nacer: queda pendiente', c2)
s, b7 = call('POST', f'{P}/births', {'damId': vaca2['id'], 'birthDate': ago(2), 'offspring': [{'visualTag': 'BEC-400', 'sex': 'M'}]})
check(s == 201 and b7['sireId'] is None and b7['sireTag'] is None, 'P5 parto sin padre: desconocido', b7)
s, bc = call('POST', f'{P}/births', {'damId': cabra['id'], 'sireId': macho['id'], 'birthDate': ago(1), 'offspring': [{'visualTag': 'CAB-K1', 'sex': 'F'}]})
check(s == 201 and bc['offspring'][0]['visualTag'] == 'CAB-K1', 'P6 parto caprino con semental', bc)
s, k = call('GET', f"/herd/animals/{bc['offspring'][0]['animalId']}"); check(k['productionStage'] == 'kid', 'P6 cría caprina en etapa kid', k.get('productionStage'))
call('POST', f"/herd/animals/{vaca2['id']}/exit", {'status': 'sold', 'exitDate': iso(today)})
s, b = call('POST', f'{P}/births', {'damId': vaca2['id'], 'birthDate': iso(today), 'offspring': [{'visualTag': 'Y', 'sex': 'M'}]}); check(s == 409, 'P7 madre inactiva 409', b)
s, b = call('POST', f'{P}/births', {'damId': toro['id'], 'birthDate': iso(today), 'offspring': [{'visualTag': 'X', 'sex': 'M'}]}); check(s == 422, 'P7 parto de un macho 422', b)
s, b = call('POST', f'{P}/births', {'damId': vaca['id'], 'birthDate': iso(today + datetime.timedelta(days=1)), 'offspring': [{'visualTag': 'Z', 'sex': 'M'}]}); check(s == 422, 'P7 fecha futura 422', b)
s, b = call('POST', f'{P}/births', {'damId': vaca['id'], 'birthDate': ago(1), 'offspring': []}); check(s == 400, 'P7 parto sin crías 400', b)
s, bl = call('GET', f"{P}/births?damId={vaca['id']}"); check(len(bl) == 1 and bl[0]['sireName'] is None, 'P8 listado de partos por madre', bl)
s, b = call('GET', f"{P}/births?from={iso(today)}&to=2020-01-01"); check(s == 400, 'P8 rango invertido 400', b)
print('FALLAS:', fails)
