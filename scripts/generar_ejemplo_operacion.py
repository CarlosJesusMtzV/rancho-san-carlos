#!/usr/bin/env python3
"""Genera un SQL con la operación de EJEMPLO del rancho: sanidad del año, matanza, leche comprada,
tandas de queso y ventas. Va después de ejemplo-cabras.sql (y, si se quiere, del ganado real).

Qué crea (fechas relativas al día en que se genera; usar la misma --fecha que en las cabras de ejemplo):

Sanidad, en lo que va del año, para los animales que estaban en el hato en cada fecha:
- Medicamentos básicos: vacunas, repelente pour-on (el «baño» de la nuca a la cadera), Bolfo para las
  orejas, vitaminas ADE y complejo B, ivermectina y oxitetraciclina.
- Lo que hace el rancho: vacuna de las vacas dos veces al año, baño repelente cada 4 semanas en temporada
  de mosca, Bolfo en las orejas cada 2 meses, vitaminas; a las cabras, vacuna, vitaminas y Bolfo antes de
  la temporada de ordeña (nada con retiro de leche mientras se ordeñan).
- Una visita del veterinario al mes: revisión, desparasitación de cabras e inyecciones a enfermos.

Matanza: unos 10 cabritos machos en 3 jornadas; casi todas las canales vendidas a un restaurante.

Quesería y ventas, un día sí y un día no (un día se hace el queso y al siguiente se entrega):
- Tanda de 115 a 120 kg con la ordeña de esos dos días y leche de cabra comprada a $11 el litro.
- 20 panelas; el resto es canasta.
- Tienda 3B: unas 15 piezas de canasta (70 a 80 kg), pesadas al entregar, a $115 el kilo, por transferencia.
- Tres tiendas chicas: una pieza de canasta cada una (4.9 a 5.6 kg), a $115 el kilo, en efectivo.
- Un comprador de panela: 10 panelas, en efectivo.
- En la casa quedan unos 9 kg de canasta y de 5 a 6 panelas para la gente que viene a comprar; las
  panelas que sobran se anotan como consumo propio.
- Algunos cabritos machos vendidos en pie a $300 el kilo.

Uso:
    python scripts/generar_ejemplo_cabras.py datos-privados/ejemplo-cabras.sql
    python scripts/generar_ejemplo_operacion.py datos-privados/ejemplo-operacion.sql
Cargar en orden: ganado-real.sql (opcional), ejemplo-cabras.sql y ejemplo-operacion.sql.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generar_ejemplo_cabras import MILK_DAYS, generate, q  # noqa: E402

VET = 'MVZ Jorge Salinas'
MILK_PRICE = 11
CHEESE_PRICE_STORE = 115
LIVE_KID_PRICE = 300
CARCASS_PRICE = 350          # supuesto de ejemplo: precio por kg de canal
LITERS_PER_KG = 6.2          # litros de leche de cabra por kg de queso fresco
GOAT_SAFE_DAYS = MILK_DAYS + 2  # sanidad de cabras solo antes de la temporada de ordeña de ejemplo

SUPPLIES = [
    # nombre, tipo (1 medicamento, 2 vacuna, 3 desparasitante), ingrediente, retiro leche, retiro carne
    ('Vacuna triple bovina', 2, 'Bacterina contra clostridios', 0, 21),
    ('Vacuna clostridial caprina', 2, 'Bacterina contra clostridios', 0, 21),
    ('Repelente pour-on', 3, 'Cipermetrina', 0, 7),
    ('Bolfo spray', 3, 'Propoxur', 3, 7),
    ('Vitaminas ADE', 1, 'Vitaminas A, D y E', 0, 0),
    ('Complejo B', 1, 'Vitaminas del complejo B', 0, 0),
    ('Ivermectina 1%', 3, 'Ivermectina', 28, 35),
    ('Oxitetraciclina LA', 1, 'Oxitetraciclina', 7, 28),
]
SUPPLY = {name: (milk, meat) for name, _, _, milk, meat in SUPPLIES}

# Campañas propias: (mes, día, especie, tipo, diagnóstico, producto, dosis)
CAMPAIGNS = [
    (1, 20, 1, 'vitamins', 'Vitaminas de invierno', 'Vitaminas ADE', '5 ml'),
    (2, 10, 1, 'vaccination', 'Vacuna triple, refuerzo semestral', 'Vacuna triple bovina', '5 ml'),
    (8, 12, 1, 'vaccination', 'Vacuna triple, refuerzo semestral', 'Vacuna triple bovina', '5 ml'),
    *[(m, d, 1, 'deworming', 'Baño repelente contra mosca, de la nuca a la cadera', 'Repelente pour-on', '10 ml de la nuca a la cadera')
      for m, d in [(4, 5), (5, 3), (5, 31), (6, 28), (7, 26), (8, 23), (9, 20), (10, 18)]],
    *[(m, d, 1, 'deworming', 'Bolfo en las orejas contra garrapata', 'Bolfo spray', 'Spray en ambas orejas')
      for m, d in [(3, 15), (5, 17), (7, 19), (9, 13), (11, 15)]],
    (7, 6, 1, 'vitamins', 'Vitaminas a medio año', 'Vitaminas ADE', '5 ml'),
    (3, 8, 2, 'vaccination', 'Vacuna clostridial, refuerzo semestral', 'Vacuna clostridial caprina', '2 ml'),
    (9, 6, 2, 'vaccination', 'Vacuna clostridial, refuerzo semestral', 'Vacuna clostridial caprina', '2 ml'),
    (2, 22, 2, 'vitamins', 'Vitaminas antes de los partos', 'Vitaminas ADE', '2 ml'),
    (8, 23, 2, 'vitamins', 'Vitaminas antes de los partos', 'Vitaminas ADE', '2 ml'),
    (6, 14, 2, 'deworming', 'Bolfo en las orejas contra garrapata', 'Bolfo spray', 'Spray en ambas orejas'),
    (9, 13, 2, 'deworming', 'Bolfo en las orejas contra garrapata', 'Bolfo spray', 'Spray en ambas orejas'),
]

# Visitas del veterinario: (mes, honorarios, [(especie, tipo, diagnóstico, cuántos o None=todos, productos [(nombre, dosis)])])
VISITS = [
    (1, 1200, [(1, 'checkup', 'Revisión general: buena condición corporal', 12, [])]),
    (2, 1500, [(2, 'deworming', 'Desparasitación interna de las cabras', None, [('Ivermectina 1%', '1 ml por 50 kg')])]),
    (3, 1200, [(1, 'checkup', 'Revisión de vacas paridas', 10, [])]),
    (4, 1500, [(1, 'illness', 'Neumonía', 3, [('Oxitetraciclina LA', '20 ml'), ('Complejo B', '10 ml')])]),
    (5, 1200, [(2, 'checkup', 'Revisión general de las cabras', 15, [])]),
    (6, 1500, [(2, 'illness', 'Mastitis', 2, [('Oxitetraciclina LA', '5 ml')]), (2, 'checkup', 'Revisión de ubres', 10, [])]),
    (7, 1200, [(1, 'checkup', 'Revisión de becerros', 10, [])]),
    (8, 1500, [(1, 'vitamins', 'Becerros flacos: complejo B', 6, [('Complejo B', '5 ml')])]),
    (9, 1200, [(2, 'checkup', 'Revisión antes de la temporada de partos', 15, [])]),
    (10, 1500, [(1, 'illness', 'Infección en la pezuña', 2, [('Oxitetraciclina LA', '20 ml')])]),
    (11, 1200, [(1, 'checkup', 'Revisión general: buena condición corporal', 12, []), (2, 'checkup', 'Revisión de cabras paridas', 8, [])]),
    (12, 1200, [(1, 'checkup', 'Revisión general', 10, [])]),
]

CUSTOMERS = [
    # nombre, tipo (1 tienda, 2 ganado, 3 particular), dirección, teléfono
    ('Tienda 3B', 1, 'Castaños, Coahuila', None),
    ('Abarrotes La Esperanza', 1, 'Castaños, Coahuila', None),
    ('Tienda Don Chuy', 1, 'Castaños, Coahuila', None),
    ('Miscelánea El Nogal', 1, 'Castaños, Coahuila', None),
    ('Comprador de panela', 3, None, None),
    ('Público en general', 3, None, None),
    ('Restaurante El Cabrito Norteño', 1, 'Monclova, Coahuila', None),
]
SHOPS = ['Abarrotes La Esperanza', 'Tienda Don Chuy', 'Miscelánea El Nogal']
MILK_SUPPLIERS = ['Productor Los Álamos', 'Productor El Mezquital', 'Productor San Isidro']


def eligible(species: int, day: dt.date, extra: str = '') -> str:
    """Animales que estaban en el hato ese día (ya nacidos y sin baja antes), sin contar cabritos."""
    return (f"FROM animals a WHERE a.species_id = {species} AND a.deleted_at IS NULL "
            f"AND (a.birth_date IS NULL OR a.birth_date <= {q(day)}) "
            f"AND (a.exit_date IS NULL OR a.exit_date >= {q(day)}) "
            f"AND coalesce(a.production_stage, '') <> 'kid' {extra}")


def health_sql(today: dt.date) -> list[str]:
    lines = ['-- Medicamentos básicos (no cambia los que ya existan con el mismo nombre).',
             'INSERT INTO supplies (supply_type_id, commercial_name, active_ingredient, default_milk_withdrawal_days, default_meat_withdrawal_days) VALUES',
             ',\n'.join(f'    ({t}, {q(n)}, {q(i)}, {m}, {mt})' for n, t, i, m, mt in SUPPLIES),
             'ON CONFLICT (commercial_name) DO NOTHING;', '']
    goat_limit = today - dt.timedelta(days=GOAT_SAFE_DAYS)
    lines.append('-- Lo que hace el rancho: vacunas, baños repelentes, Bolfo en orejas y vitaminas.')
    for month, day_num, species, kind, diagnosis, product, dose in CAMPAIGNS:
        day = dt.date(today.year, month, day_num)
        if day > today or (species == 2 and day > goat_limit):
            continue
        milk, meat = SUPPLY[product]
        lines += [
            'WITH ev AS (',
            '    INSERT INTO health_events (animal_id, event_date, event_type, diagnosis)',
            f'    SELECT a.id, {q(day)}, {q(kind)}, {q(diagnosis)} {eligible(species, day)}',
            '    RETURNING id)',
            'INSERT INTO treatments (health_event_id, supply_id, dose, milk_withdrawal_days, meat_withdrawal_days)',
            f'SELECT ev.id, s.id, {q(dose)}, {milk}, {meat} FROM ev, supplies s WHERE s.commercial_name = {q(product)};',
            '',
        ]

    lines.append('-- Visitas del veterinario (una al mes) con lo que atendió.')
    for month, fee, attentions in VISITS:
        day = dt.date(today.year, month, 12)
        if day > today:
            continue
        usable = [item for item in attentions if not (item[0] == 2 and day > goat_limit and item[4])]
        if not usable:
            continue
        med_cost = sum(250 * len(item[4]) * (item[3] or 20) // 4 for item in usable)
        notes = '; '.join(item[2] for item in usable)
        lines += ['DO $$', 'DECLARE v_visit integer; v_count integer;', 'BEGIN',
                  '    INSERT INTO vet_visits (visit_date, vet_name, service_fee, medication_cost, notes)',
                  f'    VALUES ({q(day)}, {q(VET)}, {fee}, {med_cost}, {q(notes[:255])}) RETURNING id INTO v_visit;']
        for index, (species, kind, diagnosis, count, products) in enumerate(usable):
            limit = f'ORDER BY md5(a.id::text || {q(str(day) + str(index))}) LIMIT {count}' if count else ''
            lines += [
                '    WITH ev AS (',
                '        INSERT INTO health_events (animal_id, event_date, event_type, diagnosis, vet_visit_id)',
                f"        SELECT x.id, {q(day)}, {q(kind)}, {q(diagnosis)}, v_visit FROM (SELECT a.id {eligible(species, day)} {limit}) x",
                '        RETURNING id)',
                '    SELECT count(*) INTO v_count FROM ev;' if not products else
                '    INSERT INTO treatments (health_event_id, supply_id, dose, milk_withdrawal_days, meat_withdrawal_days)\n'
                + '\n    UNION ALL\n'.join(
                    f'    SELECT ev.id, s.id, {q(dose)}, {SUPPLY[name][0]}, {SUPPLY[name][1]} FROM ev, supplies s WHERE s.commercial_name = {q(name)}'
                    for name, dose in products) + ';',
            ]
        lines += ['END', '$$;', '']
    return lines


def write_sql(path: str, today: dt.date) -> str:
    rng = random.Random(1205)
    goats, births, milkings = generate(today)
    own_milk = {day: round(sum(l for _, l in recs), 2) for day, recs in milkings}
    kids = [g for g in goats if g.tag.startswith('EJ-K') and g.sex == 'M']
    current = sorted((k for k in kids if k.lifecycle == 'active'), key=lambda k: k.birth_date)
    last_year = sorted((k for k in kids if k.lifecycle == 'sold'), key=lambda k: k.birth_date)
    age = lambda kid, day: (day - kid.birth_date).days

    lines = [
        '-- DATOS DE EJEMPLO (no reales): sanidad del año, matanza, leche comprada, tandas y ventas.',
        f'-- Generado el {today:%d/%m/%Y} por scripts/generar_ejemplo_operacion.py; va después de ejemplo-cabras.sql.',
        '-- Uso: docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ejemplo-operacion.sql',
        '', 'BEGIN;', '',
        'DO $$', 'BEGIN',
        "    IF NOT EXISTS (SELECT 1 FROM animals WHERE visual_tag = 'EJ-001') THEN",
        "        RAISE EXCEPTION 'Carga primero datos-privados/ejemplo-cabras.sql.';", '    END IF;',
        "    IF EXISTS (SELECT 1 FROM customers WHERE legal_name = 'Tienda 3B') THEN",
        "        RAISE EXCEPTION 'La operación de ejemplo ya está cargada (existe el cliente Tienda 3B).';", '    END IF;',
        f"    IF EXISTS (SELECT 1 FROM cheese_batches WHERE deleted_at IS NULL AND made_on >= {q(today - dt.timedelta(days=MILK_DAYS))}) THEN",
        "        RAISE EXCEPTION 'Ya hay tandas de queso en esas fechas: los ejemplos chocarían con ellas.';", '    END IF;',
        'END', '$$;', '',
    ]
    lines += health_sql(today)

    # ------------------------------------------------------------ Clientes y proveedores
    lines += ['-- Clientes y productores de leche.',
              'INSERT INTO customers (customer_type_id, legal_name, address, phone) VALUES',
              ',\n'.join(f'    ({t}, {q(n)}, {q(a)}, {q(p)})' for n, t, a, p in CUSTOMERS) + ';',
              'INSERT INTO suppliers (company_name)',
              'SELECT x.name FROM (VALUES ' + ', '.join(f'({q(n)})' for n in MILK_SUPPLIERS) + ') x(name)',
              'WHERE NOT EXISTS (SELECT 1 FROM suppliers s WHERE lower(s.company_name) = lower(x.name));', '']

    def order(customer: str, day: dt.date, items: list[tuple], method: str, delivery: bool, notes: str | None = None) -> list[str]:
        """Pedido entregado y pagado. items: (tipo, ...) — ('cheese', código de tanda, sku, cantidad, precio, piezas),
        ('animal', arete, kg, precio) o ('carcass', arete, precio)."""
        total = 0.0
        body = ['    INSERT INTO orders (customer_id, order_date, order_status, delivery_type, delivery_address, notes)',
                f"    SELECT id, {q(day)}, 'confirmed', {q('delivery' if delivery else 'pickup')}, "
                f"{q('Castaños, Coahuila') if delivery else 'NULL'}, {q(notes)} FROM customers WHERE legal_name = {q(customer)} RETURNING id INTO v_order;"]
        for item in items:
            if item[0] == 'cheese':
                _, code, sku, quantity, price, pieces = item
                total += round(quantity * price, 2)
                body.append('    INSERT INTO order_items (order_id, product_id, cheese_batch_output_id, quantity, unit_price, pieces)'
                            f" SELECT v_order, o.product_id, o.id, {quantity}, {price}, {q(pieces)} FROM cheese_batch_outputs o"
                            f" JOIN cheese_batches b ON b.id = o.cheese_batch_id JOIN products p ON p.id = o.product_id"
                            f" WHERE b.code = {q(code)} AND p.sku = {q(sku)};")
            elif item[0] == 'animal':
                _, tag, kg, price = item
                total += round(kg * price, 2)
                body.append("    INSERT INTO order_items (order_id, product_id, animal_id, quantity, unit_price)"
                            f" SELECT v_order, p.id, a.id, {kg}, {price} FROM animals a, products p WHERE a.visual_tag = {q(tag)} AND p.sku = 'GAN-CAB';")
                body.append(f"    UPDATE animals SET lifecycle_status = 'sold', exit_date = {q(day)} WHERE visual_tag = {q(tag)};")
            else:
                _, tag, price, kg = item
                total += round(kg * price, 2)
                body.append("    INSERT INTO order_items (order_id, product_id, kid_slaughter_id, quantity, unit_price)"
                            f" SELECT v_order, p.id, k.id, k.carcass_weight_kg, {price} FROM kid_slaughters k JOIN animals a ON a.id = k.animal_id, products p"
                            f" WHERE a.visual_tag = {q(tag)} AND p.sku = 'CAB-CAN';")
        body += [f"    UPDATE orders SET order_status = 'delivered', delivered_on = {q(day)} WHERE id = v_order;",
                 f"    INSERT INTO payments (order_id, payment_date, amount, payment_method) VALUES (v_order, {q(day)}, {round(total, 2)}, {q(method)});"]
        return body

    # ------------------------------------------------------------ Matanza
    lines.append('-- Matanza: cabritos machos en 3 jornadas; canales vendidas a un restaurante.')
    runs: list[tuple[dt.date, list]] = []
    if last_year:
        first = last_year[0].birth_date + dt.timedelta(days=50)
        for run_day, take in [(first, 5), (first + dt.timedelta(days=42), 4)]:
            chosen = [k for k in last_year if 40 <= age(k, run_day) <= 75][:take]
            for kid in chosen:
                last_year.remove(kid)
            if chosen and run_day < today:
                runs.append((run_day, chosen))
    recent_day = today - dt.timedelta(days=2)
    ready = [k for k in current if age(k, recent_day) >= 40]
    recent = ready[:3]
    if recent:
        runs.append((recent_day, recent))
    for kid in [k for _, group in runs for k in group]:
        current = [k for k in current if k.tag != kid.tag]

    slaughtered = 0
    carcass_sales = []
    for run_day, group in runs:
        weights = [(kid, round(rng.uniform(8.6, 11.2), 1)) for kid in group]
        lines += ['DO $$', 'DECLARE v_run integer;', 'BEGIN',
                  f"    INSERT INTO slaughter_runs (run_date, slaughterhouse, cost, notes) VALUES ({q(run_day)}, 'Rastro municipal', {80 * len(group)}, 'Matanza de ejemplo') RETURNING id INTO v_run;"]
        for kid, live in weights:
            carcass = round(live * rng.uniform(0.5, 0.55), 2)
            lines += [f"    UPDATE animals SET lifecycle_status = 'active', exit_date = NULL WHERE visual_tag = {q(kid.tag)};",
                      '    INSERT INTO kid_slaughters (slaughter_run_id, animal_id, live_weight_kg, carcass_weight_kg)'
                      f' SELECT v_run, id, {live}, {carcass} FROM animals WHERE visual_tag = {q(kid.tag)};',
                      f"    UPDATE animals SET lifecycle_status = 'slaughtered', exit_date = {q(run_day)} WHERE visual_tag = {q(kid.tag)};"]
            carcass_sales.append((run_day, kid.tag, carcass))
            slaughtered += 1
        lines += ['END', '$$;', '']
    # Se venden todas las canales menos la última de la jornada más reciente.
    sold_carcasses = carcass_sales[:-1]
    by_run: dict[dt.date, list] = {}
    for run_day, tag, kg in sold_carcasses:
        by_run.setdefault(run_day, []).append(('carcass', tag, CARCASS_PRICE, kg))
    for run_day, items in by_run.items():
        lines += ['DO $$', 'DECLARE v_order integer;', 'BEGIN',
                  *order('Restaurante El Cabrito Norteño', run_day + dt.timedelta(days=1), items, 'transfer', True),
                  'END', '$$;', '']

    # ------------------------------------------------------------ Cabritos: pesaje y venta en pie
    lines.append('-- Pesaje de los cabritos machos y algunos vendidos en pie a $300 el kilo.')
    weigh_day = today - dt.timedelta(days=1)
    kid_weights = {}
    for kid in current:
        days = age(kid, weigh_day)
        if days >= 20:
            kid_weights[kid.tag] = round((kid.birth_weight or 3.2) + 0.14 * days * rng.uniform(0.9, 1.1), 1)
            lines.append(f"INSERT INTO weight_records (animal_id, weighed_on, weight_kg, notes) SELECT id, {q(weigh_day)}, {kid_weights[kid.tag]}, 'Pesaje de ejemplo' FROM animals WHERE visual_tag = {q(kid.tag)};")
    live_sales = [k for k in current if age(k, weigh_day) >= 40 and k.tag in kid_weights][:2]
    for kid in live_sales:
        lines += ['DO $$', 'DECLARE v_order integer;', 'BEGIN',
                  *order('Público en general', weigh_day, [('animal', kid.tag, kid_weights[kid.tag], LIVE_KID_PRICE)], 'cash', False, 'Cabrito en pie'),
                  'END', '$$;']
    lines.append('')

    # ------------------------------------------------------------ Quesería y ventas
    lines.append('-- Leche comprada, tandas un día sí y otro no, y entregas al día siguiente.')
    days = sorted(own_milk)
    cheese_days = [d for d in days if (today - d).days % 2 == 1 and (d - dt.timedelta(days=1)) in own_milk]
    totals = {'batches': 0, 'kg': 0.0, 'liters_bought': 0.0, 'orders': 0, 'sold': 0.0}
    for index, made in enumerate(cheese_days):
        deliver = made + dt.timedelta(days=1)
        pieces_3b = [round(rng.uniform(4.6, 5.5), 2) for _ in range(rng.choice([14, 15, 15, 16]))]
        while sum(pieces_3b) > 80:
            pieces_3b.pop()
        while sum(pieces_3b) < 70:
            pieces_3b.append(round(rng.uniform(4.6, 5.5), 2))
        shop_pieces = [round(rng.uniform(4.9, 5.6), 2) for _ in SHOPS]
        home_canasta = round(rng.uniform(8.5, 9.5), 1)
        canasta = round(sum(pieces_3b) + sum(shop_pieces) + home_canasta, 2)
        total_kg = canasta + 20
        own = round(own_milk[made - dt.timedelta(days=1)] + own_milk[made], 2)
        needed = round(total_kg * LITERS_PER_KG * rng.uniform(0.97, 1.03))
        bought = max(0, needed - round(own))
        supplier = MILK_SUPPLIERS[index % len(MILK_SUPPLIERS)]
        code = f'QF-{made:%Y%m%d}'
        milk_code = f'CL-{made:%Y%m%d}'
        lines += ['DO $$', 'DECLARE v_batch integer; v_order integer;', 'BEGIN',
                  '    INSERT INTO milk_purchases (code, supplier_id, purchase_date, liters, price_per_liter, notes)'
                  f" SELECT {q(milk_code)}, id, {q(made)}, {bought}, {MILK_PRICE}, 'Leche de cabra' FROM suppliers WHERE company_name = {q(supplier)};",
                  '    INSERT INTO cheese_batches (code, made_on, expires_on, liters_used, notes)'
                  f" VALUES ({q(code)}, {q(made)}, {q(made + dt.timedelta(days=7))}, {round(own + bought, 2)}, 'Tanda de ejemplo') RETURNING id INTO v_batch;",
                  '    INSERT INTO cheese_batch_milk (cheese_batch_id, milk_lot_id, liters)'
                  f" SELECT v_batch, id, total_liters FROM milk_lots WHERE collection_date IN ({q(made - dt.timedelta(days=1))}, {q(made)}) AND deleted_at IS NULL;",
                  '    INSERT INTO cheese_batch_milk (cheese_batch_id, milk_purchase_id, liters)'
                  f" SELECT v_batch, id, liters FROM milk_purchases WHERE code = {q(milk_code)};",
                  '    INSERT INTO cheese_batch_outputs (cheese_batch_id, product_id, quantity)'
                  f" SELECT v_batch, id, CASE sku WHEN 'QSO-CAN' THEN {canasta} ELSE 20 END FROM products WHERE sku IN ('QSO-CAN', 'QSO-PAN');"]
        totals['batches'] += 1
        totals['kg'] += total_kg
        totals['liters_bought'] += bought
        if deliver > today:
            lines += ['END', '$$;', '']
            continue
        sales = [
            ('Tienda 3B', [('cheese', code, 'QSO-CAN', round(sum(pieces_3b), 2), CHEESE_PRICE_STORE, len(pieces_3b))], 'transfer', True,
             f'{len(pieces_3b)} piezas pesadas al entregar'),
            *[(shop, [('cheese', code, 'QSO-CAN', kg, CHEESE_PRICE_STORE, 1)], 'cash', True, None) for shop, kg in zip(SHOPS, shop_pieces)],
            ('Comprador de panela', [('cheese', code, 'QSO-PAN', 10, 120, None)], 'cash', False, None),
        ]
        for customer, items, method, delivery, notes in sales:
            lines += order(customer, deliver, items, method, delivery, notes)
            totals['orders'] += 1
        # Venta en la casa: canasta por kilo y panelas sueltas, ese día y el siguiente.
        left_kg, left_pan = home_canasta, rng.choice([5, 6])
        own_use = 10 - left_pan
        for offset in (0, 1):
            day = deliver + dt.timedelta(days=offset)
            if day > today:
                break
            visits = rng.choice([2, 3]) if offset == 0 else 3
            for visit in range(visits):
                if left_kg <= 0 and left_pan <= 0:
                    break
                last = offset == 1 and visit == visits - 1  # el último cliente del segundo día se lleva lo que queda
                items = []
                if left_kg > 0:
                    kg = left_kg if last else min(left_kg, rng.choice([1.0, 1.5, 2.0, 2.5]))
                    items.append(('cheese', code, 'QSO-CAN', round(kg, 2), 120, None))
                    left_kg = round(left_kg - kg, 2)
                if left_pan > 0 and (last or rng.random() < 0.8):
                    pan = left_pan if last else min(left_pan, rng.choice([1, 1, 2]))
                    items.append(('cheese', code, 'QSO-PAN', pan, 120, None))
                    left_pan -= pan
                if items:
                    lines += order('Público en general', day, items, 'cash', False)
                    totals['orders'] += 1
            if offset == 1 and own_use:
                lines.append('    INSERT INTO cheese_stock_adjustments (cheese_batch_output_id, adjustment_date, reason, quantity, notes)'
                             f" SELECT o.id, {q(day)}, 'own_use', {own_use}, 'Panelas para la casa' FROM cheese_batch_outputs o JOIN products p ON p.id = o.product_id"
                             f" WHERE o.cheese_batch_id = v_batch AND p.sku = 'QSO-PAN';")
        lines += ['END', '$$;', '']

    lines += ['COMMIT;', '']
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines))
    return (f"Sanidad: {sum(1 for c in CAMPAIGNS if dt.date(today.year, c[0], c[1]) <= today)} campañas del rancho y "
            f"{sum(1 for v in VISITS if dt.date(today.year, v[0], 12) <= today)} visitas del veterinario en {today.year}.\n"
            f"Matanza: {slaughtered} cabritos en {len(runs)} jornadas; {len(sold_carcasses)} canales vendidas.\n"
            f"Cabritos en pie vendidos: {len(live_sales)}; cabritos machos pesados: {len(kid_weights)}.\n"
            f"Quesería: {totals['batches']} tandas ({totals['kg']:,.0f} kg), {totals['liters_bought']:,.0f} L de leche comprada; "
            f"{totals['orders']} ventas de queso.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('salida', help='Archivo .sql a generar, por ejemplo datos-privados/ejemplo-operacion.sql')
    parser.add_argument('--fecha', help='Día de referencia AAAA-MM-DD (el mismo que en generar_ejemplo_cabras.py)')
    args = parser.parse_args()
    today = dt.date.fromisoformat(args.fecha) if args.fecha else dt.date.today()
    print(write_sql(args.salida, today))
    print(f'SQL generado en {args.salida}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
