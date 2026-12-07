# Pedidos sin reglas de kilos, propuesta cuando no alcanza y gráficas con su propio filtro

## Objetivo y alcance autorizado

- Objetivo: que el cliente pida lo que quiera desde la página y que, si no alcanza el queso, el rancho le proponga opciones y él elija; y que cada gráfica del panel esté separada y se filtre sola.
- Incluye: quitar los mensajes y las reglas de 4 y 10 kg (se queda el mínimo de 6 kg para envío); propuesta con tres opciones (lo que hay y el resto otro día, todo junto otro día, solo lo que hay) que el cliente elige en la página con su folio o por WhatsApp; una gráfica por tarjeta con filtro de día, semana, mes o año y rango «desde – hasta», en el panel, Quesería, Compras de leche, Visitas del veterinario e historial de partos.
- Fuera de alcance: cobro en línea; avisos automáticos por WhatsApp o correo.

## Requisitos y referencias

- Fuente: petición del 2026-12-06 y respuestas (quitar mensajes y reglas; el cliente contesta en la página o por WhatsApp; opciones: lo que hay y el resto otro día, todo otro día o solo lo que hay; cada gráfica con su filtro).
- Specs: `backend/Modules/WebOrders/specs/web-orders.spec.md`, `frontend/src/modules/home/specs/home.spec.md`, `specs/database.spec.md` (migración 17).

## Tareas

- [x] Migración `2026-12-06-17-pedido-propuesta-faltante.sql` y `database.sql`.
- [x] API: sin reglas de kilos, `offer`, `choice` (panel y página), complemento `-R`, existencia por renglón en la bandeja.
- [x] Página: sin mensajes de kilos, fecha opcional, opciones para elegir con el folio.
- [x] Bandeja: «No alcanza: proponer», «Anotar lo que eligió», WhatsApp con las opciones.
- [x] Gráficas: `DashboardChart`, `UiChartFilter`, `/api/dashboard/charts` con `from`, `to` y `only` por gráfica.
- [ ] Aplicar la migración 17 en el servidor y actualizar.

## Verificación y evidencia

Ejecutado el 2026-12-06 con .NET 10 y PostgreSQL 16 local:

- Migración 17 sobre el esquema anterior: igual a `database.sql` salvo el orden de las columnas nuevas (van al final de la tabla).
- API sin fallas: Acceso, Quesería, Ventas, Matanza, Ordeña, Reproducción, Hato, Cabritos, Sanidad y Pedidos web (W1–W25).
- Navegador sin fallas: Acceso, Quesería, Ventas, Ordeña, Matanza, Sanidad y Pedidos web (incluye proponer, elegir en la página y el complemento). Panel revisado a 1366 px y 390 px.
- **No verificado:** Docker Compose con PostgreSQL 15.
