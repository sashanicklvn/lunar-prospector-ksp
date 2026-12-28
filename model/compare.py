"""Сначала считаем прогноз, затем загружаем запись одного полёта."""
import csv
from math import log, pi, sqrt
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from model import predict, height, U, RM, M

folder = Path(__file__).resolve().parent
phase, path, dv1, dv2, fraction, period = predict()
with (folder.parent/'flight_data'/'experiment.csv').open(encoding='utf-8-sig') as file:
    rows = list(csv.DictReader(file))


def first(stage):
    for row in rows:
        if row['phase'] == stage:
            return row
    raise ValueError('Нет этапа ' + stage)


def time(stage):
    return float(first(stage)['t_s'])


# Берём середину между первой записью с тягой и первой без тяги.
start = (time('departure') + time('transfer'))/2
finish = (time('capture') + time('mun_orbit'))/2
mass0 = float(first('kerbin_orbit')['mass_kg'])
mass1 = float(first('transfer')['mass_kg'])
final = first('mun_orbit')
mass2 = float(final['mass_kg'])
axis = RM + (float(final['apoapsis_alt_m']) + float(final['periapsis_alt_m']))/2000
game_period = 2*pi*sqrt(axis**3/M)
metrics = [
    ('Разгон, м/с', dv1, U*log(mass0/mass1)),
    ('Перелёт, с', path['peri'], finish-start),
    ('Торможение, м/с', dv2, U*log(mass1/mass2)),
    ('Топливо, кг', fraction*mass0, mass0-mass2),
    ('Период, с', period, game_period),
    ('Прогноз высоты перицентра, км', path['radius']-RM,
     float(first('approach')['periapsis_alt_m'])/1000),
]
with (folder/'comparison.csv').open('w', newline='', encoding='utf-8-sig') as file:
    writer = csv.writer(file)
    writer.writerow(['Показатель', 'Модель', 'KSP', 'Расхождение, % от KSP'])
    for label, theory, game in metrics:
        error = 100*abs(theory-game)/abs(game)
        writer.writerow([label, f'{theory:.4f}', f'{game:.4f}', f'{error:.4f}'])

# Сравниваем только общий интервал входящей ветви над Муной.
times, calculated, observed = [], [], []
for row in rows:
    t = float(row['t_s'])-start
    if row['phase'] == 'approach' and path['entry'] <= t <= path['peri']:
        times.append(t)
        calculated.append(height(path, t))
        observed.append(float(row['altitude_m'])/1000)
if not times:
    raise ValueError('Нет общего интервала подлёта')
print('Максимальная разница высот, км:', max(abs(a-b) for a,b in zip(calculated, observed)))
fig, ax = plt.subplots(figsize=(9, 4.5), layout='constrained')
ax.plot(times, observed, label='KSP', color='#203555', lw=2.5)
ax.plot(times, calculated, '--', label='Модель', color='#d45514', lw=2.5)
ax.set(title='Подлёт к Муне до торможения', xlabel='Время от середины разгона, с',
       ylabel='Высота над Муной, км')
ax.grid(alpha=0.2)
ax.legend()
fig.savefig(folder/'approach.png', dpi=160)
