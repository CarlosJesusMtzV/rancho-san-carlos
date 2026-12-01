#!/usr/bin/env python3
"""Genera un SQL con cabras de EJEMPLO (no reales) para probar partos y ordeña.

Crea, con aretes que empiezan con EJ- para distinguirlas del ganado real:
- 2 sementales: uno Alpino y uno Nubio.
- 63 cabras Alpinas y Nubias:
  * 20 paridas en las últimas semanas, con 1 o 2 cabritos cada una (padre: el semental de su raza).
    Están en «Con crías» y se ordeñan a partir del 4.º día después del parto (antes es calostro).
  * 25 adultas preñadas, ya secas: parieron hace unos 10 a 11 meses (sus cabritos se vendieron) y
    dejaron de ordeñarse 60 días antes de su parto esperado, que queda anotado en sus señas.
  * 18 cabrillas de 7 a 11 meses: nunca han parido y no se ordeñan.
- Ordeñas diarias de los últimos 60 días (lotes LL-AAAAMMDD) con solo las cabras que se podían
  ordeñar cada día: Alpina unos 2.5 L y Nubia unos 1.8 L al día, menos al final de la lactancia.

Las fechas se calculan a partir del día en que se genera. Mismo resultado cada vez (semilla fija).

Uso:
    python scripts/generar_ejemplo_cabras.py datos-privados/ejemplo-cabras.sql
Después de cargar el esquema (y, si quieres, el ganado real):
    docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ejemplo-cabras.sql
"""

from __future__ import annotations

import argparse
import datetime as dt
import random
import sys
from dataclasses import dataclass

COLOSTRUM_DAYS = 4          # igual que MilkingService.ColostrumDays
DRY_DAYS = 60               # periodo seco antes del parto
MILK_DAYS = 60              # días de ordeña que se generan
GESTATION_DAYS = 150

DOE_NAMES = [
    'Canela', 'Perla', 'Luna', 'Estrella', 'Nube', 'Paloma', 'Bonita', 'Chula', 'Güera', 'Pinta',
    'Morena', 'Coqueta', 'Lucera', 'Manchas', 'Princesa', 'Rosita', 'Blanca', 'Chispa', 'Duquesa', 'Flor',
    'Gacela', 'Golondrina', 'Jarocha', 'Linda', 'Margarita', 'Mora', 'Negrita', 'Nieve', 'Pecas', 'Pluma',
    'Reina', 'Sirena', 'Tórtola', 'Violeta', 'Zarca', 'Almendra', 'Brisa', 'Cereza', 'Dalia', 'Fresa',
    'Gaviota', 'Huesuda', 'Jacinta', 'Lupita', 'Mariposa', 'Nena', 'Orejona', 'Panchita', 'Quintana', 'Ramona',
    'Sombra', 'Trigueña', 'Urraca', 'Vaquita', 'Xóchitl', 'Yegüita', 'Zorrita', 'Azucena', 'Bellota', 'Camelia',
    'Dorada', 'Esperanza', 'Fina',
]
MARKS = {
    'Alpina': ['Café con raya negra en el lomo', 'Cara negra y cuerpo café', 'Blanca con manchas cafés',
               'Negra con patas blancas', 'Café claro, orejas paradas'],
    'Nubia': ['Orejas largas caídas, café rojizo', 'Negra con orejas colgantes', 'Pinta blanca y café, nariz romana',
              'Café con manchas blancas, orejas largas', 'Gris con orejas caídas'],
}


@dataclass
class Goat:
    tag: str
    name: str | None
    breed: str
    sex: str
    birth_date: dt.date
    stage: str
    lot: str | None
    markings: str
    is_sire: bool = False
    lifecycle: str = 'active'
    exit_date: dt.date | None = None
    dam: str | None = None
    sire: str | None = None
    birth_weight: float | None = None
    # Para la ordeña de ejemplo
    last_birth: dt.date | None = None
    dry_from: dt.date | None = None
    daily: float = 0


