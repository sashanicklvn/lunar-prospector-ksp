"""Начни с run в конце файла. Все расстояния в метрах, время в секундах."""
import math
import time
from datetime import datetime
from guidance import check, burn, coast, ready, TARGET_HEIGHT, MAX_TILT, HEIGHT_ERROR


def departure_speed(orbit, mun):
    """На сколько нужно разогнаться у Кербина. Сначала считаем идеальный перелёт."""
    gravity = orbit.body.gravitational_parameter
    start_radius = orbit.semi_major_axis
    mun_radius = mun.orbit.semi_major_axis
    transfer_axis = (start_radius + mun_radius) / 2

    circular_speed = math.sqrt(gravity / start_radius)
    transfer_speed = math.sqrt(gravity * (2 / start_radius - 1 / transfer_axis))
    return transfer_speed - circular_speed


def braking_speed(orbit):
    """У Муны хотим перейти с пролёта на круговую орбиту. Ответ отрицательный."""
    gravity = orbit.body.gravitational_parameter
    radius = orbit.periapsis  # расстояние от центра Муны, включая её радиус
    axis = orbit.semi_major_axis

    arrival_speed = math.sqrt(gravity * (2 / radius - 1 / axis))
    circular_speed = math.sqrt(gravity / radius)
    return circular_speed - arrival_speed


def forecast(ship, node_time, speed_change, check_tilt=False):
    """Спрашиваем KSP, что даст пробный манёвр. Топливо не расходуется."""
    node = ship.control.add_node(node_time, prograde=speed_change)
    try:
        flyby = node.orbit.next_orbit
        if flyby is None or flyby.body.name != 'Mun':
            return None
        if check_tilt and math.degrees(flyby.inclination) > MAX_TILT:
            return None
        return flyby.periapsis_altitude
    finally:
        # Убираем узел даже при ошибке связи, если сервер ещё доступен.
        node.remove()


def refine_time(ship, start, end, start_height, speed_change):
    """На одном конце интервала прогноз выше цели, на другом ниже. Делим пополам."""
    start_is_high = start_height > TARGET_HEIGHT
    for attempt in range(16):
        middle = (start + end) / 2
        height = forecast(ship, middle, speed_change)
        if height is None:
            return None
        if abs(height - TARGET_HEIGHT) < 150:
            return middle
        middle_is_high = height > TARGET_HEIGHT
        if middle_is_high == start_is_high:
            start = middle
        else:
            end = middle
    return None


def measure_sensitivity(ship, node_time, speed_change):
    """Сколько метров высоты теряем при добавлении 1 м/с к разгону."""
    if forecast(ship, node_time, speed_change, check_tilt=True) is None:
        return None
    higher = forecast(ship, node_time, speed_change - 1)
    lower = forecast(ship, node_time, speed_change + 1)
    if higher is None or lower is None:
        return None
    if not lower < TARGET_HEIGHT < higher:
        return None
    sensitivity = (higher - lower) / 2
    # Для этого полёта избегаем встречи, слишком чувствительной к ошибке двигателя.
    if 8000 < sensitivity < 90000:
        return sensitivity
    return None


def find_time(space, ship, speed_change):
    """Перебираем положения корабля относительно Муны с шагом в 5 градусов."""
    ship_period = ship.orbit.period
    mun_period = space.bodies['Mun'].orbit.period
    relative_period = 1 / (1 / ship_period - 1 / mun_period)
    step = relative_period / 72
    first_time = space.ut + 260  # оставляем время на поиск и разворот
    previous_height = None

    for number in range(78):
        node_time = first_time + number * step
        height = forecast(ship, node_time, speed_change)
        old_height = previous_height
        previous_height = height
        if height is None or old_height is None:
            continue
        if min(height, old_height) > TARGET_HEIGHT:
            continue
        if max(height, old_height) < TARGET_HEIGHT:
            continue
        best_time = refine_time(ship, node_time - step, node_time, old_height, speed_change)
        if best_time is None or best_time - space.ut < 145:
            continue
        sensitivity = measure_sensitivity(ship, best_time, speed_change)
        if sensitivity is not None:
            return best_time, sensitivity
    raise RuntimeError('Подходящего прямого перелёта не найдено. Тяга не включалась.')


def kerbin_ok(ship):
    orbit = ship.orbit
    check(orbit.body.name == 'Kerbin', 'Выбери аппарат у Кербина.')
    check(78000 <= orbit.periapsis_altitude <= orbit.apoapsis_altitude <= 82000,
          'Нужна орбита Кербина 78–82 км. Загрузи LP_kerbin.')
    check(math.degrees(orbit.inclination) < 1, 'Наклонение у Кербина больше допуска.')
    check(ship.available_thrust > 0, 'У «Терьера» нет доступной тяги.')


