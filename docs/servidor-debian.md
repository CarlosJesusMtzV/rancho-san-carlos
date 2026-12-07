# Servidor Debian 13 con Cloudflare Tunnel

Guía para dejar el sistema funcionando en **servrancho** (Debian 13 «Trixie», usuario `carlos`) y publicarlo por el
túnel **servidor-casa** en `ranchosancarlosm.dpdns.org`, sin abrir puertos en el router.

```
Internet ──https──► Cloudflare ──túnel (saliente)──► cloudflared en servrancho
                                                        ├─► https://localhost:5173  (página y panel; nginx → API)
                                                        └─► ssh://localhost:22      (SSH remoto)
```

Los contenedores solo escuchan en `127.0.0.1` (puertos 5173 y 7001): nadie llega a ellos si no es por el túnel.

> No subas a GitHub `.env`, el token de `/etc/cloudflared/token`, `.docker/certs`, `datos-privados/` ni los respaldos.
> Para documentar configuración usa `.env.example`.

## 0. Lo que ya está hecho

| Pieza | Estado |
| --- | --- |
| `cloudflared` como servicio (`/etc/cloudflared/token`) | `active (running)` y `enabled` |
| Túnel `servidor-casa` (`d482c378-7c93-40bf-9980-14b162c7597d`) | Healthy, sin rutas todavía |
| Dominio `ranchosancarlosm.dpdns.org` en Cloudflare (Free) | Activo |

Falta: la ruta SSH, preparar el servidor, levantar el sistema y la ruta de la página.

## 1. SSH remoto por el túnel

### 1.1 Ruta en el túnel

Zero Trust → **Networks → Tunnels → servidor-casa → Edit → Public Hostname → Add a public hostname**:

| Campo | Valor |
| --- | --- |
| Subdomain | `ssh` |
| Domain | `ranchosancarlosm.dpdns.org` |
| Type | `SSH` |
| URL | `localhost:22` |

### 1.2 Que solo entres tú (Access)

Zero Trust → **Access → Applications → Add an application → Self-hosted**:

1. Application domain: `ssh.ranchosancarlosm.dpdns.org`.
2. Policy: *Allow*, regla **Emails** con tu correo. Inicio de sesión con «One-time PIN» (te llega un código al correo).
3. Para entrar desde el navegador de la universidad sin instalar nada: en la aplicación → **Settings → Browser rendering → SSH**.
   Entras a `https://ssh.ranchosancarlosm.dpdns.org`, pones el código del correo, luego usuario `carlos` y tu contraseña.

### 1.3 Desde la laptop con PowerShell

```powershell
winget install --id Cloudflare.cloudflared
```

Agrega al final de `C:\Users\<tu usuario>\.ssh\config` (créalo si no existe):

```
Host servidor-casa
  HostName ssh.ranchosancarlosm.dpdns.org
  User carlos
  ProxyCommand "C:\Program Files (x86)\cloudflared\cloudflared.exe" access ssh --hostname %h
```

Si `winget` lo instaló en otra carpeta, búscala con `where.exe cloudflared` y cambia la ruta. Luego:

```powershell
ssh servidor-casa
```

La primera vez se abre el navegador para el código de Access.

### 1.4 Llave SSH en lugar de contraseña (recomendado)

En la laptop:

```powershell
ssh-keygen -t ed25519
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh servidor-casa "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

Cuando `ssh servidor-casa` ya entre sin pedir contraseña, en el servidor:

```bash
sudo sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/' /etc/ssh/sshd_config
sudo systemctl restart ssh
```

Si después quieres entrar por el navegador (1.2), vuelve a poner `PasswordAuthentication yes`, o configura los
certificados SSH de Access.

## 2. Preparar el servidor

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git ca-certificates curl python3 unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades      # actualizaciones de seguridad automáticas: «Sí»
sudo timedatectl set-timezone America/Monterrey      # hora de Coahuila para los registros del sistema
```