@dataclass
class Birth:
    dam: str
    sire: str
    date: dt.date
    kids: list[Goat]


def generate(today: dt.date) -> tuple[list[Goat], list[Birth], list[tuple[dt.date, list[tuple[str, float]]]]]:
    rng = random.Random(2026)
    bucks = {
        'Alpina': Goat('EJ-S01', 'Capitán', 'Alpina', 'M', today - dt.timedelta(days=3 * 365 + 40), 'buck', 'CAB-SIN-CRIAS',
                       'Ejemplo. Semental alpino, café con raya negra', is_sire=True),
        'Nubia': Goat('EJ-S02', 'Moro', 'Nubia', 'M', today - dt.timedelta(days=4 * 365 + 10), 'buck', 'CAB-SIN-CRIAS',
                      'Ejemplo. Semental nubio, negro con orejas largas', is_sire=True),
    }
    goats: list[Goat] = list(bucks.values())
    births: list[Birth] = []
    kid_number = 0

    def add_kids(dam: Goat, date: dt.date, sold: bool) -> None:
        nonlocal kid_number
        count = 2 if rng.random() < 0.45 else 1
        kids = []
        for _ in range(count):
            kid_number += 1
            sex = rng.choice('MF')
            kid = Goat(f'EJ-K{kid_number:03d}', None, dam.breed, sex, date, 'kid', 'CAB-CRIAS',
                       'Ejemplo. ' + rng.choice(MARKS[dam.breed]), dam=dam.tag, sire=bucks[dam.breed].tag,
                       birth_weight=round(rng.uniform(2.6, 4.2) - (0.4 if count == 2 else 0), 1))
            if sold:
                kid.lifecycle, kid.exit_date, kid.lot = 'sold', date + dt.timedelta(days=rng.randint(55, 75)), None
            kids.append(kid)
        births.append(Birth(dam.tag, bucks[dam.breed].tag, date, kids))
        goats.extend(kids)

    breeds = ['Alpina' if i % 2 == 0 else 'Nubia' for i in range(63)]
    rng.shuffle(breeds)
    for index, breed in enumerate(breeds):
        tag, name = f'EJ-{index + 1:03d}', DOE_NAMES[index]
        marks = 'Ejemplo. ' + rng.choice(MARKS[breed])
        base_milk = rng.gauss(2.5, 0.35) if breed == 'Alpina' else rng.gauss(1.8, 0.25)
        if index < 20:
            # Temporada de partos: las últimas 9 semanas, más partos al principio.
            kidding = today - dt.timedelta(days=int(5 + rng.triangular(0, 60, 45)))
            doe = Goat(tag, name, breed, 'F', today - dt.timedelta(days=rng.randint(2 * 365, 6 * 365)),
                       'milking_doe', 'CAB-CRIAS', marks, last_birth=kidding, daily=base_milk)
            goats.append(doe)
            add_kids(doe, kidding, sold=False)
        elif index < 45:
            # Preñadas y secas: parto esperado en 5 a 55 días; se secaron 60 días antes.
            expected = today + dt.timedelta(days=rng.randint(5, 55))
            last = expected - dt.timedelta(days=GESTATION_DAYS + rng.randint(160, 200))
            dry_from = expected - dt.timedelta(days=DRY_DAYS)
            doe = Goat(tag, name, breed, 'F', today - dt.timedelta(days=rng.randint(2 * 365, 7 * 365)), 'dry_doe',
                       'CAB-SIN-CRIAS', f'{marks}. Preñada: parto esperado aprox. {expected:%d/%m/%Y}; seca desde el {dry_from:%d/%m/%Y}',
                       last_birth=last, dry_from=dry_from, daily=base_milk * 0.5)
            goats.append(doe)
            add_kids(doe, last, sold=True)
        else:
            # Cabrillas de 7 a 11 meses: no han parido, no dan leche.
            goats.append(Goat(tag, name, breed, 'F', today - dt.timedelta(days=rng.randint(210, 330)), 'doeling',
                              'CAB-SIN-CRIAS', marks))

    milkings = []
    for offset in range(MILK_DAYS, 0, -1):
        day = today - dt.timedelta(days=offset)
        records = []
        for goat in goats:
            if goat.sex != 'F' or goat.last_birth is None or goat.lifecycle != 'active':
                continue
            if day < goat.last_birth + dt.timedelta(days=COLOSTRUM_DAYS):
                continue  # calostro o aún no paría
            if goat.dry_from and day >= goat.dry_from:
                continue  # periodo seco
            days_in_milk = (day - goat.last_birth).days
            curve = min(1.0, 0.75 + days_in_milk / 120) if goat.dry_from is None else max(0.45, 1 - (day - (goat.dry_from - dt.timedelta(days=60))).days / 150)
            records.append((goat.tag, max(0.3, goat.daily * curve * rng.uniform(0.9, 1.1))))
        if records:
            milkings.append((day, records))
    return goats, births, milkings