def check_mun(orbit):
    check(orbit is not None and orbit.body.name == 'Mun', 'Нет встречи с Муной.')
    height = orbit.periapsis_altitude
    tilt = math.degrees(orbit.inclination)
    print(f'Перицентр {height/1000:.3f} км, наклонение {tilt:.3f}°')
    check(abs(height - TARGET_HEIGHT) <= HEIGHT_ERROR, 'Перицентр вне 90–110 км.')
    check(0 <= tilt <= MAX_TILT, 'Нужна прямая орбита до 5° от экватора.')


def circular_ok(orbit):
    check_mun(orbit)
    height = orbit.apoapsis_altitude
    print(f'Апоцентр {height/1000:.3f} км, эксцентриситет {orbit.eccentricity:.5f}')
    check(abs(height - TARGET_HEIGHT) <= HEIGHT_ERROR, 'Апоцентр вне 90–110 км.')
    check(0 <= orbit.eccentricity < 0.02, 'Орбита вытянута сильнее, чем планировали.')


def departure(space, ship, fly):
    for attempt in range(2):
        ready(space, ship)
        kerbin_ok(ship)
        check(not ship.control.nodes and ship.control.throttle == 0, 'Нужны газ 0 и пустой список узлов.')
        speed_change = departure_speed(ship.orbit, space.bodies['Mun'])
        print('Ищу время разгона. Пробные узлы появляются и исчезают автоматически.')
        node_time, sensitivity = find_time(space, ship, speed_change)
        print(f'Узел через {node_time-space.ut:.1f} с. Разгон на {speed_change:.2f} м/с.')
        print(f'Вблизи цели добавка 1 м/с снижает прогноз высоты на {sensitivity/1000:.1f} км.')
        if not fly:
            return
        started = burn(space, ship, node_time, speed_change, sensitivity=sensitivity)
        if started:
            return
        print('Двигатель не включался. Окно пропущено.')
    raise RuntimeError('Два пропущенных окна. Проверь заряд, связь и разворот.')


def coast_to_mun(space, ship):
    check(ship.orbit.body.name == 'Kerbin', 'Нужно сохранение до смены сферы действия.')
    check_mun(ship.orbit.next_orbit)
    seconds = ship.orbit.time_to_soi_change
    check(0 < seconds < 86400, 'Проверь время перехода к Муне.')
    print(f'До сферы Муны {seconds/60:.1f} игровых минут.')
    coast(space, ship, space.ut + seconds + 30, 1000)
    # Игра иногда сбрасывает ускорение прямо перед границей.
    for attempt in range(3):
        if ship.orbit.body.name == 'Mun':
            break
        seconds = ship.orbit.time_to_soi_change
        check(0 <= seconds < 86400, 'Проверь положение корабля у границы сферы.')
        if seconds > 30:
            coast(space, ship, space.ut + seconds - 10, 50)
        else:
            end_time = space.ut + seconds + 2
            while space.ut < end_time and ship.orbit.body.name != 'Mun':
                time.sleep(0.15)
    check_mun(ship.orbit)


def capture(space, ship):
    orbit = ship.orbit
    check_mun(orbit)
    speed_change = braking_speed(orbit)
    check(speed_change < 0, 'Аппарат уже не на траектории пролёта.')
    check(orbit.time_to_periapsis > 60, 'Перицентр слишком близко. Загрузи LP_arrival.')
    node_time = space.ut + orbit.time_to_periapsis
    burn(space, ship, node_time, speed_change)
    circular_ok(ship.orbit)


def one_orbit(space, ship):
    circular_ok(ship.orbit)
    period = ship.orbit.period
    start_time = space.ut
    print(f'Начало витка UT {start_time:.2f}, период KSP {period:.2f} с')
    for attempt in range(3):
        if space.ut - start_time >= period:
            break
        coast(space, ship, start_time + period + 10, 50)
    check(space.ut - start_time >= period, 'Виток не записан полностью. Загрузи LP_orbit.')
    circular_ok(ship.orbit)
    print(f'Прошло {space.ut-start_time:.2f} игровых секунд. Эксперимент завершён.')


def save_game(space, stage):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    name = 'LP_' + stage + '_' + timestamp
    space.save(name)
    print(f'Сохранение {name}, UT {space.ut:.2f}')


def run(space, start):
    """Четыре этапа. При загрузке сохранения уже пройденные этапы пропускаем."""
    ship = space.active_vessel
    if start == 'kerbin':
        departure(space, ship, True)
        check_mun(ship.orbit.next_orbit)
        save_game(space, 'transfer')

    if start in ('kerbin', 'transfer'):
        coast_to_mun(space, ship)
        save_game(space, 'arrival')

    if start != 'orbit':
        capture(space, ship)
        save_game(space, 'orbit')

    one_orbit(space, ship)
