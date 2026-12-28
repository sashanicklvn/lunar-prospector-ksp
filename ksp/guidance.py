"""Как выполнить один манёвр. Начни с burn внизу файла."""
import math
import time

TARGET_HEIGHT = 100000  # метры над Муной
HEIGHT_ERROR = 10000    # допустимое отклонение от 100 км
MAX_TILT = 5            # градусы
STANDARD_GRAVITY = 9.80665  # перевод удельного импульса в скорость истечения


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def unit(vector):
    """Оставляем только направление вектора."""
    x, y, z = vector
    length = math.sqrt(x*x + y*y + z*z)
    check(math.isfinite(length) and length > 0, 'Нет направления манёвра.')
    return (x/length, y/length, z/length)


def dot(first, second):
    """Скалярное произведение двух векторов."""
    x1, y1, z1 = first
    x2, y2, z2 = second
    return x1*x2 + y1*y2 + z1*z2


def angle_between(first, second):
    # Оба вектора единичные. Ограничиваем косинус из-за округления.
    cosine = dot(first, second)
    cosine = max(-1, min(1, cosine))
    return math.degrees(math.acos(cosine))


def steer(pilot, enabled):
    # Разные версии kRPC включают автопилот по-разному.
    if not hasattr(pilot, 'engage'):
        pilot.engaged = enabled
    elif enabled:
        pilot.engage()
    else:
        pilot.disengage()


def ready(space, ship):
    check(space.active_vessel == ship, 'Активный аппарат изменился.')
    check(space.rails_warp_factor == 0, 'Верни время к 1×.')
    check(space.physics_warp_factor == 0, 'Отключи физическое ускорение времени.')


def coast(space, ship, end_time, rate):
    """Ускорение времени при выключенной тяге."""
    if end_time - space.ut > 5:
        space.warp_to(end_time, max_rails_rate=rate)
    for attempt in range(50):
        if space.rails_warp_factor == 0 and space.physics_warp_factor == 0:
            break
        time.sleep(0.1)
    ready(space, ship)


def align(space, ship, frame, target, start_time):
    """Разворачиваемся заранее. Перед включением проверяем направление и качание."""
    pilot = ship.auto_pilot
    pilot.reference_frame = frame
    pilot.target_direction = target
    steer(pilot, True)
    previous = unit(ship.direction(frame))
    stable_since = space.ut
    next_report = space.ut

    while True:
        nose = unit(ship.direction(frame))
        error = angle_between(nose, target)
        now = space.ut
        if angle_between(nose, previous) > 0.12:
            stable_since = now
            previous = nose
        if now >= next_report:
            print(f'До тяги {start_time-now:.1f} с, отклонение {error:.3f}°')
            next_report = now + 5
        if now >= start_time:
            ready(space, ship)
            delay = space.ut - start_time
            if delay > 1.2:
                print(f'Не включаем двигатель. Отклонение {error:.2f}°, задержка {delay:.2f} с.')
                return False
            stable = now - stable_since >= 1
            if error < 0.2 or (stable and error <= 1):
                print(f'Наведение {error:.3f}°, задержка {delay:.2f} с')
                return True
        time.sleep(0.03)


def set_limits(throttle):
    # Максимум 100%. Малая тяга нужна, чтобы не перескочить цель.
    return min(1, max(0.001, throttle))


def departure_throttle(height, speed_left, acceleration, sensitivity):
    """Здесь высота — прогноз ближайшего подхода к Муне, а не текущая высота."""
    if height <= TARGET_HEIGHT + 1000:
        return 0
    height_error = height - TARGET_HEIGHT
    speed_needed = height_error / sensitivity
    # Ограничиваем команду по оставшемуся запасу разгона.
    speed_needed = min(speed_needed, max(speed_left, 1))
    return set_limits(speed_needed / (1.3 * acceleration))