def q(value) -> str:
    if value is None:
        return 'NULL'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dt.date):
        return f"'{value.isoformat()}'"
    return "'" + str(value).replace("'", "''") + "'"


def animal_values(goats: list[Goat]) -> str:
    return ',\n'.join(
        '    (' + ', '.join(q(v) for v in (g.tag, g.name, g.markings, g.breed, g.sex, g.is_sire, g.birth_date, g.stage,
                                         g.lot, g.lifecycle, g.exit_date, g.birth_weight)) + ')'
        for g in goats)


def insert_animals(goats: list[Goat]) -> list[str]:
    return [
        'INSERT INTO animals (visual_tag, name, markings, species_id, breed_id, lot_id, sex, is_sire, birth_date,',
        '                     production_stage, origin, lifecycle_status, exit_date, birth_weight_kg)',
        'SELECT v.tag, v.name, v.markings, 2, b.id, l.id, v.sex, v.is_sire, v.birth_date::date, v.stage,',
        "       CASE WHEN v.tag LIKE 'EJ-K%' THEN 'born_on_ranch' ELSE 'purchased' END, v.lifecycle, v.exit_date::date, v.weight::numeric",
        'FROM (VALUES',
        animal_values(goats),
        ') AS v(tag, name, markings, breed, sex, is_sire, birth_date, stage, lot, lifecycle, exit_date, weight)',
        'JOIN breeds b ON b.species_id = 2 AND b.name = v.breed',
        'LEFT JOIN animal_lots l ON l.code = v.lot AND l.deleted_at IS NULL;',
        '',
    ]


