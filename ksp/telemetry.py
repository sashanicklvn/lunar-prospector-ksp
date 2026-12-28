"""Пишем показания KSP в таблицу. Управления ракетой здесь нет."""
import csv
import math
import sys
import time
import krpc


def read_row(space, ship):
    start_time = space.ut
    orbit = ship.orbit
    body = orbit.body

    # Оси не вращаются вместе с планетой. Начало координат в центре текущего тела.
    frame = body.non_rotating_reference_frame
    x, y, z = ship.position(frame)
    speed_x, speed_y, speed_z = ship.velocity(frame)
    speed = math.sqrt(speed_x**2 + speed_y**2 + speed_z**2)

    # Высота над рельефом и географические координаты нужны относительно поверхности.
    surface = ship.flight(body.reference_frame)
    row = {
        'ut': start_time,
        'body': body.name,
        'stage': ship.control.current_stage,
        'mass_kg': ship.mass,
        'thrust_n': ship.thrust,
        'isp_s': ship.specific_impulse,
        'altitude_m': surface.mean_altitude,
        'orbital_speed': speed,
        'periapsis_alt_m': orbit.periapsis_altitude,
        'apoapsis_alt_m': orbit.apoapsis_altitude,
        'inclination_deg': math.degrees(orbit.inclination),
        'x_m': x,
        'y_m': y,
        'z_m': z,
        'latitude_deg': surface.latitude,
        'longitude_deg': surface.longitude,
        'surface_altitude_m': surface.surface_altitude,
        'throttle': ship.control.throttle,
        'available_thrust_n': ship.available_thrust,
        'vertical_speed': surface.vertical_speed,
        'vx_mps': speed_x,
        'vy_mps': speed_y,
        'vz_mps': speed_z,
        'eccentricity': orbit.eccentricity,
        'electric_charge': ship.resources.amount('ElectricCharge'),
        'ut_end': space.ut
    }
    # Пропускаем строку, если посреди чтения поменялось центральное тело.
    if ship.orbit.body.name != row['body']:
        return None
    return row


def record(space, file):
    writer = None
    last_time = None
    errors = 0
    while True:
        time.sleep(0.15)
        try:
            ship = space.active_vessel
            if ship.name != 'Lunar Prospector':
                continue
            row = read_row(space, ship)
            errors = 0
        except Exception as error:
            # При отделении ступени игра может кратковременно потерять аппарат.
            errors += 1
            if errors == 1:
                print('Перерыв в телеметрии:', error)
            if errors > 25:
                raise
            continue
        if row is None or row['ut'] == last_time:
            continue
        if writer is None:
            writer = csv.DictWriter(file, fieldnames=row.keys())
            writer.writeheader()
        writer.writerow(row)
        file.flush()
        last_time = row['ut']


if __name__ == '__main__':
    connection = krpc.connect(name='Flight log')
    filename = sys.argv[1]
    with open(filename, 'x', newline='', encoding='utf-8') as file:
        record(connection.space_center, file)
