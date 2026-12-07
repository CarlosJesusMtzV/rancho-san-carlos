"""Prueba de estrés: muchos usuarios a la vez contra la API y medición del SLA (tiempo de respuesta).

    python3 tests/estres/estres.py --url https://localhost:5173/api --usuarios 30 --segundos 60 \
        --usuario dueno --clave '...' [--inseguro]

Cada usuario virtual repite, sin pausa, una mezcla de peticiones de lectura (las más usadas: página pública,
tablero, gráficas, bandeja de pedidos, hato y existencias). Al final imprime por ruta: peticiones, errores,
percentiles 50/95/99 y máximo, y si se cumple el SLA (por omisión, el 95 % responde en menos de 2 s).
Guarda el reporte en tests/estres/resultados/. Solo lee: no crea ni cambia datos.
"""
import argparse
import http.cookiejar
import json
import ssl
import statistics
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

RUTAS = [
    ('página: reglas y precios', '/public/cheese-orders/rules', False),
    ('tablero', '/dashboard', True),
    ('gráfica de ordeña (mes)', '/dashboard/charts?group=month&only=milking', True),
    ('gráfica de quesería (semana)', '/dashboard/charts?group=week&only=cheese', True),
    ('pedidos de la página', '/web-orders', True),
    ('animales', '/herd/animals?pageSize=15', True),
    ('existencias de queso', '/cheese/stock', True),
]


def abrir(url, contexto, cookies=None, cuerpo=None):
    manejadores = [urllib.request.HTTPSHandler(context=contexto)]
    if cookies is not None:
        manejadores.append(urllib.request.HTTPCookieProcessor(cookies))
    opener = urllib.request.build_opener(*manejadores)
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    peticion = urllib.request.Request(url, data=datos, method='POST' if datos else 'GET',
                                      headers={'Content-Type': 'application/json', 'Origin': url.split('/api')[0]})
    return opener.open(peticion, timeout=30)


def main():
    parser = argparse.ArgumentParser(description='Prueba de estrés de la API')
    parser.add_argument('--url', default='https://localhost:5173/api')
    parser.add_argument('--usuarios', type=int, default=30)
    parser.add_argument('--segundos', type=int, default=60)
    parser.add_argument('--usuario', default='dueno')
    parser.add_argument('--clave', required=True)
    parser.add_argument('--sla', type=float, default=2.0, help='segundos máximos para el percentil 95')
    parser.add_argument('--inseguro', action='store_true', help='acepta el certificado autofirmado de la instalación local')
    args = parser.parse_args()

    contexto = ssl.create_default_context()
    if args.inseguro:
        contexto.check_hostname = False
        contexto.verify_mode = ssl.CERT_NONE

    cookies = http.cookiejar.CookieJar()
    with abrir(f'{args.url}/auth/login', contexto, cookies, {'username': args.usuario, 'password': args.clave}) as respuesta:
        if respuesta.status != 200:
            raise SystemExit('No se pudo entrar con ese usuario.')

    tiempos = defaultdict(list)
    errores = defaultdict(int)
    candado = threading.Lock()
    fin = time.monotonic() + args.segundos

    def usuario(numero):
        indice = numero
        while time.monotonic() < fin:
            nombre, ruta, sesion = RUTAS[indice % len(RUTAS)]
            indice += 1
            inicio = time.perf_counter()
            try:
                with abrir(args.url + ruta, contexto, cookies if sesion else None) as respuesta:
                    respuesta.read()
                    ok = respuesta.status == 200
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                ok = False
            duracion = time.perf_counter() - inicio
            with candado:
                tiempos[nombre].append(duracion)
                if not ok:
                    errores[nombre] += 1

    print(f'{args.usuarios} usuarios durante {args.segundos} s contra {args.url} …', flush=True)
    hilos = [threading.Thread(target=usuario, args=(n,)) for n in range(args.usuarios)]
    arranque = time.monotonic()
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    total_segundos = time.monotonic() - arranque

    def percentil(valores, p):
        ordenados = sorted(valores)
        return ordenados[min(len(ordenados) - 1, int(round(p / 100 * (len(ordenados) - 1))))]

    lineas = [f'Prueba de estrés · {datetime.now():%Y-%m-%d %H:%M} · {args.usuarios} usuarios · {args.segundos} s · {args.url}', '',
              f"{'Ruta':32} {'Peticiones':>10} {'Errores':>8} {'p50':>8} {'p95':>8} {'p99':>8} {'Máx':>8}"]
    todos, total_errores = [], 0
    for nombre, _, _ in RUTAS:
        valores = tiempos[nombre]
        if not valores:
            continue
        todos += valores
        total_errores += errores[nombre]
        lineas.append(f'{nombre:32} {len(valores):>10} {errores[nombre]:>8} {percentil(valores, 50):>7.3f}s {percentil(valores, 95):>7.3f}s '
                      f'{percentil(valores, 99):>7.3f}s {max(valores):>7.3f}s')
    p95 = percentil(todos, 95)
    lineas += ['', f'Total: {len(todos)} peticiones ({len(todos) / total_segundos:.1f} por segundo), {total_errores} errores '
                   f'({total_errores / max(1, len(todos)) * 100:.2f} %), promedio {statistics.mean(todos):.3f} s, p95 {p95:.3f} s.',
               f"SLA (p95 < {args.sla:g} s y sin errores): {'SE CUMPLE' if p95 < args.sla and total_errores == 0 else 'NO SE CUMPLE'}"]
    reporte = '\n'.join(lineas)
    print(reporte)
    carpeta = Path(__file__).resolve().parent / 'resultados'
    carpeta.mkdir(exist_ok=True)
    (carpeta / f'estres-{datetime.now():%Y%m%d-%H%M%S}.txt').write_text(reporte + '\n', encoding='utf-8')
    raise SystemExit(0 if p95 < args.sla and total_errores == 0 else 1)


if __name__ == '__main__':
    main()
