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
- Una visita del veterinario al mes (casi siempre el MVZ Salinas; cuando no puede, la MVZ Treviño o el MVZ Garza):
  revisión, desparasitación de cabras e inyecciones a enfermos.

Pesos y situación de ejemplo para lo que viene vacío: pesaje reciente según especie, sexo y edad; vaca sin cría
en «Libre en agostadero», con cría en «Encerrada con becerro» y becerros machos para venta en «Corral de engorda».

Retiros activos: dos vacas y una chiva seca tratadas con oxitetraciclina hace pocos días y un becerro
desparasitado con ivermectina, para ver los retiros vigentes en el tablero y en la ordeña.
Almacén de medicamentos: compras por envase, envases sacados al lugar de trabajo y envases terminados.

Matanza: cabritos machos en 4 jornadas; casi todas las canales vendidas a un restaurante.

Quesería y ventas (unos 2 meses):
- Leche comprada a 4 productores todos los días, de 60 a 120 litros cada uno, a $11 el litro; cada
  productor cambia con la temporada.
- Tanda un día sí y un día no (al día siguiente se entrega) con la ordeña y la leche comprada de esos dos días.
- Canasta de 90 a 100 kg por tanda en piezas de unos 5 kg (se anotan piezas y kilos); panela de 1 kg.
- Tienda 3B: 15 a 18 piezas de canasta (75 a 90 kg), pesadas al entregar, a $115 el kilo, por transferencia.
- Tres tiendas chicas: una pieza de canasta cuando les toca, a $115 el kilo, en efectivo, y asadero.
- Comprador de panela: de 8 a 12 panelas.
- Clientes de casa con encargo de 1 a 3 canastas; algunos llegan como pedidos de la página (folio).
- En la casa quedan unos kilos de canasta y de 4 a 7 panelas para la gente que viene a comprar.
- Consumo propio casi nulo: una panela de vez en cuando.
- Asadero: se compran de 60 a 75 piezas de medio kilo cada semana y se venden en tiendas y en la casa.
- Algunos cabritos machos vendidos en pie a $300 el kilo.
- Pedidos de la página de hoy: dos por confirmar y uno confirmado para mañana.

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

VETS = ['MVZ Jorge Salinas', 'MVZ Laura Treviño', 'MVZ Ricardo Garza']  # los de ejemplo de database.sql
MILK_PRICE = 11
CHEESE_PRICE_STORE = 115
LIVE_KID_PRICE = 300
CARCASS_PRICE = 350          # supuesto de ejemplo: precio por kg de canal
ASADERO_COST = 52            # costo por pieza de medio kilo de asadero
ASADERO_PRICE = 80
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
PACKAGES = {
    'Vacuna triple bovina': ('Frasco de 50 ml (10 dosis)', 380), 'Vacuna clostridial caprina': ('Frasco de 50 ml (25 dosis)', 320),
    'Repelente pour-on': ('Garrafa de 1 litro', 690), 'Bolfo spray': ('Lata de 400 ml', 210), 'Vitaminas ADE': ('Frasco de 100 ml', 260),
    'Complejo B': ('Frasco de 100 ml', 180), 'Ivermectina 1%': ('Frasco de 500 ml', 640), 'Oxitetraciclina LA': ('Frasco de 100 ml', 230),
}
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
    ('Sra. Lupita Garza', 3, 'Castaños, Coahuila', '866 101 1001'),
    ('Familia Treviño', 3, 'Castaños, Coahuila', '866 101 1002'),
    ('Don Ramiro Cárdenas', 3, 'Monclova, Coahuila', '866 101 1003'),
    ('Rosa Elena Villarreal', 3, None, '866 101 2001'),
    ('Marco Antonio Leal', 3, None, '866 101 2002'),
    ('Paty Rodríguez', 3, None, '866 101 2003'),
]
SHOPS = ['Abarrotes La Esperanza', 'Tienda Don Chuy', 'Miscelánea El Nogal']
HABITUAL = ['Sra. Lupita Garza', 'Familia Treviño', 'Don Ramiro Cárdenas']
WEB_CUSTOMERS = ['Rosa Elena Villarreal', 'Marco Antonio Leal', 'Paty Rodríguez']
PHONES = {name: phone for name, _, _, phone in CUSTOMERS}
# Productores de leche: litros con que empiezan la temporada y cuánto cambian por día (la leche baja al final del año).
MILK_SUPPLIERS = [('Productor Los Álamos', 112, -0.35), ('Productor El Mezquital', 98, -0.2),
                  ('Productor San Isidro', 80, 0.15), ('Productor La Noria', 70, 0.3)]