### Docker

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker carlos
```

Sal y vuelve a entrar por SSH para que el grupo `docker` aplique. Comprueba: `docker run --rm hello-world`.

Si `apt update` marca un error de firma con el repositorio de Docker (como pasó con el de cloudflared), borra
`/etc/apt/sources.list.d/docker.list` y repite los pasos; la llave va en `/etc/apt/keyrings/docker.asc`.

## 3. Bajar el proyecto

Con el repositorio privado, la forma más simple es la CLI de GitHub:

```bash
sudo apt install -y gh
gh auth login                       # GitHub.com → HTTPS → Login with a web browser (te da un código)
gh repo clone CarlosJesusMtzV/rancho-san-carlos ~/rancho-san-carlos
cd ~/rancho-san-carlos
git checkout main                   # o la rama que vayas a publicar
```

## 4. Configurar y levantar

1. Dile al sistema cuál es su dominio público (sin diagonal final):

   ```bash
   echo "TECNM_PUBLIC_ORIGIN=https://ranchosancarlosm.dpdns.org" >> .env
   ```

   Sin esto, guardar cualquier cosa desde el dominio responde «La petición viene de un sitio no autorizado».

2. Levanta todo. El script crea la contraseña de PostgreSQL y la del dueño en `.env`, los certificados locales,
   revisa puertos y construye los contenedores:

   ```bash
   ./scripts/setup-dev.sh --project-name tecnm-rancho
   ```

   Al terminar muestra el usuario `dueno` y su contraseña temporal (también está en `.env`). Se cambia al entrar la
   primera vez.

3. Comprueba en el servidor:

   ```bash
   docker compose ps                              # los tres en «healthy»
   curl -k https://localhost:5173/health          # {"status":"ok"}
   curl -k https://localhost:5173/api/health
   ```

Los contenedores tienen `restart: unless-stopped` y Docker arranca con el sistema: si se va la luz, al volver
el servidor todo se levanta solo, igual que `cloudflared`.

## 5. Cargar los datos

Desde la laptop, copia la carpeta privada al servidor por el túnel (PowerShell, en la carpeta del proyecto):

```powershell
scp -r datos-privados servidor-casa:~/rancho-san-carlos/
```

En el servidor, carga primero el ganado real y, solo si quieres el ejemplo para practicar, los otros dos en orden:

```bash
cd ~/rancho-san-carlos
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ganado-real.sql
# Opcional, datos de ejemplo:
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ejemplo-cabras.sql
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ejemplo-operacion.sql
```

Para la operación real conviene no cargar los ejemplos.

## 6. Publicar la página

Zero Trust → **Tunnels → servidor-casa → Public Hostname → Add a public hostname**:

| Campo | Valor |
| --- | --- |
| Subdomain | *(vacío)* |
| Domain | `ranchosancarlosm.dpdns.org` |
| Type | `HTTPS` |
| URL | `localhost:5173` |
| Additional application settings → TLS → **No TLS Verify** | Activado (el certificado local es propio, no de una autoridad) |

Guarda y abre `https://ranchosancarlosm.dpdns.org`: la página pública; el panel en `/panel`.
Opcional: repite con Subdomain `www` y, en DNS, nada más (el túnel crea los registros).

El certificado que ven los visitantes es el de Cloudflare. El tramo cifrado hasta el servidor es el túnel.

### Quién entra al panel

El panel tiene sus propias cuentas (contraseña, bloqueo tras intentos fallidos y roles). No pongas Access delante de
todo el dominio: la página pública y los pedidos deben quedar abiertos a los clientes.

## 7. Actualizar a una versión nueva

```bash
cd ~/rancho-san-carlos
tmux new -A -s rancho
git pull
./scripts/setup-dev.sh --project-name tecnm-rancho      # reconstruye y reinicia; los datos se conservan
```

