# Reglas de ordeña, partos reales y cabras de ejemplo

Fecha: 2026-12-01. Rama `feat/ordena-partos-cabras`.

## Pedido

Agregar 63 cabras Alpinas y Nubias (20 con cabritos) y 2 sementales, con sus partos; registrar partos de vacas; registrar ordeñas respetando cuándo una cabra no da leche: antes del primer parto, en el periodo seco (60 días antes del parto) y en los días de calostro (3 a 4 días después del parto).

## Decisiones

- El sistema impide ordeñar una cabra sin parto registrado y en los 4 días siguientes al parto (Ordeña O4b y O4c). El periodo seco no se valida porque no se registra la preñez; se respeta en los datos de ejemplo y el panel no marca solas a las cabras en etapa «Seca».
- Partos de vacas: los reales del Excel, uno por cada cría ligada a su madre (101).
- Las 22 cabras reales del Excel se importan con aretes provisionales `SA-C…`.
- Las cabras de ejemplo van en un archivo aparte (`scripts/generar_ejemplo_cabras.py` → `datos-privados/ejemplo-cabras.sql`), con aretes `EJ-`.

## Hecho

- [x] `MilkingService`: reglas de cabrilla y calostro; `MilkingGoat.blockReason` y `name`.
- [x] Panel de ordeña: motivo junto a cada cabra bloqueada; primero las disponibles; las secas no se marcan solas.
- [x] `importar_ganado.py`: cabras, razas Granadina y Criolla, partos desde las madres.
- [x] `generar_ejemplo_cabras.py`.
- [x] Specs de ordeña, dominio (R10b), carga del ganado y SKILL.
- [x] Pruebas de API (hato, reproducción, sanidad, ordeña, queso, matanza, ventas, acceso) y de navegador (ordeña, queso, ventas, acceso) con partos antes de ordeñar.
