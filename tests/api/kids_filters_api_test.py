import config
import apiauth
import json, datetime, urllib.request, urllib.error, subprocess, sys
DB = sys.argv[1]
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

_, cat = call('GET', '/herd/catalog'); br = {(b['speciesId'], b['name']): b['id'] for b in cat['breeds']}
_, doe = call('POST', '/herd/animals', {'visualTag': 'K-DOE', 'name': 'Canela', 'speciesId': 2, 'breedId': br[(2, 'Alpina')], 'sex': 'F', 'birthDate': '2022-01-01'})
_, doe2 = call('POST', '/herd/animals', {'visualTag': 'K-NUB', 'speciesId': 2, 'breedId': br[(2, 'Nubia')], 'sex': 'F', 'birthDate': '2022-01-01'})
_, cow = call('POST', '/herd/animals', {'visualTag': 'K-COW', 'name': 'Lola', 'speciesId': 1, 'breedId': br[(1, 'Charolais')], 'sex': 'F', 'birthDate': '2020-01-01'})
call('POST', '/reproduction/births', {'damId': doe['id'], 'birthDate': ago(45), 'offspring': [{'visualTag': 'K-M45', 'sex': 'M', 'birthWeightKg': 3.5}, {'visualTag': 'K-F45', 'sex': 'F'}]})
call('POST', '/reproduction/births', {'damId': doe2['id'], 'birthDate': ago(20), 'offspring': [{'visualTag': 'K-M20', 'sex': 'M'}]})
call('POST', '/reproduction/births', {'damId': cow['id'], 'birthDate': ago(100), 'offspring': [{'visualTag': 'K-BEC', 'sex': 'M'}]})
s, kids = call('GET', '/herd/kid-sale-candidates'); by = {k['visualTag']: k for k in kids}
check(s == 200 and set(by) == {'K-M45', 'K-M20'}, 'C1 solo cabritos machos (sin hembras ni becerros)', kids)
check(by['K-M45']['reachedSaleTarget'] and by['K-M45']['ageDays'] == 45 and by['K-M45']['lastWeightKg'] == 3.5 and by['K-M45']['damTag'] == 'K-DOE' and by['K-M45']['breedName'] == 'Alpina', 'C1 a los 45 días está listo', by['K-M45'])
check(not by['K-M20']['reachedSaleTarget'], 'C1 a los 20 días aún no', by['K-M20'])
call('POST', f"/herd/animals/{by['K-M20']['animalId']}/weights", {'weighedOn': iso(today), 'weightKg': 8.2})
s, kids = call('GET', '/herd/kid-sale-candidates'); check(next(k for k in kids if k['visualTag'] == 'K-M20')['reachedSaleTarget'], 'C2 con 8 kg pesados ya está listo', kids)
# Filtros de partos
s, b = call('GET', '/reproduction/births?q=canela'); check(s == 200 and [x['damTag'] for x in b] == ['K-DOE'] and b[0]['damName'] == 'Canela' and b[0]['damBreedName'] == 'Alpina', 'P1 buscar madre por nombre', b)
s, b = call('GET', '/reproduction/births?q=k-nub'); check([x['damTag'] for x in b] == ['K-NUB'], 'P1 buscar madre por arete', b)
s, b = call('GET', '/reproduction/births?speciesId=1'); check([x['damTag'] for x in b] == ['K-COW'], 'P2 solo vacas', b)
s, b = call('GET', f"/reproduction/births?speciesId=2&breedId={br[(2, 'Nubia')]}"); check([x['damTag'] for x in b] == ['K-NUB'], 'P3 chivas nubias', b)
s, b = call('GET', f"/reproduction/births?from={ago(50)}&to={ago(30)}"); check([x['damTag'] for x in b] == ['K-DOE'], 'P4 rango de fechas', b)
print('FALLAS:', fails)
