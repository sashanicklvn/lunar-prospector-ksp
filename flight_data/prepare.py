"""Разметка уже выделенного орбитального участка с двумя включениями двигателя."""
import csv
from pathlib import Path
import sys

source = Path(sys.argv[1])
target = source.with_name(source.stem + '_experiment.csv')
with source.open(encoding='utf-8-sig') as file:
    rows = list(csv.DictReader(file))
if not rows or 'phase' in rows[0]:
    raise ValueError('Нужен исходный журнал без разметки.')
labels = ['kerbin_orbit', 'departure', 'transfer', 'approach', 'capture', 'mun_orbit']
events = [('Kerbin', False), ('Kerbin', True), ('Kerbin', False),
          ('Mun', False), ('Mun', True), ('Mun', False)]
result = []
start = float(rows[0]['ut'])
previous = start - 1
stage = 0
for row in rows:
    current = float(row['ut'])
    if current <= previous or row['stage'] != rows[0]['stage']:
        raise ValueError('Проверь время и отделение ступеней.')
    event = (row['body'], float(row['thrust_n']) > 0)
    if event != events[stage]:
        if not result or stage == 5 or event != events[stage+1]:
            raise ValueError('Нужен участок от орбиты Кербина до витка у Муны.')
        stage += 1
    result.append(dict(t_s=round(current-start, 6), phase=labels[stage],
                       read_span_s=round(float(row['ut_end'])-current, 6), **row))
    previous = current
if stage != 5:
    raise ValueError('Нет полного набора этапов.')
with target.open('x', newline='', encoding='utf-8') as file:
    writer = csv.DictWriter(file, fieldnames=result[0].keys())
    writer.writeheader()
    writer.writerows(result)
print(target)
