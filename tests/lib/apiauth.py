import config
"""Sesión para las pruebas de API: instala un manejador que guarda y envía la cookie de sesión.

La cookie es Secure y las pruebas hablan con la API por HTTP local, así que se maneja a mano.
Al importarse entra como dueño (cambiando su contraseña temporal la primera vez).
"""
import json, urllib.request, urllib.error
API = config.API
OWNER = 'dueno'; TEMP = 'Temporal123'; PASSWORD = 'Rancho2026x'

class _Session(urllib.request.BaseHandler):
    cookies = {}
    def http_request(self, req):
        if _Session.cookies:
            req.add_unredirected_header('Cookie', '; '.join(f'{k}={v}' for k, v in _Session.cookies.items()))
        return req
    def http_response(self, req, resp):
        for header in resp.headers.get_all('Set-Cookie') or []:
            name, _, value = header.split(';')[0].partition('=')
            if name.startswith('rsc_session'):
                if value: _Session.cookies[name] = value
                else: _Session.cookies.pop(name, None)
        return resp

urllib.request.install_opener(urllib.request.build_opener(_Session))

def _post(path, body):
    req = urllib.request.Request(API + path, method='POST', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read(); return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read(); return e.code, (json.loads(raw) if raw else None)

def logout():
    _post('/auth/logout', {}); _Session.cookies.clear()

def login(username, password):
    """Entra con otra cuenta; devuelve (status, cuerpo)."""
    _Session.cookies.clear()
    return _post('/auth/login', {'username': username, 'password': password})

def owner():
    """Entra como dueño; la primera vez cambia la contraseña temporal."""
    status, body = login(OWNER, PASSWORD)
    if status != 200:
        status, body = login(OWNER, TEMP)
        assert status == 200, (status, body)
        status, body = _post('/auth/change-password', {'currentPassword': TEMP, 'newPassword': PASSWORD})
    assert status == 200 and not body['mustChangePassword'], (status, body)
    return body

def create_user(username, role_codes, full_name=None, password='Trabajo2026x'):
    """Como dueño: crea una cuenta y le quita la contraseña temporal. Vuelve a dejar la sesión del dueño."""
    owner()
    status, body = _post('/users', {'username': username, 'fullName': full_name or username.title(), 'roleCodes': role_codes, 'password': 'Temporal456'})
    assert status == 201, (status, body)
    assert login(username, 'Temporal456')[0] == 200
    status, body = _post('/auth/change-password', {'currentPassword': 'Temporal456', 'newPassword': password})
    assert status == 200, (status, body)
    owner()
    return password

owner()


def browser_login(context, base, username=OWNER, password=PASSWORD):
    """Deja una sesión en un contexto de Playwright (la cookie queda en el navegador)."""
    response = context.request.post(base + '/api/auth/login', data={'username': username, 'password': password})
    assert response.ok, (response.status, response.text())
