"""Сначала считаем прогноз, затем загружаем запись одного полёта."""
import csv
from math import log, pi, sqrt
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from model import predict, height, ellipse, U, RM, M, R, K, START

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

# Восстанавливаем тот же эллипс, что и в model.py. Единицы модели — км и с.
speed_after_burn = sqrt(K / START) + dv1 / 1000
trajectory = ellipse(np.array([START, 0., 0.]), np.array([0., speed_after_burn, 0.]), 0)

# Каждая строка хранит время в минутах и две пары значений (модель, игра).
kerbin = []
mun = []
for row in rows:
    seconds = float(row['t_s']) - start
    game_height = float(row['altitude_m']) / 1000
    game_speed = float(row['orbital_speed'])

    # Сравниваем только там, где для модели и игры совпадает центральное тело.
    if row['phase'] == 'transfer' and 0 <= seconds <= path['entry']:
        position, velocity = trajectory(seconds)
        model_height = np.linalg.norm(position) - R
        model_speed = np.linalg.norm(velocity) * 1000
        kerbin.append([seconds / 60, model_height, game_height, model_speed, game_speed])

    if row['phase'] == 'approach' and path['entry'] <= seconds <= path['peri']:
        model_height = height(path, seconds)
        radius = RM + model_height
        # A — модуль большой полуоси гиперболы, поэтому здесь знак плюс.
        model_speed = sqrt(M * (2 / radius + 1 / path['A'])) * 1000
        mun.append([seconds / 60, model_height, game_height, model_speed, game_speed])

if not kerbin or not mun:
    raise ValueError('Проверь этапы transfer и approach и начало отсчёта времени.')

plots = folder.parent / 'plots'
plots.mkdir(exist_ok=True)


def draw(points, column, title, unit, filename):
    minutes = [point[0] for point in points]
    theory = [point[column] for point in points]
    game = [point[column + 1] for point in points]
    # Показываем точки KSP равномерно по времени, чтобы они не закрывали линию.
    indices = []
    for moment in np.linspace(minutes[0], minutes[-1], 24):
        index = np.argmin(np.abs(np.array(minutes) - moment))
        if index not in indices:
            indices.append(index)

    fig, ax = plt.subplots(figsize=(9, 5), layout='constrained')
    fig.set_facecolor('#141a2a')
    ax.set_facecolor('#141a2a')
    ax.plot(minutes, theory, color='#8fbfff', lw=2.6, label='Модель')
    ax.plot([minutes[i] for i in indices], [game[i] for i in indices],
            'o', markerfacecolor='#141a2a', markeredgecolor='#ffd69c',
            markeredgewidth=1.6, markersize=6, label='KSP')
    ax.set_title(title, color='#ffd69c', fontsize=17, pad=15)
    ax.set_xlabel('Время от середины разгона, мин', color='white', fontsize=12)
    ax.set_ylabel(unit, color='white', fontsize=12)
    ax.tick_params(colors='white', labelsize=11)
    for edge in ax.spines.values():
        edge.set_color('#667b9e')
    ax.grid(color='#435372', alpha=0.55)
    ax.legend(facecolor='#141a2a', labelcolor='white', edgecolor='#667b9e')
    fig.savefig(plots / filename, dpi=160)
    plt.close(fig)
    difference = max(abs(a - b) for a, b in zip(theory, game))
    print(f'{title} (число отсчётов: {len(points)}). Максимальная разница: {difference:.2f} {unit}')


# Столбцы 1 и 2 содержат высоту, 3 и 4 — скорость.
draw(kerbin, 1, 'Высота над Кербином', 'км', 'kerbin_altitude.png')
draw(kerbin, 3, 'Скорость относительно Кербина', 'м/с', 'kerbin_speed.png')
draw(mun, 1, 'Высота над Муной', 'км', 'mun_altitude.png')
draw(mun, 3, 'Скорость относительно Муны', 'м/с', 'mun_speed.png')

# Дополнительная проверка со слайда 15 для момента наибольшей разницы скоростей.
def speed_gap(point):
    return abs(point[3] - point[4])


minute, h_model, h_game, v_model, v_game = max(mun, key=speed_gap)
print(f'{minute:.2f} мин. Высоты: {h_model:.2f} и {h_game:.2f} км.')
if h_game >= path['radius'] - RM and h_game <= height(path, path['entry']):
    speed_at_game_height = 1000 * sqrt(M * (2 / (RM + h_game) + 1 / path['A']))
    print(f'Разница на высоте {h_game:.2f} км: {abs(speed_at_game_height - v_game):.2f} м/с.')