def fire(space, ship, node, direction, speed_change, duration, sensitivity):
    """Поддерживаем тягу до цели. Если изменился аппарат или пропала тяга, останавливаемся."""
    frame = ship.orbit.body.non_rotating_reference_frame
    initial_mass = ship.mass
    exhaust_speed = ship.specific_impulse * STANDARD_GRAVITY
    start_time = space.ut
    next_report = start_time
    seen_mun = False
    print(f'Включение, UT {start_time:.2f}')

    while True:
        ready(space, ship)
        now = space.ut
        check(now - start_time < duration * 1.25 + 24, 'Двигатель не выполнил манёвр вовремя.')
        nose = unit(ship.direction(frame))
        angle = angle_between(nose, direction)
        check(angle < 2.5, 'Во время тяги отклонение выросло до 2,5°.')
        thrust = ship.available_thrust
        check(thrust > 0, 'Нет доступной тяги. Проверь топливо и двигатель.')
        mass = ship.mass
        acceleration = thrust / mass
        # По формуле Циолковского оцениваем уже полученное изменение скорости.
        speed_added = exhaust_speed * math.log(initial_mass / mass)
        speed_left = speed_change - speed_added
        check(speed_left > -12, 'Расход превысил план. Тяга снята.')

        if node is not None:
            # Скругление, торможение и манёвры зонда. Читаем остаток из игры.
            remaining = node.remaining_burn_vector(frame)
            speed_left = dot(remaining, direction)
            check(math.isfinite(speed_left), 'Нет показаний узла.')
            if speed_left <= 0.06:
                break

        throttle = set_limits(speed_left / (0.8 * acceleration))
        message = f'остаток {speed_left:.2f} м/с'
        if sensitivity > 0 and speed_left <= 22:
            # Только под конец разгона от Кербина используем реальный прогноз встречи.
            flyby = ship.orbit.next_orbit
            if flyby is None or flyby.body.name != 'Mun':
                check(not seen_mun and speed_left > 0, 'Нет прогноза встречи с Муной.')
            else:
                seen_mun = True
                height = flyby.periapsis_altitude
                check(math.isfinite(height), 'Нет высоты встречи.')
                throttle = departure_throttle(height, speed_left, acceleration, sensitivity)
                message = f'прогноз перицентра Муны {height/1000:.3f} км'
                if throttle == 0:
                    break

        ship.control.throttle = throttle
        if now >= next_report:
            print(f'UT {now:.2f} | газ {throttle:.2%} | угол {angle:.2f}° | {message}')
            next_report = now + 1
        time.sleep(0.012)

    ship.control.throttle = 0
    print(f'Отсечка. UT {space.ut:.2f}')


def burn(space, ship, node_time, prograde, normal=0, sensitivity=0):
    """prograde — вдоль полёта, normal — поперёк плоскости орбиты, в м/с."""
    ready(space, ship)
    control = ship.control
    pilot = ship.auto_pilot
    check(not control.nodes and control.throttle == 0, 'Перед манёвром нужны газ 0 и пустой список узлов.')
    thrust = ship.available_thrust
    exhaust_speed = ship.specific_impulse * STANDARD_GRAVITY
    check(thrust > 0 and exhaust_speed > 0, 'Нет тяги или удельного импульса.')

    # 1. Сколько топлива и времени нужно для манёвра.
    speed_change = math.sqrt(prograde**2 + normal**2)
    fuel_mass = ship.mass * (1 - math.exp(-speed_change / exhaust_speed))
    fuel_per_second = thrust / exhaust_speed
    duration = fuel_mass / fuel_per_second
    # Центрируем время работы двигателя относительно узла. Это приближение.
    start_time = node_time - duration / 2
    print(f'Манёвр {speed_change:.2f} м/с, при полном газе {duration:.2f} с. План UT {start_time:.2f}')

    # 2. Ускоряем время только до начала разворота.
    coast(space, ship, start_time - 85, 50)
    if start_time - space.ut < 3 and sensitivity > 0:
        return False
    check(start_time - space.ut >= 3, 'Слишком поздно для разворота.')

    # 3. Ставим узел. Получаем направление тяги от игры.
    old_sas = control.sas
    old_angles = None
    node = control.add_node(node_time, prograde=prograde, normal=normal)
    try:
        control.sas = False
        frame = ship.orbit.body.non_rotating_reference_frame
        direction = unit(node.burn_vector(frame))
        if sensitivity > 0:
            # Перед разгоном сверяем план после перемотки.
            flyby = node.orbit.next_orbit
            if flyby is None or flyby.body.name != 'Mun':
                return False
            if abs(flyby.periapsis_altitude - TARGET_HEIGHT) > HEIGHT_ERROR:
                return False
            if math.degrees(flyby.inclination) > MAX_TILT:
                return False
            # Убираем пробный узел. Нужен прогноз текущей траектории корабля.
            node.remove()
            node = None

        # 4. Просим kRPC точнее навестись, если эта настройка доступна.
        if hasattr(pilot, 'attenuation_angle'):
            old_angles = pilot.attenuation_angle
            pilot.attenuation_angle = (0.35, 1.0, 0.35)
        aligned = align(space, ship, frame, direction, start_time)
        if not aligned and sensitivity > 0:
            return False
        check(aligned, 'Не завершён разворот. Загрузи последнее сохранение.')
        fire(space, ship, node, direction, speed_change, duration, sensitivity)
    finally:
        # Даже если внутри манёвра возникла ошибка, первым делом снимаем тягу.
        control.throttle = 0
        if node is not None:
            node.remove()
        steer(pilot, False)
        if old_angles is not None:
            pilot.attenuation_angle = old_angles
        control.sas = old_sas
    time.sleep(0.6)
    return True
