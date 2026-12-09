import config
import apiauth
import json, datetime, urllib.request, urllib.error
# Asistencia del ganado bovino: pasar lista al echarle alimento.
B = 'http://127.0.0.1:5080/api/herd'
today = datetime.date.today(); iso = lambda d: d.isoformat()
fails = 0
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None)
def check(cond, msg, extra=''):
    global fails
    print(('OK   ' if cond else 'FALLA ') + msg + (f'  → {extra}' if not cond and extra else ''))
    fails += 0 if cond else 1

apiauth.owner()
cat = call('GET', '/catalog')[1]
cow_breed = next(b['id'] for b in cat['breeds'] if b['name'] == 'Limousin')
goat_breed = next(b['id'] for b in cat['breeds'] if b['name'] == 'Saanen')
cows = [call('POST', '/animals', {'visualTag': f'AS-{i}', 'speciesId': 1, 'breedId': cow_breed, 'sex': 'F', 'birthDate': '2022-03-01', 'productionStage': 'cow', 'name': f'Vaca {i}'})[1] for i in range(1, 5)]
goat = call('POST', '/animals', {'visualTag': 'AS-CABRA', 'speciesId': 2, 'breedId': goat_breed, 'sex': 'F', 'birthDate': '2022-03-01', 'productionStage': 'dry_doe'})[1]
check(all(c and c.get('id') for c in cows) and goat.get('id'), 'Preparación: 4 vacas y una cabra', (cows, goat))
d1, d2, d3 = iso(today - datetime.timedelta(days=6)), iso(today - datetime.timedelta(days=3)), iso(today)
marks = lambda absent: [{'animalId': c['id'], 'present': c['id'] not in absent} for c in cows]

# A1 pasar lista
s, a1 = call('POST', '/attendance', {'checkDate': d1, 'feed': '4 bultos de pollinaza', 'animals': marks({cows[3]['id']})})
check(s == 201 and a1['present'] == 3 and a1['absent'] == 1 and a1['feed'] == '4 bultos de pollinaza' and a1['animals'][0]['animalId'] == cows[3]['id'], 'A1 pase de lista 201: 3 vinieron, 1 faltó (los que faltaron primero)', a1)
s, b = call('POST', '/attendance', {'checkDate': d1, 'animals': marks(set())})
check(s == 409 and 'Ya hay un pase de lista' in b['detail'], 'A2 mismo día 409', (s, b))
s, b = call('POST', '/attendance', {'checkDate': iso(today + datetime.timedelta(days=1)), 'animals': marks(set())}); check(s == 400, 'A3 fecha futura 400', s)
s, b = call('POST', '/attendance', {'checkDate': d2, 'animals': []}); check(s == 400 and 'al menos un animal' in b['detail'], 'A4 sin animales 400', b)
s, b = call('POST', '/attendance', {'checkDate': d2, 'animals': marks(set()) + [{'animalId': goat['id'], 'present': True}]})
check(s == 422 and 'no es bovino' in b['detail'], 'A5 una cabra 422: la asistencia es solo de bovinos', b)
s, b = call('POST', '/attendance', {'checkDate': d2, 'animals': [{'animalId': cows[0]['id'], 'present': True}, {'animalId': cows[0]['id'], 'present': False}]}); check(s == 400, 'A6 animal repetido 400', s)
s, b = call('POST', '/attendance', {'checkDate': d2, 'animals': [{'animalId': 999999, 'present': True}]}); check(s == 404, 'A7 animal inexistente 404', s)

# Faltas seguidas
s, a2 = call('POST', '/attendance', {'checkDate': d2, 'feed': 'Pacas de avena', 'animals': marks({cows[3]['id'], cows[2]['id']})})
s, missing = call('GET', '/attendance/missing')
m = {x['animalId']: x for x in missing}
check(s == 200 and m[cows[3]['id']]['absences'] == 2 and m[cows[3]['id']]['lastSeen'] is None and m[cows[2]['id']]['absences'] == 1 and m[cows[2]['id']]['lastSeen'] == d1 and missing[0]['animalId'] == cows[3]['id'], 'M1 faltantes: 2 seguidas primero, con la última vez que vino', missing)

