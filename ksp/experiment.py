"""Запуск только исследования. В KSP уже загружена орбита Кербина."""
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime
import krpc
import transfer
from guidance import check


def wait_for_data(process, filename):
    # Первая строка — заголовок. Ждём и вторую, с настоящими показаниями.
    for attempt in range(450):
        if process.poll() is not None:
            raise RuntimeError('Проверь kRPC и разреши подключение Flight log.')
        if filename.exists():
            with filename.open(encoding='utf-8') as file:
                file.readline()
                first_row = file.readline()
                if first_row.endswith('\n'):
                    return
        time.sleep(0.1)
    raise RuntimeError('45 секунд без данных. Разреши Flight log в KSP.')


def start_log(folder):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    filename = folder / ('flight_' + timestamp + '.csv')
    print('Телеметрия:', filename)
    script = Path(__file__).with_name('telemetry.py')
    # Отдельная программа пишет таблицу, пока основная управляет кораблём.
    process = subprocess.Popen([sys.executable, str(script), str(filename)])
    try:
        wait_for_data(process, filename)
    except BaseException:
        stop_log(process)
        raise
    return process


def stop_log(process):
    if process.poll() is None:
        process.terminate()
    process.wait()


def main():
    connection = krpc.connect(name='Lunar Prospector')
    space = connection.space_center
    ship = space.active_vessel
    check(ship.name == 'Lunar Prospector', 'Открой Lunar Prospector.')
    transfer.kerbin_ok(ship)
    check(ship.control.throttle == 0, 'Убери газ клавишей X.')
    process = start_log(Path(__file__).parent)
    try:
        check(space.active_vessel == ship, 'Активный аппарат изменился.')
        transfer.save_game(space, 'kerbin')
        transfer.run(space, 'kerbin')
        transfer.save_game(space, 'equator')
        check(process.poll() is None, 'Проверь CSV. Запись прервалась.')
    finally:
        stop_log(process)
        connection.close()


if __name__ == '__main__':
    main()
