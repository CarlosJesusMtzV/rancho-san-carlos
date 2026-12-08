# Primeros pasos en Windows

Dos formas de ver el proyecto. Empieza por la A: es la más rápida y basta para trabajar en el sitio y el panel.

## Programas

| Programa | Para qué | Necesario para |
| --- | --- | --- |
| [Git for Windows](https://git-scm.com/download/win) | Control de versiones y la terminal **Git Bash** (incluye OpenSSL) | A y B |
| [Node.js 22 LTS](https://nodejs.org/) | Correr el frontend | A |
| [Visual Studio Code](https://code.visualstudio.com/) con la extensión **Vue - Official** | Editar | A y B |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) (con WSL 2) | PostgreSQL, backend y frontend en contenedores | B |
| [Python 3](https://www.python.org/downloads/) (marcar «Add python.exe to PATH») | Script de arranque | B |
| [.NET SDK 10](https://dotnet.microsoft.com/download) y extensión **C# Dev Kit** | Compilar el backend fuera de Docker | Opcional |

## A. Solo el frontend (5 minutos)

Sirve para ver el sitio público y el diseño del panel. Las pantallas del panel necesitan la API: sin ella muestran que no hay conexión. Para probar los módulos usa la opción B.

```bash
cd /c/rancho-san-carlos-proyecto/rancho-san-carlos/frontend
npm install
npm run dev
```

Abre https://localhost:5173 (sitio público) y https://localhost:5173/panel (sistema). El navegador avisará del certificado local: elige «Avanzado» y «Continuar». Cada vez que guardes un archivo la página se actualiza sola.

## B. Proyecto completo con Docker

Con Docker Desktop abierto, desde **Git Bash**:

```bash
cd /c/rancho-san-carlos-proyecto/rancho-san-carlos
python scripts/setup-dev.py --project-name tecnm-rancho-san-carlos
```

En Windows se usa `python` en lugar de `bash scripts/setup-dev.sh`, porque ese script busca `python3` y Windows suele instalarlo como `python`.

Al terminar, el script muestra el **usuario y la contraseña temporal del dueño** (también quedan en `.env`, que no se sube a Git). Entra en https://localhost:5173/panel, cambia la contraseña y crea las cuentas de los demás en **Usuarios**.

| Rol | Negocio | Qué hace |
| --- | --- | --- |
| Dueño | General | Todo, y administra usuarios |
| Administrador ganadero | Ganadería | Hato, sanidad, reproducción, ordeña, matanza y venta de ganado, con pagos |
| Vaquero | Ganadería | Captura animales, sanidad, reproducción, ordeña y matanza; no elimina ni ve pagos |
| Supervisor de ordeña | Ganadería | Registra y corrige las ordeñas |
| Administrador de quesería | Quesería | Tandas, compras de asadero, existencias y venta de queso, con pagos |
| Quesero | Quesería | Registra tandas y mermas |
| Vendedor de queso | Quesería | Vende y entrega queso |

| Servicio | Dirección |
| --- | --- |
| Sitio y panel | https://localhost:5173 |
| API | https://localhost:7001/api/health |
| PostgreSQL | Solo dentro de Docker |

Consultar la base:

```bash
docker compose exec db psql -U tecnm_app -d tecnm_template
```

Dentro de `psql`: `\dt` lista las tablas, `\dv` las vistas, `SELECT * FROM products;` muestra el catálogo y `\q` sale.

`database.sql` solo se ejecuta la primera vez. Si ya habías creado la base antes, aplica una vez, en orden, las migraciones que te falten (`docs/migrations/`, lista en `specs/database.spec.md`):

```bash
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-11-01-sanidad.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-11-02-reproduccion.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-11-03-ordena.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-13-04-queseria.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-13-05-matanza.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-13-06-ventas.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-16-07-acceso.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-16-08-limpieza-tablas.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-19-09-empadre-razas-situaciones.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-30-10-nombre-senas-razas.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-30-11-sin-empadre-sementales.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-12-01-12-leche-comprada-piezas.sql
```

La migración 08 quita 7 tablas que no se usaban (equipo, vehículos e instalaciones) y se detiene si alguna tiene datos. La migración 09 cambia la monta por empadre, fija el propósito de la raza y siembra razas y situaciones; se detiene si ya hay razas, situaciones o empadres. La migración 10 agrega nombre y señas al animal y las razas Charolais, Beefmaster, Angus y Cruza. La migración 11 quita el empadre y el diagnóstico de preñez (conserva el padre de los partos ya registrados) y agrega la casilla de semental. La migración 12 agrega las compras de leche de cabra y la leche de cada tanda (las tandas ya registradas conservan su ordeña), las piezas en la venta de queso, los cabritos para venta y el tipo de evento «Vitaminas», y quita el laboratorio (se detiene si tiene pruebas).

Para cargar el ganado real del rancho y los datos de ejemplo (cabras, sanidad, matanza, quesería y ventas) sigue [`docs/carga-ganado-real.md`](carga-ganado-real.md).

Para dejarlo funcionando en el servidor Debian y publicarlo con Cloudflare Tunnel sigue [`docs/servidor-debian.md`](servidor-debian.md).

Después de la migración 07 vuelve a correr `python scripts/setup-dev.py` con tu mismo `--project-name`: reconstruye la API, genera la contraseña temporal del dueño y la muestra al final.

Para empezar de cero con otro volumen usa otro nombre de proyecto:

```bash
python scripts/setup-dev.py --project-name tecnm-rancho-prueba --frontend-port 5180 --backend-port 7010
```

Detener: `docker compose stop`. Volver a arrancar: `docker compose up -d --wait`.

## Seguridad

- El script de arranque guarda los puertos y una contraseña de PostgreSQL generada al azar en `.env`. Ese archivo es solo de tu equipo: **nunca lo subas**.
- `--project-name tecnm-rancho-san-carlos` (siempre empieza con `tecnm-`) separa contenedores y volumen de otros proyectos con la misma plantilla. Usa siempre el mismo nombre para conservar tus datos.
- Si un puerto está ocupado, el script lo avisa antes de construir o arrancar.
- No subas secretos, credenciales, datos personales, `.env`, llaves o certificados TLS (`.docker/certs/`) ni respaldos de la base. `.gitignore` ya los excluye; no lo fuerces con `git add -f`.
- Para documentar configuración usa los `.env.example` saneados, con valores vacíos o de ejemplo.
- Antes de cada `git push`, revisa con `git status` que no aparezca ninguno de esos archivos.

## Guardar el trabajo en Git

```bash
cd /c/rancho-san-carlos-proyecto/rancho-san-carlos
git init
git add .
git commit -m "Base del proyecto Rancho San Carlos"
```

Después crea un repositorio vacío en GitHub y sigue las instrucciones de «push an existing repository».

## Cómo seguir

1. Lee `specs/domain.spec.md`: reglas del negocio y orden de módulos.
2. El módulo **Hato** ya está hecho: con Docker abre https://localhost:5173/panel/hato, las razas ya vienen cargadas en «Razas y situaciones»; registra los animales. Sin Docker las pantallas cargan pero muestran que no hay conexión con la API.
3. **Sanidad** también: en https://localhost:5173/panel/sanidad registra primero los medicamentos y su almacén (compras por envase, sacar y «se acabó»); la visita del veterinario se registra en un solo formulario, eligiendo quién vino de la lista de **Veterinarios** (o «Otro»), junto con lo que atendió. Lo que hace el rancho (vacunas, baños repelentes, Bolfo, vitaminas) se registra como evento.
4. **Reproducción** en https://localhost:5173/panel/reproduccion: los partos, con buscador de madre y filtros por especie, raza y fecha. Para elegir al padre, marca antes al macho como «Es semental» en su ficha. Los cabritos machos listos para venta (40 días u 8 kg) están en **Hato → Cabritos para venta**.
5. **Ordeña** en https://localhost:5173/panel/ordena: una ordeña al día con el total de litros y las cabras ordeñadas. No se pueden marcar las cabras sin parto registrado (cabrillas), las que parieron hace menos de 4 días (calostro) ni las que tienen retiro de leche; las de etapa «Seca» no se marcan solas.
6. **Quesería** en https://localhost:5173/panel/queseria: compras de leche de cabra a otros productores, tandas de canasta y panela con la ordeña propia y la leche comprada (del día o de hasta 2 días antes), compras de asadero (de proveedor, leche de vaca), mermas y existencias (sin caducidad; la canasta con piezas y kilos).
7. **Matanza de cabritos** en https://localhost:5173/panel/matanza: jornadas en rastro o con matancero, peso vivo y en canal de cada cabrito y canales por vender.
8. **Ventas** en https://localhost:5173/panel/ventas: clientes, ventas en el momento y encargos de queso (el ganado en pie y la canal se tratan en persona y se anotan como baja «Vendido» en el hato); cobro al entregar, factura opcional, Excel del periodo y nota de venta en PDF.
9. **Pedidos de la página** en https://localhost:5173/panel/ventas/pedidos-web: los clientes piden queso desde el sitio y reciben un folio; aquí se confirman (fecha y costo de envío), y al entregar se marcan como «Se dejó aquí» o «Se envió».
10. **Panel** en https://localhost:5173/panel: tablero con animales, machos para venta, cremería, ventas pendientes, retiros y gráficas por día, semana o mes.
11. Siguiente: página pública de trazabilidad con datos reales. Su spec va en `backend/Modules/<Modulo>/specs/` antes del código (flujo en `CONTRIBUTING.md`).
12. Coloca las fotos en `frontend/public/img/` con los nombres de `frontend/src/modules/landing/specs/landing.spec.md`.

## Problemas comunes

| Síntoma | Solución |
| --- | --- |
| `python3: command not found` o se abre la Microsoft Store | Usa `python scripts/setup-dev.py`; en Windows desactiva los «alias de ejecución de aplicaciones» de Python |
| `Falta docker` o `Cannot connect to the Docker daemon` | Abre Docker Desktop y espera a que diga «Engine running» |
| `argument --project-name: Usa un nombre como tecnm-servicio` | El nombre debe empezar con `tecnm-`, por ejemplo `--project-name tecnm-rancho-prueba` |
| El panel pide usuario y no tengo ninguno | La contraseña temporal del dueño está en `.env` (`TECNM_OWNER_PASSWORD`); solo sirve mientras no existan cuentas |
| Olvidé mi contraseña | El dueño la restablece en **Usuarios**. No hay recuperación si el único dueño la olvida: conviene tener dos cuentas de dueño |
| Puerto 5173 o 7001 ocupado | Agrega `--frontend-port 5180 --backend-port 7010` |
| `$'\r': command not found` al correr un `.sh` | El archivo tomó finales de línea de Windows; `.gitattributes` lo evita en clones nuevos. Arreglo: `sed -i 's/\r$//' scripts/*.sh` |