# Corregir en su lugar
s, a2b = call('PUT', f"/attendance/{a2['id']}", {'checkDate': d2, 'feed': 'Pacas de avena', 'notes': 'La 3 llegó tarde', 'animals': marks({cows[3]['id']})})
check(s == 200 and a2b['present'] == 3 and a2b['absent'] == 1 and a2b['notes'] == 'La 3 llegó tarde', 'U1 corregir: la 3 sí vino', a2b)
s, a2c = call('PUT', f"/attendance/{a2['id']}", {'checkDate': d2, 'animals': marks({cows[3]['id']})[:3]})
check(s == 200 and len(a2c['animals']) == 3, 'U2 quitar un animal de la lista', a2c)
s, a2d = call('PUT', f"/attendance/{a2['id']}", {'checkDate': d2, 'animals': marks({cows[3]['id']})})
check(s == 200 and len(a2d['animals']) == 4 and a2d['absent'] == 1, 'U3 volver a agregarlo', a2d)
s, b = call('PUT', f"/attendance/{a2['id']}", {'checkDate': d1, 'animals': marks(set())}); check(s == 409, 'U4 cambiar a una fecha que ya tiene lista 409', s)

# Historial del animal y lista
s, hist = call('GET', f"/animals/{cows[3]['id']}/attendance")
check(s == 200 and [h['checkDate'] for h in hist] == [d2, d1] and not any(h['present'] for h in hist), 'H1 historial del animal, del más reciente', hist)
s, page = call('GET', '/attendance')
check(s == 200 and page['total'] == 2 and page['items'][0]['checkDate'] == d2 and page['pageSize'] == 20, 'L1 lista de pases, del más reciente', page)

# Baja del hato: ya no cuenta como faltante y no entra a listas posteriores
call('POST', f"/animals/{cows[3]['id']}/exit", {'status': 'sold', 'exitDate': iso(today - datetime.timedelta(days=1))})
s, missing = call('GET', '/attendance/missing')
check(s == 200 and cows[3]['id'] not in {x['animalId'] for x in missing}, 'B1 vendida: ya no sale en faltantes', missing)
s, b = call('POST', '/attendance', {'checkDate': d3, 'animals': marks(set())})
check(s == 422 and 'salió del hato' in b['detail'], 'B2 no entra a un pase de lista posterior a su baja 422', b)
s, a3 = call('POST', '/attendance', {'checkDate': d3, 'animals': marks(set())[:3]}); check(s == 201, 'B3 pase de lista sin ella 201', a3)

# Permisos: el vaquero pasa lista pero no elimina; quien no ve el hato, nada
apiauth.create_user('vaquero_as', ['cowboy']); apiauth.login('vaquero_as', 'Trabajo2026x')
s, b = call('PUT', f"/attendance/{a3['id']}", {'checkDate': d3, 'animals': marks(set())[:3]}); check(s == 200, 'P1 vaquero corrige 200', s)
s, b = call('DELETE', f"/attendance/{a3['id']}"); check(s == 403, 'P2 vaquero no elimina 403', s)
apiauth.owner(); apiauth.create_user('quesera_as', ['cheesemaker']); apiauth.login('quesera_as', 'Trabajo2026x')
s, b = call('GET', '/attendance'); check(s == 403, 'P3 quesera no ve la asistencia 403', s)
apiauth.owner()
s, b = call('DELETE', f"/attendance/{a3['id']}"); check(s == 204, 'D1 dueño elimina 204', s)
s, page = call('GET', '/attendance'); check(page['total'] == 2, 'D2 ya no aparece', page['total'])
s, b = call('POST', '/attendance', {'checkDate': d3, 'animals': marks(set())[:3]}); check(s == 201, 'D3 se puede volver a pasar lista ese día', (s, b))

# Bitácora
with urllib.request.urlopen('http://127.0.0.1:5080/api/audit?table=attendance_entries') as r: audit = json.loads(r.read())
check(audit['total'] > 0 and any(i['description'] and 'AS-' in i['description'] for i in audit['items']) and any(c['label'] == 'Vino' for i in audit['items'] for c in i['changes']), 'Bitácora: asistencia con el arete y «Vino»', audit['items'][:2])
print('FALLAS:', fails)