Si el cambio trae una migración nueva en `docs/migrations/`, aplícala antes de usar el sistema (la base existente
no se migra sola), en orden y una sola vez:

```bash
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/<archivo>.sql
```

Las sesiones del panel no se cierran al actualizar: sus llaves viven en el volumen `dataprotection_keys`.

### 7.1 Paso único a PostgreSQL 19 (diciembre de 2026)

La versión con PostgreSQL 19, réplica y bitácora guarda los datos en un volumen nuevo (`pgdata`). Si `setup-dev.sh`
dice «Este equipo tiene la base en PostgreSQL 15», corre una sola vez:

```bash
cd ~/rancho-san-carlos
git pull
./scripts/actualizar-a-postgres19.sh --project-name tecnm-rancho
```

El script detiene el sistema, saca un respaldo de la base 15 (`respaldos/antes-postgres19-*.dump`), crea la base 19 con
su usuario de réplica, restaura, aplica las migraciones que falten (17 y 18), compara el número de filas de cada tabla y
arranca todo. Tarda unos minutos (reconstruye las imágenes). El volumen viejo `tecnm-rancho_postgres_data` no se borra;
cuando confirmes que todo está bien (unos días), bórralo con `docker volume rm tecnm-rancho_postgres_data`.

Para volver atrás si algo sale mal: `git checkout <versión anterior>` y `./scripts/setup-dev.sh --project-name tecnm-rancho`
(el compose anterior usa el volumen viejo, que quedó como estaba antes del paso).

## 8. Respaldos y réplica

Respaldos lógicos, completos e incrementales, restauración y simulacros: [respaldos.md](respaldos.md).
Cambia la línea vieja del crontab (`pg_dump … | gzip`) por:

```
15 3 * * * cd $HOME/rancho-san-carlos && ./scripts/respaldo.sh diario >> $HOME/respaldo-rancho.log 2>&1
```

Los respaldos `rancho-*.sql.gz` que ya tienes en `~/respaldos` siguen sirviendo (son SQL plano):
`gunzip -c archivo.sql.gz | docker compose exec -T db psql -U tecnm_app -d tecnm_template`.

La réplica (`tecnm-rancho-postgres-replica`) recibe los cambios al momento y atiende el tablero y las gráficas; si se
apaga, el backend lee de la principal. Para revisarla:

```bash
docker compose exec db psql -U tecnm_app -d tecnm_template -c "SELECT application_name, state FROM pg_stat_replication"
```

## 9. Problemas comunes

| Síntoma | Causa y solución |
| --- | --- |
| `502 Bad Gateway` en el dominio | Los contenedores no están arriba (`docker compose ps`) o falta **No TLS Verify** en la ruta. |
| «La petición viene de un sitio no autorizado» al guardar | `TECNM_PUBLIC_ORIGIN` falta o no coincide exacto con la dirección (https, sin `/` final). Corrígelo en `.env` y `docker compose up -d backend`. |
| El panel pide entrar a cada rato | Se borró el volumen `dataprotection_keys`; vuelve a entrar y queda fijo. |
| `ssh servidor-casa`: `websocket: bad handshake` | Falta la ruta `ssh` del paso 1.1 o la aplicación de Access no incluye tu correo. |
| `permission denied` con `docker` | Falta `usermod -aG docker carlos` o volver a entrar por SSH. |
| Puertos ocupados al levantar | El script lo avisa antes de construir; elige otros con `--frontend-port` y `--backend-port` y ajusta la URL de la ruta del túnel. |
| Estado del túnel | `sudo systemctl status cloudflared` y `sudo journalctl -u cloudflared -n 50`. |
| `setup-dev.sh` dice «Este equipo tiene la base en PostgreSQL 15» | Falta el paso único de la sección 7.1. |
| Los avisos en vivo no llegan | Recarga la página; revisa que la ruta del túnel sea `https://localhost:5173` (Cloudflare deja pasar WebSocket). |
