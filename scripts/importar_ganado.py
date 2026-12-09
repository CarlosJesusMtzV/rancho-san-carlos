#!/usr/bin/env python3
"""Genera un SQL de carga con el ganado real (bovinos y cabras) a partir del Excel del rancho.

Lee las hojas «Base De Datos S.C.» y «BAJAS S.C.» del libro que lleva el rancho y
escribe un archivo .sql que da de alta los bovinos y las cabras (activos y bajas) con
su raza, nombre, señas, fecha de nacimiento, etapa, origen, baja y madre. Con cada
cría ligada a su madre y con fecha de nacimiento registra el parto (los gemelos de
la misma madre y fecha van en un solo parto); el padre queda sin indicar.

El SQL resultante contiene datos reales del negocio: se guarda en datos-privados/
(ignorada por Git) y NO se sube al repositorio. Ver docs/carga-ganado-real.md.

Uso:
    pip install openpyxl
    python scripts/importar_ganado.py ruta/al/Excel.xlsx datos-privados/ganado-real.sql

Requiere el esquema con la migración 11 (nombre, señas, razas Charolais,
Beefmaster, Angus y Cruza, y casilla de semental).
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from dataclasses import dataclass, field

try:
    import openpyxl
except ImportError:  # pragma: no cover - mensaje para quien lo ejecuta
    sys.exit('Falta openpyxl. Instálalo con: pip install openpyxl')

BASE_SHEET = 'Base De Datos S.C.'
BAJAS_SHEET = 'BAJAS S.C.'
CUTOFF = dt.date.today()  # fecha del corte del Excel (--corte); se usa para bajas sin fecha
GOAT_BREEDS = {
    'SAANEN': 'Saanen', 'TOGGENBURG': 'Toggenburg', 'ALPINA': 'Alpina', 'ALPINA FRANCES': 'Alpina',
    'ALPINA AMERICA': 'Alpina', 'BOER': 'Boer', 'NUBIA': 'Nubia', 'GRANADINA': 'Granadina', 'CRIOLLO': 'Criolla',
}
# Razas de cabra del Excel que no vienen en el catálogo inicial: se agregan si faltan.
EXTRA_GOAT_BREEDS = {'Granadina': 'milk', 'Criolla': 'meat_milk'}
BREEDS = {
    'CRUZA': 'Cruza', 'LIMOUSIN': 'Limousin', 'BEFFMASTER': 'Beefmaster', 'BEEFMASTER': 'Beefmaster',
    'CHAROLAIS': 'Charolais', 'CHARBRAY': 'Charbray', 'ANGUS': 'Angus', 'SIMMENTAL': 'Simmental',
}
LOWER_WORDS = {'de', 'del', 'la', 'las', 'el', 'los', 'y', 'con', 'en', 'a'}
# Datos de terceros (compradores, quien pagó con el animal) que no se cargan.
SCRUB = [
    (re.compile(r'\(\s*PAGO DE[^)]*\)', re.I), ''),
    (re.compile(r'CON SEÑAL DE J\.?\s*P\.?', re.I), 'con señal de otro hato'),
    (re.compile(r'\s+J\.\s*P\.', re.I), ''),
]


@dataclass
class Animal:
    cons: int
    species: int
    visual_tag: str
    official_tag: str | None
    name: str | None
    markings: str | None
    breed: str
    sex: str
    birth_date: dt.date | None
    stage: str = ''
    is_sire: bool = False
    origin: str = 'born_on_ranch'
    lifecycle: str = 'active'
    exit_date: dt.date | None = None
    notes: list[str] = field(default_factory=list)
    dam_tag: str | None = None
    text: str = ''


def find_rows(workbook, title: str):
    sheet = next((ws for ws in workbook.worksheets if ws.title.strip() == title), None)
    if sheet is None:
        sys.exit(f'No encontré la hoja «{title}» en el Excel.')
    rows = list(sheet.iter_rows(values_only=True))
    for index, row in enumerate(rows):
        if row and any(isinstance(value, str) and 'ARETE' in value for value in row if value):
            return [r for r in rows[index + 1:] if r and any(v is not None for v in r)]
    sys.exit(f'No encontré el encabezado de la hoja «{title}».')


def parse_date(value) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        for fmt in ('%d-%m-%Y', '%d/%m/%Y'):
            try:
                return dt.datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                pass
    return None


def clean(value) -> str | None:
    if value is None:
        return None
    text = re.sub(r'\s+', ' ', str(value)).strip(' ,.-')
    return None if text.upper() in ('', 'N/A', 'NONE') else text


def scrub(text: str) -> str:
    for pattern, replacement in SCRUB:
        text = pattern.sub(replacement, text)
    return re.sub(r'\s+', ' ', text).strip(' ,')


def title_name(value) -> str | None:
    text = clean(value)
    if not text:
        return None
    words = scrub(text).lower().split(' ')
    return ' '.join(w if i and w in LOWER_WORDS else w[:1].upper() + w[1:] for i, w in enumerate(words))[:60] or None


def sentence(value) -> str | None:
    text = clean(value)
    if not text:
        return None
    text = scrub(text).lower()
    return text[:1].upper() + text[1:]


def tag_digits(value) -> str | None:
    text = str(value).strip() if value is not None else ''
    return str(int(text)) if text.isdigit() else None


def months_between(start: dt.date, end: dt.date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day)


def build(path: str, today: dt.date) -> tuple[list[Animal], list[str]]:
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    rows = find_rows(workbook, BASE_SHEET)
    base = [r for r in rows if r[3] == 'BOVINO']
    exits = {r[1]: r for r in find_rows(workbook, BAJAS_SHEET) if r[3] == 'BOVINO'}
    cattle, report = build_cattle(base, exits, today)
    goats, goat_report = build_goats([r for r in rows if r[3] == 'CAPRINO'], today)
    return cattle + goats, report + goat_report


def build_cattle(base, exits, today: dt.date) -> tuple[list[Animal], list[str]]:
    report: list[str] = []
    animals: list[Animal] = []
    provisional = 0

    for row in base:
        cons, sex_text, tag = row[1], row[4], row[5]
        if sex_text not in ('HEMBRA', 'MACHO'):
            if any(clean(v) for v in row[5:13]):
                report.append(f'Omitido #{cons}: sin sexo registrado ({clean(row[12]) or "sin señas"}).')
            continue
        digits = tag_digits(tag)
        if digits:
            visual, official = digits, digits.zfill(10)
        else:
            provisional += 1
            visual, official = f'SA-{provisional:03d}', None
        animal = Animal(
            cons=cons, species=1, visual_tag=visual, official_tag=official,
            name=title_name(row[11]), markings=sentence(row[12]),
            breed=BREEDS.get(str(row[6] or 'CRUZA').strip().upper(), 'Cruza'),
            sex='F' if sex_text == 'HEMBRA' else 'M', birth_date=parse_date(row[7]),
            text=' '.join(str(v) for v in (row[11], row[12], row[14] if len(row) > 14 else None) if v).upper(),
        )
        if not digits:
            animal.notes.append('Arete provisional: no tenía arete en el registro')
        if animal.birth_date and animal.birth_date > today:
            report.append(f'#{cons}: fecha de nacimiento futura {animal.birth_date}, se deja vacía.')
            animal.birth_date = None
        if 'COMPR' in animal.text or 'RECIBIDA' in animal.text:
            animal.origin = 'purchased'

        status = row[9]
        if status == 'INACTIVO':
            exit_row = exits.get(cons)
            reason = str(exit_row[13] or '').upper() if exit_row else ''
            animal.exit_date = parse_date(exit_row[2]) if exit_row else None
            if 'MUERT' in reason:
                animal.lifecycle = 'dead'
            elif 'PERDIDA' in reason:
                animal.lifecycle = 'dead'
                animal.notes.append('Se extravió')
            elif 'VENT' in reason or 'EXPORT' in reason:
                animal.lifecycle = 'sold'
            elif exit_row:
                animal.lifecycle = 'sold'
                animal.notes.append('Motivo de baja no registrado')
            else:
                animal.lifecycle = 'sold'
                animal.notes.append(f'Baja sin fecha en el registro; fecha aproximada {CUTOFF:%d/%m/%Y}')
            if animal.exit_date is None:
                animal.exit_date = CUTOFF
            if animal.birth_date and animal.exit_date < animal.birth_date:
                report.append(f'#{cons}: baja ({animal.exit_date}) antes del nacimiento; se usa el nacimiento.')
                animal.exit_date = animal.birth_date
        animals.append(animal)

    by_digits = {a.visual_tag: a for a in animals if a.visual_tag.isdigit()}
    by_cons = {a.cons: a for a in animals}

    def suitable(dam: Animal | None, child: Animal) -> bool:
        return (dam is not None and dam is not child and dam.sex == 'F'
                and (not dam.birth_date or not child.birth_date or dam.birth_date < child.birth_date))

    # Madre: «HIJO/A DE ... <arete> (<consecutivo>)» en nombre, señas o comentario.
    for child in animals:
        match = re.search(r'HIJ[OA]\s+DE\b(.*)', child.text)
        if not match:
            continue
        tail = match.group(1)
        dam = None
        number = re.search(r'(\d{6,10})', tail)
        if number:
            dam = by_digits.get(str(int(number.group(1))))
        if dam is None:
            cons_match = re.search(r'\((\d{1,3})\)', tail)
            if cons_match:
                dam = by_cons.get(int(cons_match.group(1)))
        if suitable(dam, child):
            child.dam_tag = dam.visual_tag
    # Madre por «PARIDA CON BECERRO/A (…6065942)» en la ficha de la vaca.
    for dam in animals:
        for suffix in re.findall(r'PARIDA CON BECERR[OA]\s*\(\W*(\d{4,})\)', dam.text):
            matches = [a for a in animals if a.visual_tag.isdigit() and a.visual_tag.endswith(suffix)]
            if len(matches) == 1 and matches[0].dam_tag is None and suitable(dam, matches[0]):
                matches[0].dam_tag = dam.visual_tag

    mothers = {a.dam_tag for a in animals if a.dam_tag}
    for animal in animals:
        ref = animal.exit_date or today
        age = months_between(animal.birth_date, ref) if animal.birth_date else None
        text = animal.text
        if animal.sex == 'M':
            if 'SEMENTAL' in text or 'TORO' in text:
                animal.stage = 'bull'
                animal.is_sire = 'SEMENTAL' in text
            elif (age is not None and age < 12) or (age is None and 'BECERR' in text):
                animal.stage = 'calf'
            else:
                animal.stage = 'steer'
        else:
            if (age is not None and age < 10) or (age is None and 'BECERR' in text):
                animal.stage = 'calf'
            elif animal.visual_tag in mothers or 'VACA' in text or (age is not None and age >= 36):
                animal.stage = 'cow'
            else:
                animal.stage = 'heifer'
        if animal.notes:
            parts = ([animal.markings] if animal.markings else []) + animal.notes
            animal.markings = '. '.join(parts)[:255]

    report.insert(0, f'Bovinos a cargar: {len(animals)} '
                     f'({sum(a.lifecycle == "active" for a in animals)} activos, '
                     f'{sum(a.lifecycle == "sold" for a in animals)} vendidos, '
                     f'{sum(a.lifecycle == "dead" for a in animals)} muertos); '
                     f'{provisional} con arete provisional; {len(mothers)} madres ligadas a '
                     f'{sum(1 for a in animals if a.dam_tag)} crías; '
                     f'{sum(a.origin == "purchased" for a in animals)} comprados; sementales activos: '
                     f'{", ".join(a.name or a.visual_tag for a in animals if a.is_sire and a.lifecycle == "active") or "ninguno"}.')
    return animals, report


def name_key(value: str | None) -> str:
    return re.sub(r'^(LA|EL)\s+', '', (value or '').upper()).strip()


def build_goats(base, today: dt.date) -> tuple[list[Animal], list[str]]:
    """Cabras del Excel. Ninguna tiene arete: se les da uno provisional SA-C01, SA-C02…"""
    report: list[str] = []
    animals: list[Animal] = []
    for row in base:
        cons, sex_text = row[1], row[4]
        if sex_text not in ('HEMBRA', 'MACHO'):
            report.append(f'Cabra omitida #{cons}: sin sexo registrado.')
            continue
        digits = tag_digits(row[5])
        visual = digits or f'SA-C{len(animals) + 1:02d}'
        breed_text = re.sub(r'\s+', ' ', str(row[6] or '')).strip().upper()
        animal = Animal(
            cons=cons, species=2, visual_tag=visual, official_tag=digits.zfill(10) if digits else None,
            name=title_name(row[11]), markings=sentence(row[12]),
            breed=GOAT_BREEDS.get(breed_text, 'Criolla'),
            sex='F' if sex_text == 'HEMBRA' else 'M', birth_date=parse_date(row[7]),
            text=' '.join(str(v) for v in (row[11], row[12], row[14] if len(row) > 14 else None) if v).upper(),
        )
        if breed_text not in GOAT_BREEDS:
            report.append(f'Cabra #{cons}: raza «{breed_text}» no reconocida, se carga como Criolla.')
        if not digits:
            animal.notes.append('Arete provisional: no tenía arete en el registro')
        if 'COMPR' in animal.text or 'LLEGO DE' in animal.text:
            animal.origin = 'purchased'
        if row[9] == 'INACTIVO':
            animal.lifecycle = 'sold'
            animal.exit_date = CUTOFF
            animal.notes.append(f'Baja sin fecha en el registro; fecha aproximada {CUTOFF:%d/%m/%Y}')
        animals.append(animal)

    # Madre: «HIJA DE LA BRAGADA» se liga si hay una cabra con ese nombre.
    by_name = {name_key(a.name): a for a in animals if a.name}
    for child in animals:
        match = re.search(r'HIJ[OA] DE (?:LA |EL )?(.*)', child.text)
        if not match:
            continue
        tail = match.group(1)
        # El nombre más largo que coincide con el inicio: «ALPINA MOCHA» antes que «ALPINA».
        candidates = [key for key in by_name if key and (tail == key or tail.startswith(key + ' ') or tail.startswith(key + ','))]
        dam = by_name[max(candidates, key=len)] if candidates else None
        if dam and dam is not child and dam.sex == 'F' and (
                not dam.birth_date or not child.birth_date or dam.birth_date < child.birth_date):
            child.dam_tag = dam.visual_tag

    mothers = {a.dam_tag for a in animals if a.dam_tag}
    for animal in animals:
        if animal.sex == 'M':
            age = months_between(animal.birth_date, today) if animal.birth_date else None
            animal.stage = 'kid' if age is not None and age < 6 else 'buck'
            animal.is_sire = 'SEMENTAL' in animal.text
        else:
            age = months_between(animal.birth_date, today) if animal.birth_date else None
            if age is not None and age < 6:
                animal.stage = 'kid'
            elif animal.visual_tag in mothers or 'LECHERA' in animal.text:
                animal.stage = 'milking_doe'
            elif age is not None and age < 15:
                animal.stage = 'doeling'
            else:
                animal.stage = 'dry_doe'
        if animal.notes:
            parts = ([animal.markings] if animal.markings else []) + animal.notes
            animal.markings = '. '.join(parts)[:255]

    report.append(f'Cabras a cargar: {len(animals)} '
                  f'({sum(a.lifecycle == "active" for a in animals)} activas, '
                  f'{sum(a.lifecycle != "active" for a in animals)} de baja); todas con arete provisional SA-C…; '
                  f'{sum(1 for a in animals if a.dam_tag)} crías ligadas a su madre; sementales activos: '
                  f'{", ".join(a.name or a.visual_tag for a in animals if a.is_sire and a.lifecycle == "active") or "ninguno"}.')
    return animals, report


def births_of(animals: list[Animal]) -> list[tuple[str, dt.date, int]]:
    """Partos (madre, fecha, crías) a partir de las crías ligadas que tienen fecha de nacimiento."""
    groups: dict[tuple[str, dt.date], int] = {}
    for animal in animals:
        if animal.dam_tag and animal.birth_date:
            key = (animal.dam_tag, animal.birth_date)
            groups[key] = groups.get(key, 0) + 1
    return sorted((dam, day, count) for (dam, day), count in groups.items())


def sql_text(value) -> str:
    return 'NULL' if value is None else "'" + str(value).replace("'", "''") + "'"


def write_sql(animals: list[Animal], out_path: str, source: str) -> None:
    lines = [
        '-- Carga del ganado real (bovinos y cabras) de Rancho San Carlos, con sus partos.',
        f'-- Generado el {dt.date.today():%d/%m/%Y} por scripts/importar_ganado.py desde {source.split("/")[-1]}.',
        '-- CONTIENE DATOS REALES DEL NEGOCIO: no se sube a Git (datos-privados/ está ignorada).',
        '-- Uso: docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ganado-real.sql',
        '',
        'BEGIN;',
        '',
        'DO $$',
        'BEGIN',
        "    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'animals' AND column_name = 'is_sire') THEN",
        "        RAISE EXCEPTION 'Faltan las migraciones 10 y 11 (nombre, señas y semental). Aplícalas antes de cargar el ganado.';",
        '    END IF;',
        '    IF EXISTS (SELECT 1 FROM animals WHERE visual_tag IN (' + ', '.join(sql_text(a.visual_tag) for a in animals) + ')) THEN',
        "        RAISE EXCEPTION 'Ya hay animales con alguno de estos aretes: la carga ya se hizo o choca con datos existentes.';",
        '    END IF;',
        'END',
        '$$;',
        '',
        '-- Razas de cabra del Excel que no vienen en el catálogo inicial.',
        'INSERT INTO breeds (species_id, name, purpose) VALUES',
        ',\n'.join(f"    (2, {sql_text(name)}, {sql_text(purpose)})" for name, purpose in EXTRA_GOAT_BREEDS.items()),
        'ON CONFLICT (species_id, name) DO NOTHING;',
        '',
        'INSERT INTO animals (visual_tag, official_tag, name, markings, species_id, breed_id, sex, is_sire, birth_date,',
        '                     production_stage, origin, lifecycle_status, exit_date)',
        'SELECT v.visual_tag, v.official_tag, v.name, v.markings, v.species::smallint, b.id, v.sex, v.is_sire::boolean, v.birth_date::date,',
        '       v.stage, v.origin, v.lifecycle, v.exit_date::date',
        'FROM (VALUES',
    ]
    values = []
    for a in animals:
        values.append('    (' + ', '.join([
            sql_text(a.visual_tag), sql_text(a.official_tag), sql_text(a.name), sql_text(a.markings),
            str(a.species), sql_text(a.breed), sql_text(a.sex), sql_text('true' if a.is_sire else 'false'),
            sql_text(a.birth_date.isoformat() if a.birth_date else None),
            sql_text(a.stage), sql_text(a.origin), sql_text(a.lifecycle),
            sql_text(a.exit_date.isoformat() if a.exit_date else None),
        ]) + ')')
    lines.append(',\n'.join(values))
    lines += [
        ') AS v(visual_tag, official_tag, name, markings, species, breed, sex, is_sire, birth_date, stage, origin, lifecycle, exit_date)',
        'JOIN breeds b ON b.species_id = v.species AND b.name = v.breed;',
        '',
        'DO $$',
        'DECLARE cargados integer;',
        'BEGIN',
        '    SELECT count(*) INTO cargados FROM animals WHERE visual_tag IN (' + ', '.join(sql_text(a.visual_tag) for a in animals) + ');',
        f'    IF cargados <> {len(animals)} THEN',
        f"        RAISE EXCEPTION 'Se esperaban {len(animals)} animales y se cargaron %%: revisa que existan las razas.', cargados;",
        '    END IF;',
        'END',
        '$$;',
        '',
    ]
    links = [(a.visual_tag, a.dam_tag) for a in animals if a.dam_tag]
    if links:
        lines += [
            '-- Madres.',
            'UPDATE animals c SET dam_id = m.id',
            'FROM (VALUES',
            ',\n'.join(f'    ({sql_text(child)}, {sql_text(dam)})' for child, dam in links),
            ') AS x(child, dam)',
            'JOIN animals m ON m.visual_tag = x.dam',
            'WHERE c.visual_tag = x.child;',
            '',
        ]
    births = births_of(animals)
    if births:
        tags = ', '.join(sql_text(a.visual_tag) for a in animals if a.dam_tag and a.birth_date)
        lines += [
            '-- Partos: uno por madre y fecha de nacimiento de sus crías (gemelos juntos); padre sin indicar.',
            'INSERT INTO birth_events (dam_id, birth_date, offspring_count)',
            'SELECT m.id, x.birth_date::date, x.offspring::smallint',
            'FROM (VALUES',
            ',\n'.join(f'    ({sql_text(dam)}, {sql_text(day.isoformat())}, {count})' for dam, day, count in births),
            ') AS x(dam, birth_date, offspring)',
            'JOIN animals m ON m.visual_tag = x.dam;',
            '',
            'UPDATE animals c SET birth_event_id = b.id',
            'FROM birth_events b',
            'WHERE b.dam_id = c.dam_id AND b.birth_date = c.birth_date AND b.deleted_at IS NULL',
            f'  AND c.birth_event_id IS NULL AND c.visual_tag IN ({tags});',
            '',
        ]
    lines += ['COMMIT;', '']
    with open(out_path, 'w', encoding='utf-8') as handle:
        handle.write('\n'.join(lines).replace('%%', '%'))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('excel', help='Ruta al Excel del rancho (.xlsx)')
    parser.add_argument('salida', help='Archivo .sql a generar (dentro de datos-privados/)')
    parser.add_argument('--corte', help='Fecha del corte del Excel (AAAA-MM-DD); por omisión, hoy. Es la fecha de baja '
                                        'de los inactivos sin fila en BAJAS y la que se usa para calcular edades.')
    args = parser.parse_args()
    global CUTOFF
    if args.corte:
        CUTOFF = dt.date.fromisoformat(args.corte)
    animals, report = build(args.excel, CUTOFF)
    write_sql(animals, args.salida, args.excel)
    births = births_of(animals)
    report.append(f'Partos a registrar: {len(births)} ({sum(b[0].startswith("SA-C") for b in births)} de cabras), '
                  f'{sum(b[2] for b in births)} crías; {sum(b[2] > 1 for b in births)} con gemelos.')
    print('\n'.join(report))
    print(f'SQL generado en {args.salida}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