ASADERO_SUPPLIER = 'Quesos Asadero La Laguna'


def eligible(species: int, day: dt.date, extra: str = '') -> str:
    """Animales que estaban en el hato ese día (ya nacidos y sin baja antes), sin contar cabritos."""
    return (f"FROM animals a WHERE a.species_id = {species} AND a.deleted_at IS NULL "
            f"AND (a.birth_date IS NULL OR a.birth_date <= {q(day)}) "
            f"AND (a.exit_date IS NULL OR a.exit_date >= {q(day)}) "
            f"AND coalesce(a.production_stage, '') <> 'kid' {extra}")


def fill_sql(today: dt.date) -> list[str]:
    """Datos de ejemplo para lo que viene vacío: pesos y situación de los animales activos.

    - Peso: a quien no tiene ningún pesaje se le pone uno reciente según especie, sexo y edad (nota «Peso de ejemplo»);
      a las crías sin peso al nacer, uno normal (becerro 30–38 kg, cabrito 2.8–3.8 kg).
    - Situación: vaca sin cría al pie → «Libre en agostadero»; con cría de menos de 8 meses → «Encerrada con becerro»;
      becerros machos para venta → «Corral de engorda». Las de «Cuidado especial» no se mueven.
      Cabras sin situación: con cabrito de menos de 4 meses → «Con crías»; las demás → «Sin crías».
    """
    # Número pseudoaleatorio fijo por animal, de 0 a 1, para que cada carga dé los mismos pesos.
    r = "((('x' || substr(md5(a.id::text || '{salt}'), 1, 8))::bit(32)::bigint % 1000) / 1000.0)"
    months = f"((date_part('year', age({q(today)}::date, a.birth_date)) * 12 + date_part('month', age({q(today)}::date, a.birth_date))))"
    days = f"({q(today)}::date - a.birth_date)"
    weigh_day = q(today - dt.timedelta(days=6))
    cattle = (f"CASE WHEN a.birth_date IS NOT NULL AND {months} < 18 THEN 34 + {months} * 16 * (0.9 + 0.2 * {r.format(salt='w')})"
              f" WHEN a.sex = 'M' AND a.is_sire THEN 640 + 160 * {r.format(salt='w')}"
              f" WHEN a.sex = 'M' THEN 470 + 90 * {r.format(salt='w')}"
              f" ELSE 390 + 110 * {r.format(salt='w')} END")
    goats = (f"CASE WHEN a.birth_date IS NOT NULL AND {days} < 180 THEN coalesce(a.birth_weight_kg, 3.2) + {days} * 0.13 * (0.9 + 0.2 * {r.format(salt='w')})"
             f" WHEN a.birth_date IS NOT NULL AND {days} < 365 THEN 24 + 10 * {r.format(salt='w')}"
             f" WHEN a.sex = 'M' THEN 58 + 18 * {r.format(salt='w')}"
             f" ELSE 40 + 15 * {r.format(salt='w')} END")
    active = "a.deleted_at IS NULL AND a.lifecycle_status = 'active'"
    lot = lambda code: f"(SELECT id FROM animal_lots WHERE code = {q(code)})"
    calf_with = lambda species, max_days: (f"EXISTS (SELECT 1 FROM animals c WHERE c.dam_id = a.id AND c.deleted_at IS NULL AND c.lifecycle_status = 'active'"
                                          f" AND c.birth_date > {q(today - dt.timedelta(days=max_days))})")
    return [
        '-- Datos de ejemplo para lo vacío: peso al nacer, pesaje reciente y situación de los animales activos.',
        f"UPDATE animals a SET birth_weight_kg = round((CASE a.species_id WHEN 1 THEN 30 + 8 * {r.format(salt='n')} ELSE 2.8 + {r.format(salt='n')} END)::numeric, 1)"
        f" WHERE {active} AND a.birth_weight_kg IS NULL AND a.birth_event_id IS NOT NULL;",
        'INSERT INTO weight_records (animal_id, weighed_on, weight_kg, notes)'
        f" SELECT a.id, greatest({weigh_day}::date, coalesce(a.birth_date, {weigh_day}::date)), round((CASE a.species_id WHEN 1 THEN {cattle} ELSE {goats} END)::numeric, 1), 'Peso de ejemplo'"
        f" FROM animals a WHERE {active} AND NOT EXISTS (SELECT 1 FROM weight_records w WHERE w.animal_id = a.id AND w.deleted_at IS NULL);",
        f"UPDATE animals a SET lot_id = CASE WHEN {calf_with(1, 240)} THEN {lot('BOV-BECERRO')} ELSE {lot('BOV-AGOSTADERO')} END"
        f" WHERE {active} AND a.species_id = 1 AND a.sex = 'F' AND (a.birth_date IS NULL OR a.birth_date <= {q(today - dt.timedelta(days=540))})"
        f" AND a.lot_id IS DISTINCT FROM {lot('BOV-CUIDADO')};",
        f"UPDATE animals a SET lot_id = {lot('BOV-ENGORDA')} FROM v_calf_sale_candidates v"
        f" WHERE v.animal_id = a.id AND a.lot_id IS DISTINCT FROM {lot('BOV-CUIDADO')};",
        f"UPDATE animals a SET lot_id = {lot('BOV-AGOSTADERO')} WHERE {active} AND a.species_id = 1 AND a.lot_id IS NULL;",
        f"UPDATE animals a SET lot_id = CASE WHEN a.sex = 'F' AND {calf_with(2, 120)} THEN {lot('CAB-CRIAS')}"
        f" WHEN a.birth_date > {q(today - dt.timedelta(days=120))} THEN {lot('CAB-CRIAS')} ELSE {lot('CAB-SIN-CRIAS')} END"
        f" WHERE {active} AND a.species_id = 2 AND a.lot_id IS NULL;",
        '',
    ]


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
        # Casi siempre viene el de cabecera; cuando no puede, viene otro.
        vet = VETS[0] if month % 4 else VETS[1 + (month // 4) % 2]
        med_cost = sum(250 * len(item[4]) * (item[3] or 20) // 4 for item in usable)
        notes = '; '.join(item[2] for item in usable)
        lines += ['DO $$', 'DECLARE v_visit integer; v_count integer;', 'BEGIN',
                  '    INSERT INTO vet_visits (visit_date, veterinarian_id, service_fee, medication_cost, notes)',
                  f'    SELECT {q(day)}, id, {fee}, {med_cost}, {q(notes[:255])} FROM veterinarians WHERE full_name = {q(vet)} RETURNING id INTO v_visit;']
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

    lines.append('-- Retiros vigentes: tratamientos de los últimos días (las chivas tratadas no se están ordeñando).')
    recent = [
        (today - dt.timedelta(days=3), 1, 'illness', 'Neumonía: tos y fiebre', 2, 'Oxitetraciclina LA', '20 ml', ''),
        (today - dt.timedelta(days=9), 1, 'deworming', 'Desparasitación de becerro flaco', 1, 'Ivermectina 1%', '3 ml', "AND a.birth_date > " + q(today - dt.timedelta(days=300))),
        (today - dt.timedelta(days=2), 2, 'illness', 'Mastitis en chiva seca', 1, 'Oxitetraciclina LA', '5 ml',
         "AND a.sex = 'F' AND NOT EXISTS (SELECT 1 FROM milk_records r JOIN milk_lots l ON l.id = r.milk_lot_id "
         f"WHERE r.animal_id = a.id AND l.collection_date >= {q(today - dt.timedelta(days=20))})"),
    ]
    for day, species, kind, diagnosis, count, product, dose, extra in recent:
        milk, meat = SUPPLY[product]
        lines += [
            'WITH ev AS (',
            '    INSERT INTO health_events (animal_id, event_date, event_type, diagnosis)',
            f"    SELECT x.id, {q(day)}, {q(kind)}, {q(diagnosis)} FROM (SELECT a.id {eligible(species, day, extra + " AND a.lifecycle_status = 'active'")}"
            f" ORDER BY md5(a.id::text || {q(diagnosis)}) LIMIT {count}) x",
            '    RETURNING id)',
            'INSERT INTO treatments (health_event_id, supply_id, dose, milk_withdrawal_days, meat_withdrawal_days)',
            f'SELECT ev.id, s.id, {q(dose)}, {milk}, {meat} FROM ev, supplies s WHERE s.commercial_name = {q(product)};',
            '',
        ]

    lines.append('-- Almacén de medicamentos: envases comprados, sacados al lugar de trabajo y terminados.')
    for name, (package, cost) in PACKAGES.items():
        lines.append(f'UPDATE supplies SET package_description = {q(package)} WHERE commercial_name = {q(name)} AND package_description IS NULL;')
    plan = [((1, 8), 'purchase', 4), ((1, 9), 'take_out', 1), ((4, 2), 'finished', 1), ((4, 3), 'take_out', 1),
            ((7, 1), 'purchase', 3), ((8, 20), 'finished', 1), ((8, 21), 'take_out', 1)]
    for index, (name, (package, cost)) in enumerate(PACKAGES.items()):
        for (month, day_num), kind, quantity in plan:
            day = dt.date(today.year, month, min(28, day_num + index))
            if day > today:
                continue
            unit = cost if kind == 'purchase' else None
            note = {'purchase': 'Compra en la forrajera', 'take_out': 'Al botiquín del corral', 'finished': 'Envase vacío'}[kind]
            lines.append('INSERT INTO supply_movements (supply_id, movement_date, movement_type, quantity, unit_cost, notes)'
                         f' SELECT id, {q(day)}, {q(kind)}, {quantity}, {q(unit)}, {q(note)} FROM supplies WHERE commercial_name = {q(name)};')
    lines.append('')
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
              'SELECT x.name FROM (VALUES ' + ', '.join(f'({q(n)})' for n in [*(m[0] for m in MILK_SUPPLIERS), ASADERO_SUPPLIER]) + ') x(name)',
              'WHERE NOT EXISTS (SELECT 1 FROM suppliers s WHERE lower(s.company_name) = lower(x.name));', '']

    def order(customer: str, day: dt.date, items: list[tuple], method: str, delivery: bool, notes: str | None = None,
              ordered_on: dt.date | None = None) -> list[str]:
        """Pedido entregado y pagado. items: (tipo, ...) — ('cheese', código de tanda, sku, cantidad, precio, piezas),
        ('purchase', código de compra, cantidad, precio), ('animal', arete, kg, precio) o ('carcass', arete, precio).
        ordered_on: día del encargo, si se pidió antes de la entrega."""
        total = 0.0
        body = ['    INSERT INTO orders (customer_id, order_date, estimated_delivery_date, order_status, delivery_type, delivery_address, notes)',
                f"    SELECT id, {q(ordered_on or day)}, {q(day) if ordered_on else 'NULL'}, 'confirmed', {q('delivery' if delivery else 'pickup')}, "
                f"{q('Castaños, Coahuila') if delivery else 'NULL'}, {q(notes)} FROM customers WHERE legal_name = {q(customer)} RETURNING id INTO v_order;"]
        for item in items:
            if item[0] == 'purchase':
                _, code, quantity, price = item
                total += round(quantity * price, 2)
                body.append('    INSERT INTO order_items (order_id, product_id, cheese_purchase_id, quantity, unit_price)'
                            f' SELECT v_order, product_id, id, {quantity}, {price} FROM cheese_purchases WHERE code = {q(code)};')
                continue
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
    for recent_day in (today - dt.timedelta(days=16), today - dt.timedelta(days=2)):
        taken = {k.tag for _, group in runs for k in group}
        recent = [k for k in current if age(k, recent_day) >= 40 and k.tag not in taken][:3]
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
    lines.append('-- Leche comprada todos los días a 4 productores (60 a 120 L cada uno).')
    days = sorted(own_milk)
    start = days[0]
    bought_by_day: dict[dt.date, float] = {}
    for day in days:
        for number, (supplier, base, trend) in enumerate(MILK_SUPPLIERS, start=1):
            liters = round(min(120, max(60, base + trend * (day - start).days + rng.uniform(-9, 9))))
            bought_by_day[day] = bought_by_day.get(day, 0) + liters
            lines.append('INSERT INTO milk_purchases (code, supplier_id, purchase_date, liters, price_per_liter, notes)'
                         f" SELECT {q(f'CL-{day:%Y%m%d}-{number}')}, id, {q(day)}, {liters}, {MILK_PRICE}, 'Leche de cabra' FROM suppliers WHERE company_name = {q(supplier)};")
    lines.append('')

    lines.append('-- Asadero comprado cada semana: de 60 a 75 piezas de medio kilo.')
    asadero: list[list] = []  # [código, piezas que quedan]
    asadero_days = {start + dt.timedelta(days=7 * week) for week in range((today - start).days // 7 + 1)}
    totals = {'batches': 0, 'kg': 0.0, 'pieces': 0, 'liters_bought': sum(bought_by_day.values()), 'orders': 0, 'asadero_in': 0, 'asadero_out': 0, 'web': 0}

    def buy_asadero(day: dt.date) -> None:
        pieces = rng.randint(60, 75)
        code = f'CA-{day:%Y%m%d}'
        asadero.append([code, pieces])
        totals['asadero_in'] += pieces
        lines.append('INSERT INTO cheese_purchases (code, supplier_id, product_id, purchase_date, quantity, unit_cost, notes)'
                     f" SELECT {q(code)}, s.id, p.id, {q(day)}, {pieces}, {ASADERO_COST}, 'Piezas de medio kilo' FROM suppliers s, products p"
                     f" WHERE s.company_name = {q(ASADERO_SUPPLIER)} AND p.sku = 'QSO-ASA';")

    def take_asadero(wanted: int) -> list[tuple]:
        items = []
        for entry in asadero:
            if wanted <= 0:
                break
            take = min(wanted, entry[1])
            if take > 0:
                items.append(('purchase', entry[0], take, ASADERO_PRICE))
                entry[1] -= take
                wanted -= take
                totals['asadero_out'] += take
        return items

    lines.append('-- Tandas un día sí y otro no (de 110 a 127 kg), y entregas al día siguiente.')
    cheese_days = [d for d in days if (today - d).days % 2 == 1 and (d - dt.timedelta(days=1)) in own_milk]
    web_count: dict[dt.date, int] = {}
    # Mostrador de la casa: piezas de canasta (kg que quedan) y panelas que quedan, de la tanda más vieja a la más nueva.
    counter_can: list[list] = []
    counter_pan: list[list] = []

    def take(pool: list[list], sku: str, wanted: float, price: float) -> list[tuple]:
        items = []
        for entry in pool:
            if wanted <= 0.001:
                break
            amount = round(min(wanted, entry[1]), 2)
            if amount > 0:
                items.append(('cheese', entry[0], sku, amount, price, None))
                entry[1] = round(entry[1] - amount, 2)
                wanted = round(wanted - amount, 2)
        pool[:] = [entry for entry in pool if entry[1] > 0.001]
        return items

    for made in cheese_days:
        deliver = made + dt.timedelta(days=1)
        for day in sorted(d for d in asadero_days if d <= made):
            buy_asadero(day)
            asadero_days.discard(day)
        # Piezas de canasta de 4.7 a 5.2 kg; panela de 1 kg (unas 20). Total de la tanda: 110 a 127 kg.
        target = rng.uniform(110, 127)
        panelas = rng.choice([19, 20, 20, 20, 21, 22])
        canasta_pieces: list[float] = []
        while sum(canasta_pieces) < target - panelas - 2.4:
            canasta_pieces.append(round(rng.uniform(4.7, 5.2), 2))
        rng.shuffle(canasta_pieces)
        # Reparto: 14 a la tienda grande (3B), una a cada tienda chica y el resto al mostrador de la casa.
        n3b = min(rng.choice([13, 14, 14, 14, 15]), len(canasta_pieces) - 5)
        pieces_3b = canasta_pieces[:n3b]
        shop_pieces = dict(zip(SHOPS, canasta_pieces[n3b:n3b + len(SHOPS)]))
        home_pieces = canasta_pieces[n3b + len(SHOPS):]
        encargo = None
        if rng.random() < 0.35 and len(home_pieces) >= 3:
            web = rng.random() < 0.4
            count = rng.choice([1, 1, 2])
            encargo = (rng.choice(WEB_CUSTOMERS if web else HABITUAL), home_pieces[:count], web)
            home_pieces = home_pieces[count:]
        canasta = round(sum(canasta_pieces), 2)
        panela_buyer = rng.choice([9, 10, 10, 10, 11])
        own_panela = 1 if rng.random() < 0.1 else 0
        panela_home = panelas - panela_buyer - own_panela
        own = round(own_milk[made - dt.timedelta(days=1)] + own_milk[made], 2)
        bought = bought_by_day[made - dt.timedelta(days=1)] + bought_by_day[made]
        code = f'QF-{made:%Y%m%d}'
        lines += ['DO $$', 'DECLARE v_batch integer; v_order integer;', 'BEGIN',
                  '    INSERT INTO cheese_batches (code, made_on, liters_used, notes)'
                  f" VALUES ({q(code)}, {q(made)}, {round(own + bought, 2)}, 'Tanda de ejemplo') RETURNING id INTO v_batch;",
                  '    INSERT INTO cheese_batch_milk (cheese_batch_id, milk_lot_id, liters)'
                  f" SELECT v_batch, id, total_liters FROM milk_lots WHERE collection_date IN ({q(made - dt.timedelta(days=1))}, {q(made)}) AND deleted_at IS NULL;",
                  '    INSERT INTO cheese_batch_milk (cheese_batch_id, milk_purchase_id, liters)'
                  f" SELECT v_batch, id, liters FROM milk_purchases WHERE purchase_date IN ({q(made - dt.timedelta(days=1))}, {q(made)}) AND code LIKE 'CL-%' AND deleted_at IS NULL;",
                  '    INSERT INTO cheese_batch_outputs (cheese_batch_id, product_id, quantity, pieces)'
                  f" SELECT v_batch, id, CASE sku WHEN 'QSO-CAN' THEN {canasta} ELSE {panelas} END, CASE sku WHEN 'QSO-CAN' THEN {len(canasta_pieces)} END"
                  " FROM products WHERE sku IN ('QSO-CAN', 'QSO-PAN');"]
        totals['batches'] += 1
        totals['kg'] += canasta + panelas
        totals['pieces'] += len(canasta_pieces)
        counter_can.append([code, round(sum(home_pieces), 2)])
        counter_pan.append([code, panela_home])
        if deliver > today:
            lines += ['END', '$$;', '']
            continue
        sales = [('Tienda 3B', [('cheese', code, 'QSO-CAN', round(sum(pieces_3b), 2), CHEESE_PRICE_STORE, len(pieces_3b))], 'transfer', True,
                  f'{len(pieces_3b)} piezas pesadas al entregar', None)]
        for shop in SHOPS:
            items = [('cheese', code, 'QSO-CAN', shop_pieces[shop], CHEESE_PRICE_STORE, 1)] if shop in shop_pieces else []
            items += take_asadero(rng.randint(3, 6))
            if items:
                sales.append((shop, items, 'cash', True, None, None))
        sales.append(('Comprador de panela', [('cheese', code, 'QSO-PAN', panela_buyer, 120, None)], 'cash', False, None, None))
        if encargo:
            customer, kgs, web = encargo
            sales.append((customer, [('cheese', code, 'QSO-CAN', round(sum(kgs), 2), 120, len(kgs))], rng.choice(['cash', 'transfer']), False,
                          f'Encargo de {len(kgs)} {"canasta" if len(kgs) == 1 else "canastas"}', made))
        for customer, items, method, delivery, notes, ordered_on in sales:
            lines += order(customer, deliver, items, method, delivery, notes, ordered_on)
            totals['orders'] += 1
            if encargo and customer == encargo[0] and encargo[2]:
                web_count[made] = web_count.get(made, 0) + 1
                kg = round(sum(encargo[1]), 2)
                folio = f'SC-{made:%y%m%d}-{web_count[made]:03d}'
                lines += ['    INSERT INTO web_orders (folio, customer_name, phone, delivery_type, total_kg, web_status, scheduled_date, handoff, customer_id, order_id, created_at)'
                          f" SELECT {q(folio)}, legal_name, phone, 'pickup', {kg}, 'completed', {q(deliver)}, 'pickup', id, v_order, {q(f'{made} 10:{rng.randint(10, 59)}:00')}::timestamptz"
                          f' FROM customers WHERE legal_name = {q(customer)} RETURNING id INTO v_order;',
                          "    INSERT INTO web_order_items (web_order_id, product_id, quantity, pieces) SELECT v_order, id, " + f"{kg}, {len(encargo[1])} FROM products WHERE sku = 'QSO-CAN';"]
                totals['web'] += 1
        # Mostrador: la gente viene por un kilito ($120), medio kilo o $50 (unos 420 g), panelas y asadero; ese día y el siguiente.
        for offset in (0, 1):
            day = deliver + dt.timedelta(days=offset)
            if day > today:
                break
            stock_kg = sum(entry[1] for entry in counter_can)
            demand_kg = rng.uniform(3.5, 5.5) + (4 if stock_kg > 30 else 0)
            stock_pan = sum(entry[1] for entry in counter_pan)
            demand_pan = rng.randint(5, 7) + (2 if stock_pan > 14 else 0)
            visits = 1 if day == today else rng.randint(8, 12)
            for _ in range(visits):
                if demand_kg <= 0 and demand_pan <= 0:
                    break
                items = []
                if demand_kg > 0 and rng.random() < 0.85:
                    kg = rng.choice([1.0, 1.0, 1.0, 0.5, 0.42, 1.5, 2.0])
                    items += take(counter_can, 'QSO-CAN', kg, 120)
                    demand_kg -= kg
                if demand_pan > 0 and rng.random() < 0.75:
                    items += take(counter_pan, 'QSO-PAN', 1, 120)
                    demand_pan -= 1
                if rng.random() < 0.35:
                    items += take_asadero(rng.choice([1, 1, 2]))
                if items:
                    lines += order('Público en general', day, items, 'cash', False)
                    totals['orders'] += 1
            if offset == 1 and own_panela:
                lines.append('    INSERT INTO cheese_stock_adjustments (cheese_batch_output_id, adjustment_date, reason, quantity, notes)'
                             f" SELECT o.id, {q(day)}, 'own_use', 1, 'Una panela para la casa' FROM cheese_batch_outputs o JOIN products p ON p.id = o.product_id"
                             f" WHERE o.cheese_batch_id = v_batch AND p.sku = 'QSO-PAN';")
        lines += ['END', '$$;', '']

    # ------------------------------------------------------------ Pedidos de la página de hoy
    lines.append('-- Pedidos de la página: dos por confirmar y uno confirmado y apartado (encargo) para mañana.')
    seq = 1
    for name, phone, kind, city, address, requested, status, items, notes in [
        ('Karla Sánchez', '866 222 1100', 'pickup', None, None, None, 'pending', [('QSO-CAN', 1, None), ('QSO-PAN', 2, None)], 'Paso saliendo del trabajo'),
        ('Javier Ramos', '866 333 4455', 'delivery', 'Monclova', 'Col. Guadalupe, calle Zaragoza 512', today + dt.timedelta(days=1), 'pending',
         [('QSO-CAN', 10, 2), ('QSO-PAN', 3, None)], None),
        ('Lorena Garza', '866 444 9900', 'pickup', None, None, None, 'confirmed', [('QSO-CAN', 5, 1), ('QSO-PAN', 4, None)], 'Para una fiesta'),
    ]:
        kg = sum(qty for _, qty, _ in items)
        folio = f'SC-{today:%y%m%d}-{seq:03d}'
        seq += 1
        reserve = status == 'confirmed'
        lines += ['DO $$', 'DECLARE v_web integer; v_order integer;', 'BEGIN',
                  '    INSERT INTO web_orders (folio, customer_name, phone, delivery_type, delivery_city, delivery_address, requested_date, total_kg, web_status, scheduled_date, response_notes, customer_notes)',
                  f"    VALUES ({q(folio)}, {q(name)}, {q(phone)}, {q(kind)}, {q(city)}, {q(address)}, {q(requested)}, {kg}, {q(status)},"
                  f" {q(today + dt.timedelta(days=1)) if reserve else 'NULL'}, {q('Queda apartado para mañana' if reserve else None)}, {q(notes)}) RETURNING id INTO v_web;",
                  *[f'    INSERT INTO web_order_items (web_order_id, product_id, quantity, pieces) SELECT v_web, id, {qty}, {q(pieces)} FROM products WHERE sku = {q(sku)};'
                    for sku, qty, pieces in items]]
        if reserve:
            # Apartado: un encargo de ventas con lo que queda en el mostrador, para que no se venda a otro.
            reserved = take(counter_can, 'QSO-CAN', 5, 120) + take(counter_pan, 'QSO-PAN', 4, 120)
            lines += [f"    INSERT INTO customers (customer_type_id, legal_name, phone) SELECT 3, {q(name)}, {q(phone)} WHERE NOT EXISTS (SELECT 1 FROM customers WHERE legal_name = {q(name)});",
                      '    INSERT INTO orders (customer_id, order_date, estimated_delivery_date, order_status, delivery_type, notes)'
                      f" SELECT id, {q(today)}, {q(today + dt.timedelta(days=1))}, 'confirmed', 'pickup', {q(f'Pedido web {folio}')} FROM customers WHERE legal_name = {q(name)} RETURNING id INTO v_order;"]
            for _, code, sku, quantity, price, _ in reserved:
                lines.append('    INSERT INTO order_items (order_id, product_id, cheese_batch_output_id, quantity, unit_price)'
                             f" SELECT v_order, o.product_id, o.id, {quantity}, {price} FROM cheese_batch_outputs o JOIN cheese_batches b ON b.id = o.cheese_batch_id"
                             f" JOIN products p ON p.id = o.product_id WHERE b.code = {q(code)} AND p.sku = {q(sku)};")
            lines.append(f"    UPDATE web_orders SET order_id = v_order, customer_id = (SELECT id FROM customers WHERE legal_name = {q(name)}) WHERE id = v_web;")
        lines += ['END', '$$;', '']
    totals['counter_kg'] = round(sum(entry[1] for entry in counter_can), 1)
    totals['counter_pan'] = sum(entry[1] for entry in counter_pan)

    lines += fill_sql(today)
    lines += ['COMMIT;', '']
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines))
    return (f"Sanidad: {sum(1 for c in CAMPAIGNS if dt.date(today.year, c[0], c[1]) <= today)} campañas del rancho y "
            f"{sum(1 for v in VISITS if dt.date(today.year, v[0], 12) <= today)} visitas del veterinario en {today.year}.\n"
            f"Matanza: {slaughtered} cabritos en {len(runs)} jornadas; {len(sold_carcasses)} canales vendidas.\n"
            f"Cabritos en pie vendidos: {len(live_sales)}; cabritos machos pesados: {len(kid_weights)}.\n"
            f"Quesería: {totals['batches']} tandas ({totals['kg']:,.0f} kg, {totals['pieces']} piezas de canasta), "
            f"{totals['liters_bought']:,.0f} L de leche comprada; {totals['orders']} ventas de queso; {totals['web']} pedidos de la página.\n"
            f"Asadero: {totals['asadero_in']} piezas compradas y {totals['asadero_out']} vendidas.\n"
            f"Queda en el mostrador: {totals['counter_kg']} kg de canasta y {totals['counter_pan']} panelas (sin lo apartado).")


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