def write_sql(path: str, today: dt.date) -> str:
    goats, births, milkings = generate(today)
    adults = [g for g in goats if not g.tag.startswith('EJ-K')]
    kids = [g for g in goats if g.tag.startswith('EJ-K')]
    first_day = milkings[0][0]
    lines = [
        '-- DATOS DE EJEMPLO (no reales): cabras EJ-, sus partos y ordeñas.',
        f'-- Generado el {today:%d/%m/%Y} por scripts/generar_ejemplo_cabras.py; las fechas son relativas a ese día.',
        '-- Uso: docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ejemplo-cabras.sql',
        '',
        'BEGIN;',
        '',
        'DO $$',
        'BEGIN',
        "    IF NOT EXISTS (SELECT 1 FROM breeds WHERE species_id = 2 AND name IN ('Alpina', 'Nubia') HAVING count(*) = 2) THEN",
        "        RAISE EXCEPTION 'Faltan las razas Alpina y Nubia: aplica la migración 09.';",
        '    END IF;',
        "    IF EXISTS (SELECT 1 FROM animals WHERE visual_tag LIKE 'EJ-%') THEN",
        "        RAISE EXCEPTION 'Los datos de ejemplo ya están cargados (hay aretes EJ-).';",
        '    END IF;',
        f"    IF EXISTS (SELECT 1 FROM milk_lots WHERE deleted_at IS NULL AND collection_date >= {q(first_day)}) THEN",
        f"        RAISE EXCEPTION 'Ya hay ordeñas desde el {first_day:%d/%m/%Y}: los ejemplos chocarían con ellas.';",
        '    END IF;',
        'END',
        '$$;',
        '',
        f'-- {len(adults)} cabras adultas y cabrillas, y 2 sementales.',
        *insert_animals(adults),
        '-- Partos (padre: el semental de la raza de la madre).',
        'INSERT INTO birth_events (dam_id, sire_id, birth_date, offspring_count)',
        'SELECT m.id, s.id, x.birth_date::date, x.kids::smallint',
        'FROM (VALUES',
        ',\n'.join(f'    ({q(b.dam)}, {q(b.sire)}, {q(b.date)}, {len(b.kids)})' for b in births),
        ') AS x(dam, sire, birth_date, kids)',
        'JOIN animals m ON m.visual_tag = x.dam',
        'JOIN animals s ON s.visual_tag = x.sire;',
        '',
        f'-- {len(kids)} cabritos: los de este año siguen en el hato; los del año pasado se vendieron.',
        *insert_animals(kids),
        'UPDATE animals c SET dam_id = m.id, sire_id = s.id, birth_event_id = b.id',
        'FROM (VALUES',
        ',\n'.join(f'    ({q(k.tag)}, {q(k.dam)}, {q(k.sire)})' for k in kids),
        ') AS x(kid, dam, sire)',
        'JOIN animals m ON m.visual_tag = x.dam',
        'JOIN animals s ON s.visual_tag = x.sire',
        'JOIN birth_events b ON b.dam_id = m.id AND b.deleted_at IS NULL',
        'WHERE c.visual_tag = x.kid AND b.birth_date = c.birth_date;',
        '',
        f'-- {len(milkings)} ordeñas diarias: solo cabras paridas hace 4 días o más y que no están secas.',
        'INSERT INTO milk_lots (code, collection_date, total_liters, notes)',
        'VALUES',
        ',\n'.join(f"    ('LL-{day:%Y%m%d}', {q(day)}, {round(sum(l for _, l in recs), 2)}, 'Ordeña de ejemplo')" for day, recs in milkings) + ';',
        '',
        'INSERT INTO milk_records (milk_lot_id, animal_id, species_id)',
        'SELECT l.id, a.id, 2',
        'FROM (VALUES',
        ',\n'.join(f"    ('LL-{day:%Y%m%d}', {q(tag)})" for day, recs in milkings for tag, _ in recs),
        ') AS x(code, tag)',
        'JOIN milk_lots l ON l.code = x.code',
        'JOIN animals a ON a.visual_tag = x.tag;',
        '',
        'COMMIT;',
        '',
    ]
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines))

    records = sum(len(recs) for _, recs in milkings)
    liters = sum(l for _, recs in milkings for _, l in recs)
    active_kids = sum(k.lifecycle == 'active' for k in kids)
    return (f'Cabras de ejemplo: 63 hembras ({sum(g.breed == "Alpina" for g in adults if g.sex == "F")} alpinas, '
            f'{sum(g.breed == "Nubia" for g in adults if g.sex == "F")} nubias) y 2 sementales.\n'
            f'Partos: {len(births)} (20 recientes con {active_kids} cabritos en el hato; 25 del año pasado con '
            f'{len(kids) - active_kids} cabritos vendidos).\n'
            f'Ordeñas: {len(milkings)} días, {records} registros, {liters:,.1f} L en total '
            f'(último día {milkings[-1][0]:%d/%m/%Y}: {len(milkings[-1][1])} cabras, {sum(l for _, l in milkings[-1][1]):.1f} L).')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('salida', help='Archivo .sql a generar, por ejemplo datos-privados/ejemplo-cabras.sql')
    parser.add_argument('--fecha', help='Día de referencia AAAA-MM-DD (por omisión, hoy)')
    args = parser.parse_args()
    today = dt.date.fromisoformat(args.fecha) if args.fecha else dt.date.today()
    print(write_sql(args.salida, today))
    print(f'SQL generado en {args.salida}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
