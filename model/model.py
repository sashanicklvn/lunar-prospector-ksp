"""Расчёт конкретного перелёта без CSV и KSP. Внутри км, секунды, радианы.
Управляющие добавки и итоговые затраты для удобства выводим в м/с.
"""
from math import sqrt, sin, cos, radians, atan2, acos, acosh, sinh, cosh, exp, hypot, pi
import numpy as np
from numpy.linalg import norm

K, M = 3531.6, 65.138398  # параметры притяжения Кербина и Муны, км³/с²
R, RM, L = 600., 200., 12000.
START, GOAL = R + 80., RM + 100.
SOI = L * (M/K)**0.4
OMEGA = sqrt(K/L**3)
U = 345 * 9.80665  # эффективная скорость истечения, м/с

def bisect(f, left, right, tol):
    """Ищем ноль непрерывной функции. tol задаётся в единицах аргумента."""
    a, b = f(left), f(right)
    if a == 0: return left
    if b == 0: return right
    if a*b > 0:
        raise ValueError(f'Нет смены знака в интервале {left} .. {right}')
    while right-left > tol:
        mid = (left+right)/2
        v = f(mid)
        if v == 0: return mid
        if a*v < 0:
            right = mid
        else:
            left, a = mid, v
    return (left+right)/2

def ellipse(r, v, t0):
    """Из положения и скорости находим эллипс вокруг Кербина.
    Для этого перелёта переходный эллипс имеет определённый перицентр.
    """
    h = np.cross(r, v)
    a = 1/(2/norm(r) - v@v/K)
    eccentricity = np.cross(v, h)/K - r/norm(r)
    e = norm(eccentricity)
    if not 0 < e < 1:
        raise ValueError('Ожидался некруговой эллипс')
    x = eccentricity/e  # ось к перицентру
    y = np.cross(h/norm(h), x)
    b = a*sqrt(1-e*e)
    n = sqrt(K/a**3)
    E0 = atan2(r@y/b, r@x/a + e)
    mean0 = E0 - e*sin(E0)

    def state(t):
        mean = mean0 + n*(t-t0)
        # Уравнение Кеплера. Из |e sin E| <= e получаем границы.
        E = bisect(lambda u: u-e*sin(u)-mean, mean-e, mean+e, 1e-12)
        rate = n/(1-e*cos(E))
        position = a*(cos(E)-e)*x + b*sin(E)*y
        velocity = rate*(-a*sin(E)*x + b*cos(E)*y)
        return position, velocity
    return state

def relative(state, phase, t):
    """Вычитаем положение и скорость Муны в тот же момент."""
    angle = radians(phase) + OMEGA*t
    x, y = L*cos(angle), L*sin(angle)
    r, v = state(t)
    return r - [x, y, 0], v - OMEGA*np.array([-y, x, 0])

def approach(state, phase):
    # Интервал первого входа для этой ветви перелёта.
    t = bisect(lambda t: norm(relative(state, phase, t)[0])-SOI, 9000, 15500, 1e-6)
    r, v = relative(state, phase, t)
    h = np.cross(r, v)
    energy = v@v/2 - M/norm(r)
    if energy <= 0 or r@v >= 0:
        raise ValueError('Ожидалась входящая гиперболическая траектория')
    A = M/(2*energy)  # модуль большой полуоси гиперболы
    e = sqrt(1 + h@h/(A*M))
    rp = (h@h)/(M*(1+e))
    H = acosh((norm(r)/A+1)/e)
    remaining = (e*sinh(H)-H)*sqrt(A**3/M)
    return dict(entry=t, peri=t+remaining, radius=rp, cos_i=h[2]/norm(h),
                speed=sqrt(2*(energy+M/rp)), vin=norm(v), A=A, e=e)

def height(result, t):
    """Высота над нулевым уровнем Муны на входящей ветви, км."""
    if not result['entry'] <= t <= result['peri']:
        raise ValueError('Время вне участка подлёта')
    A, e = result['A'], result['e']
    mean = (result['peri']-t)*sqrt(M/A**3)
    H = bisect(lambda H: e*sinh(H)-H-mean, 0, 6, 1e-11)
    return A*(e*cosh(H)-1)-RM

def solve():
    v0 = sqrt(K/START)
    v1 = sqrt(K*(2/START-2/(START+L)))
    initial = ellipse(np.array([START,0.,0.]), np.array([0.,v1,0.]), 0)
    # Диапазоны поиска для выбранного пролёта, а не для произвольной миссии.
    phase = bisect(lambda p: approach(initial,p)['radius']-GOAL, 124.5, 125., 1e-8)
    return phase, approach(initial,phase), (v1-v0)*1000


def predict():
    phase, approach_data, departure = solve()
    circular = sqrt(M/GOAL)
    braking = 1000*(approach_data['speed'] - circular)
    fraction = 1 - exp(-(departure + braking)/U)
    period = 2*pi*sqrt(GOAL**3/M)
    return phase, approach_data, departure, braking, fraction, period


if __name__ == '__main__':
    phase, path, dv1, dv2, fraction, period = predict()
    print(f"Фазовый угол {phase:.4f}°, перелёт {path['peri']:.2f} с")
    print(f"Разгон {dv1:.2f} м/с, торможение {dv2:.2f} м/с")
    print(f"Расход {100*fraction:.3f}% начальной массы, период {period:.2f} с")
