"""Configuración común de las pruebas. Todo se puede cambiar con variables de entorno.

API_URL   API de pruebas (por omisión http://127.0.0.1:5080/api, la que arranca tests/levantar-api.sh).
WEB_URL   Página servida con «vite preview» que reenvía /api a la API de pruebas (por omisión https://localhost:4173).
CHROME_PATH  Navegador para Playwright (si no, el Chromium de Playwright).
PGHOST, PGPORT, PGUSER, PGPASSWORD  Conexión de psql a la base de pruebas.
"""
import os
import subprocess

API = os.environ.get('API_URL', 'http://127.0.0.1:5080/api')
BASE = os.environ.get('WEB_URL', 'https://localhost:4173')
CHROME = {'executable_path': os.environ['CHROME_PATH']} if os.environ.get('CHROME_PATH') else {}


def psql(db, query):
    """Consulta directa a la base de pruebas (para revisar lo que la API guardó)."""
    return subprocess.run(['psql', '-X', '-d', db, '-tAc', query], capture_output=True, text=True)
