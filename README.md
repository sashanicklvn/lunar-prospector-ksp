<div align="center">

<img src="https://nssdc.gsfc.nasa.gov/image/spacecraft/lunarprosp.gif" width="260" alt="Lunar Prospector">

# Lunar Prospector в KSP

**Моделирование лунной миссии NASA 1998 года в Kerbal Space Program**

</div>

## О проекте

**Lunar Prospector** — станция NASA, которая в 1998–1999 годах изучала Луну с полярной орбиты и нашла признаки водяного льда у полюсов. В конце миссии её направили в кратер у южного полюса.

В Kerbal Space Program мы воспроизвели основные этапы миссии и сравнили данные о взлёте ракеты с расчётом по собственной физико-математической модели на Python.

## Миссия в KSP

**Старт с Кербина** → **орбита Кербина 80 км** → **перелёт к Муне** → **полярная орбита** → **падение у южного полюса**

Ракетой управляли скрипты на Python через kRPC. Перед сходом с орбиты Муны мы вручную скорректировали узел манёвра.

### Что получилось

| Параметр | Результат |
|---|---|
| Орбита Кербина | 79,45 × 80,06 км |
| Орбита Муны до схода | 99,68 × 99,85 км, наклонение 89,666° |
| Последние координаты перед ударом | 81,9778° ю. ш., 151,0715° з. д., около 28 км от южного полюса |
| Скорость относительно поверхности на высоте 65,6 м над грунтом | 606,2 м/с |

[Видео полёта и запись видеоотчёта](https://disk.yandex.ru/d/UhvIzO7oRGsEaQ)

### Графики

Графики построены по [телеметрии полёта](flight_data/final3.csv). Через 225,18 с после старта ракета находилась на высоте 37,235 км, а высота апоцентра в KSP составляла 80,963 км. Для того же момента расчёт с профилем давления Кербина дал апоцентр 79,987 км, с экспоненциальным приближением — 45,884 км. В обоих расчётах мы использовали силу сопротивления из телеметрии.

![Выведение](flight_data/grafik_1_vyvedenie.png)
![Перелёт](flight_data/grafik_2_perelet.png)
![Орбиты](flight_data/grafik_3_orbity.png)
![Падение](flight_data/grafik_4_padenie.png)

### Кадры полёта

| | |
|---|---|
| ![](screenshots/01_start_s_kerbina.png) Старт | ![](screenshots/04_orbita_kerbina.png) Орбита Кербина |
| ![](screenshots/06_traektoriya_pereleta.png) Перелёт к Муне | ![](screenshots/10_polyarnaya_orbita_muny.png) Полярная орбита Муны |
| ![](screenshots/12_padenie_k_yuzhnomu_polyusu.png) Падение | ![](screenshots/14_itog_poleta.png) Итог полёта |

Остальные кадры лежат в папке [screenshots](screenshots).

## Что лежит в репозитории

| Папка / файл | Что это |
|---|---|
| [docs/research.md](docs/research.md) | описание миссии, физика полёта, расчёт Δv и источники, файлы отчёта и презентации проекта|
| [Автопилот и телеметрия](ksp%28autopilot_telemetry%29/) | скрипты управления полётом и записи данных |
| [flight_data/final3.csv](flight_data/final3.csv) | телеметрия итогового полёта |
| [flight_data/plot_flight_v2.py](flight_data/plot_flight_v2.py) | построение графиков по телеметрии |
| [screenshots/](screenshots) | кадры этапов полёта |
| [lunar_prospector.craft](rocket%28.craft_file%29/lunar_prospector.craft) | файл ракеты из KSP |

## Команда «Lunar Prospector»

Группа М8О-114БВ-26

| Участник | Роль |
|---|---|
| Родионова Александра | координация проекта, сборка ракеты, полёт в KSP и видеозапись |
| Порфирьева Полина | физическая и математическая модели |
| Доронина Евгения | программирование и обработка телеметрии |

## Источники

[NASA NSSDCA](https://nssdc.gsfc.nasa.gov/nmc/spacecraft/display.action?id=1998-001A) · [NASA Science](https://science.nasa.gov/mission/lunar-prospector/) · [Lunar Prospector Mission Handbook, 1998](https://pds-geosciences.wustl.edu/missions/lunarp/schandbk.pdf)

Полный список в [ресерч-доке](docs/research.md).

---

<sub>Проект по дисциплине «Введение в авиационную и ракетно-космическую технику», МАИ, 2026</sub>
