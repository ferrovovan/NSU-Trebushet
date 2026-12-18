#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Расчётная модель рычажной метательной установки (катапульты) с упругим
приводом из резиновых жгутов.

Программа автономна: использует только стандартную библиотеку Python 3.
Параметры модели задаются внешним конфигурационным файлом в формате JSON
(ключ --config) и параметрами командной строки (ключ --set). Порядок
приоритета: значения по умолчанию, затем конфигурационный файл, затем
параметры --set.

Физическая модель. Рычаг с кольцом, ложей и снарядом рассматривается как
абсолютно твёрдое тело с одной степенью свободы — поворотом вокруг
неподвижной горизонтальной оси OX, проходящей через точку pivot. Момент
инерции тела вычисляется по точечным массам:

    I = m_lever*|r_lever|^2 + m_ring*|r_ring|^2
      + m_spoon*|r_spoon|^2 + m_payload*|r_payl|^2,

где |r| — расстояние от точки до оси OX (координаты x не учитываются).

Упругий элемент — замкнутая петля, охватывающая кольцо на рычаге и
закреплённая на неподвижном якоре A:

    L(theta) = 2*|R(theta) - A| + wrap,
    R(theta) = pivot + Rot_x(theta)*(R0 - pivot),
    F        = k*max(0, L - L0),                 (петля не работает на сжатие)
    tau_band = [ (R - pivot) x F*e_(A-R) ]_x.

Прочие слагаемые уравнения вращательного движения I*domega/dt = sum(tau):
вязкое демпфирование tau_d = -c*(dL/dtheta)^2*omega и момент силы тяжести
tau_g = sum(-m*g*(Rot_x(theta)*r)_y).

Интегрирование — явный метод Эйлера с шагом dt. Момент отделения снаряда:
при rel_mode = 1 — касание неподвижного упора theta_stop; при rel_mode = 0 —
максимум угловой скорости (или ослабление петли до F = 0).

После отделения строится баллистика с квадратичным сопротивлением воздуха
F_a = -(1/2)*rho*Cd*S*|v|*v; S — площадь миделя снаряда. Критерий
приземления — опускание центра снаряда на высоту d/2 от опорной поверхности.

Единицы измерения входных параметров (совпадают с листом Params сборки
FreeCAD): длина — мм, ускорение — мм/с^2, жёсткость — Н/мм, масса — кг,
диаметр снаряда — м. Внутри программы все величины приводятся к СИ.

Использование:
    python3 trebuchet_model.py
    python3 trebuchet_model.py --config params.json
    python3 trebuchet_model.py --set N_bands=3 --set pivot.2=170
    python3 trebuchet_model.py --json
    python3 trebuchet_model.py --plot --out-prefix run1

Результаты: сводка в стандартный вывод; файлы <prefix>_dynamics.csv
(t, theta, omega, L, F, tau), <prefix>_trajectory.csv и — при наличии
библиотеки matplotlib и ключе --plot — <prefix>_plot.png.
"""

import argparse
import csv
import json
import math
import sys

# ---------------------------------------------------------------- конфигурация
# Значения по умолчанию соответствуют учебной модели, откалиброванной по
# натурному выстрелу (декабрь 2026): пять жгутов по 8,5 Н/м, снаряд 6 г
# диаметром 22 мм; расчётная дальность 1,36 м при измеренной 1,35 м.
# Координаты — мировая система координат CAD-сборки, мм; ось рычага — OX.
DEFAULTS = {
    "g":          9810.0,        # ускорение свободного падения, мм/с^2
    "k1_band":    0.0085,        # жёсткость одного жгута, Н/мм
    "N_bands":    5,             # число жгутов (параллельное соединение)
    "k_band":     None,          # суммарная жёсткость, Н/мм; при >0
                                 # перекрывает произведение N_bands*k1_band
    "L0_band":    160.0,         # длина ненагруженной петли с обхватом, мм
    "wrap_band":  40.4,          # длина обхвата кольцом, входит в L, мм
    "c_damp":     0.01,          # коэффициент демпфирования, Н*с/м
    "m_stick":    0.0319,        # масса рычага, кг
    "m_ring":     0.0,           # масса кольца на рычаге, кг
    "m_spoon":    0.0114,        # масса ложи, кг
    "m_payload":  0.0060,        # масса снаряда, кг
    "d_payload":  0.022,         # диаметр снаряда, м
    "rho_air":    1.225,         # плотность воздуха, кг/м^3
    "Cd":         0.47,          # коэффициент лобового сопротивления шара
    "dt":         0.0005,        # шаг интегрирования участка разгона, с
    "theta_stop": 90.0,          # угол неподвижного упора, град
    "rel_mode":   1,             # 1 — отрыв на упоре, 0 — на максимуме omega
    "pivot":        [0.0,   0.0,   160.0],   # ось вращения рычага
    "anchor_coin":  [0.0, -59.56,   76.8],   # якорь петли A
    "anchor_ring":  [-1.0, -64.1,  199.3],   # кольцо R0 при theta = 0
    "r_lever":      [-1.0,  20.4,  -15.0],   # центр масс рычага, от оси
    "r_spoon":      [-1.0, 135.2, -104.0],   # центр масс ложи, от оси
    "r_payl":       [-1.0, 132.5, -107.6],   # центр снаряда, от оси
}


def deep_merge(base, extra):
    """Возвращает объединение словарей; вложенные словари сливаются."""
    result = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def set_dotted(cfg, path, raw):
    """Присваивание по пути вида «ключ» или «ключ.индекс» (для списков).
    Значение разбирается как JSON; при неудаче трактуется как строка."""
    keys = path.split(".")
    node = cfg
    for key in keys[:-1]:
        if isinstance(node, list):
            node = node[int(key)]
        else:
            node = node.setdefault(key, {})
    try:
        value = json.loads(raw)
    except ValueError:
        value = raw
    if isinstance(node, list):
        node[int(keys[-1])] = value
    else:
        node[keys[-1]] = value


# --------------------------------------------------------------------- модель
class Vec(tuple):
    """Вектор в трёхмерном пространстве на основе кортежа."""

    __slots__ = ()

    def __new__(cls, *args):
        if len(args) == 1:
            return tuple.__new__(cls, args[0])
        return tuple.__new__(cls, args)

    def __add__(self, other):
        return Vec(self[i] + other[i] for i in range(3))

    def __sub__(self, other):
        return Vec(self[i] - other[i] for i in range(3))

    def __mul__(self, scalar):
        return Vec(self[i] * scalar for i in range(3))

    __rmul__ = __mul__

    def cross(self, other):
        return Vec(self[1] * other[2] - self[2] * other[1],
                   self[2] * other[0] - self[0] * other[2],
                   self[0] * other[1] - self[1] * other[0])

    def length(self):
        return math.sqrt(sum(component ** 2 for component in self))

    def norm(self):
        return self * (1.0 / self.length())


def rot_x(theta, vector):
    """Поворот вектора вокруг оси OX на угол theta (рад)."""
    c, s = math.cos(theta), math.sin(theta)
    return Vec(vector[0], c * vector[1] - s * vector[2],
               s * vector[1] + c * vector[2])


class Trebuchet:
    """Расчётная модель метательной установки.

    Аргумент cfg — словарь параметров (см. DEFAULTS) в единицах
    конфигурации; внутри все значения переводятся в СИ.
    """

    def __init__(self, cfg):
        c = cfg
        self.g = float(c["g"]) * 1e-3                      # м/с^2
        k1 = float(c["k1_band"]) * 1e3                     # Н/м
        k_total = c.get("k_band")
        if k_total:
            self.k = float(k_total) * 1e3
            self.n_bands = max(1, round(self.k / k1)) if k1 else 1
        else:
            self.n_bands = max(1, int(round(float(c["N_bands"]))))
            self.k = k1 * self.n_bands
        self.L0 = float(c["L0_band"]) * 1e-3               # м
        self.wrap = float(c["wrap_band"]) * 1e-3           # м
        self.c_damp = float(c["c_damp"])                   # Н*с/м
        self.dt = float(c["dt"])                           # с
        self.theta_stop = math.radians(float(c["theta_stop"]))
        self.rel_mode = int(c["rel_mode"])
        self.m_ball = float(c["m_payload"])                # кг
        self.d_ball = float(c["d_payload"])                # м
        self.rho_air = float(c["rho_air"])                 # кг/м^3
        self.c_drag = float(c["Cd"])
        self.m_ring = float(c.get("m_ring", 0.0))

        def vector(key):
            return Vec(tuple(float(component) * 1e-3 for component in c[key]))

        self.pivot = vector("pivot")
        self.anchor = vector("anchor_coin")
        self.ring0 = vector("anchor_ring")
        self.r_payl = vector("r_payl")
        # (масса, плечо от оси OX); кольцо жёстко связано с рычагом
        self.bodies = [
            (float(c["m_stick"]), vector("r_lever")),
            (self.m_ring, self.ring0 - self.pivot),
            (float(c["m_spoon"]), vector("r_spoon")),
            (self.m_ball, self.r_payl),
        ]
        self.I = sum(m * (r[1] ** 2 + r[2] ** 2) for m, r in self.bodies)

    # -------------------------------------------------- кинематика упругого
    def ring(self, theta):
        """Положение кольца рычага при угле theta."""
        return self.pivot + rot_x(theta, self.ring0 - self.pivot)

    def band(self, theta):
        """Длина петли L (м) и сила натяжения F (Н) при угле theta."""
        ring = self.ring(theta)
        length = 2.0 * (ring - self.anchor).length() + self.wrap
        force = self.k * max(0.0, length - self.L0)
        return ring, length, force

    def dL_dtheta(self, theta, eps=1e-5):
        """Производная dL/dtheta центральными разностями."""
        def length(th):
            return 2.0 * (self.ring(th) - self.anchor).length() + self.wrap
        return (length(theta + eps) - length(theta - eps)) / (2.0 * eps)

    def torques(self, theta, omega):
        """Суммарный момент относительно оси OX, Н*м."""
        ring, length, force = self.band(theta)
        force_vector = (self.anchor - ring).norm() * force
        tau_band = (ring - self.pivot).cross(force_vector)[0]
        tau_gravity = sum(-m * self.g * rot_x(theta, r)[1]
                          for m, r in self.bodies)
        tau_damp = -self.c_damp * self.dL_dtheta(theta) ** 2 * omega
        return tau_band + tau_gravity + tau_damp, force, length

    # ------------------------------------------------------- участок разгона
    def run_launch(self, t_max=1.0):
        """Интегрирование до отделения снаряда.

        Возвращает пару (момент отрыва (t, theta, omega) или None,
        таблица шагов (t, theta_град, omega, L_мм, F, tau)).
        """
        theta = omega = t = 0.0
        rows = []
        omega_peak, theta_peak, t_peak = 0.0, 0.0, 0.0
        while t < t_max:
            torque, force, length = self.torques(theta, omega)
            omega += (torque / self.I) * self.dt
            theta += omega * self.dt
            t += self.dt
            rows.append((t, math.degrees(theta), omega, length * 1e3,
                         force, torque))
            if omega > omega_peak:
                omega_peak, theta_peak, t_peak = omega, theta, t
            peaked = (self.rel_mode == 0 and omega_peak > 1.0
                      and omega < 0.985 * omega_peak)
            if self.rel_mode == 1:
                release = theta >= self.theta_stop
            else:
                release = (theta >= self.theta_stop
                           or (force == 0.0 and t > 0.02)
                           or (peaked and theta > math.radians(8)))
            if release:
                if peaked and theta < self.theta_stop:
                    return (t_peak, theta_peak, omega_peak), rows
                return (t, theta, omega), rows
        return None, rows

    # ---------------------------------------------------- участок баллистики
    def ballistic(self, theta_r, omega_r, drag=True):
        """Полёт снаряда после отделения.

        Ось метания направлена вдоль мировой OY в сторону убывания y,
        поэтому дальность x = -y_world, высота z — мировая.
        Возвращает (t, x, z, вектор начальной скорости, плечо снаряда).
        """
        r_spoon = rot_x(theta_r, self.r_payl)
        velocity = Vec(0.0, -omega_r * r_spoon[2], omega_r * r_spoon[1])
        x, z = -r_spoon[1], self.pivot[2] + r_spoon[2]
        vx, vz = -velocity[1], velocity[2]
        area = math.pi * self.d_ball ** 2 / 4.0
        z_stop = 0.5 * self.d_ball
        step = max(10.0 * self.dt, 1e-4)
        ts, xs, zs = [0.0], [x], [z]
        t = 0.0
        while z > z_stop and t < 30.0:
            x_prev, z_prev = x, z
            speed = math.hypot(vx, vz)
            factor = (0.5 * self.rho_air * self.c_drag * area / self.m_ball
                      if drag else 0.0)
            vx -= factor * speed * vx * step
            vz -= (self.g + factor * speed * vz) * step
            x += vx * step
            z += vz * step
            t += step
            if z <= z_stop < z_prev:      # интерполяция момента касания
                fraction = (z_prev - z_stop) / (z_prev - z)
                x = x_prev + (x - x_prev) * fraction
                t -= step * (1.0 - fraction)
                z = z_stop
            ts.append(t)
            xs.append(x)
            zs.append(z)
        return ts, xs, zs, velocity, r_spoon

    # ------------------------------------------------------------- расчёт
    def solve(self):
        """Полный расчёт: разгон и два варианта баллистики.
        None, если рычаг не доходит до упора."""
        release, rows = self.run_launch()
        if release is None:
            return None
        t_r, theta_r, omega_r = release
        ts_drag, xs_drag, zs_drag, velocity, r_spoon = self.ballistic(
            theta_r, omega_r, drag=True)
        ts_vac, xs_vac, zs_vac, _, _ = self.ballistic(
            theta_r, omega_r, drag=False)
        return {
            "rows": rows,
            "release": release,
            "v": math.hypot(*velocity),
            "vx": math.hypot(velocity[0], velocity[1]),
            "vz": velocity[2],
            "alpha_deg": math.degrees(math.atan2(
                velocity[2], math.hypot(velocity[0], velocity[1]))),
            "h0": self.pivot[2] + r_spoon[2],
            "trajectory": (ts_drag, xs_drag, zs_drag),
            "trajectory_vacuum": (ts_vac, xs_vac, zs_vac),
            "range_drag": xs_drag[-1],
            "range_vacuum": xs_vac[-1],
            "flight_time": ts_drag[-1],
            "height_max": max(zs_drag),
        }


# ------------------------------------------------------------------ интерфейс
def write_csv_files(prefix, result):
    """Запись таблиц разгона и траектории; возвращает имена файлов."""
    name_dyn = "%s_dynamics.csv" % prefix
    name_traj = "%s_trajectory.csv" % prefix
    with open(name_dyn, "w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["t_s", "theta_deg", "omega_rad_s",
                         "L_band_mm", "F_band_N", "tau_Nm"])
        for row in result["rows"]:
            writer.writerow([round(value, 6) for value in row])
    ts, xs, zs = result["trajectory"]
    tv, xv, zv = result["trajectory_vacuum"]
    with open(name_traj, "w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["t_s", "x_m", "z_m",
                         "t_no_drag", "x_no_drag", "z_no_drag"])
        for i in range(len(ts)):
            j = min(int(i * len(ts) / max(1, len(tv))), len(tv) - 1)
            writer.writerow([round(ts[i], 5), round(xs[i], 4), round(zs[i], 4),
                             round(tv[j], 5), round(xv[j], 4), round(zv[j], 4)])
    return name_dyn, name_traj


def plot_png(prefix, result):
    """Построение графика разгона и траектории (нужен matplotlib)."""
    try:
        import os
        import tempfile
        os.environ.setdefault(
            "MPLCONFIGDIR",
            os.path.join(tempfile.gettempdir(), "mpl_trebuchet"))
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Построение графика пропущено: библиотека matplotlib недоступна.")
        return
    rows = result["rows"]
    ts, xs, zs = result["trajectory"]
    tv, xv, zv = result["trajectory_vacuum"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    ax1.plot([row[1] for row in rows], [row[2] for row in rows],
             label="omega(theta)")
    ax1.plot([row[0] for row in rows], [row[4] for row in rows],
             label="F(t)", alpha=0.7)
    ax1.set_xlabel("theta, град / t, c")
    ax1.legend()
    ax1.grid(True)
    ax1.set_title("Разгон рычага")
    ax2.plot(xs, zs, label="с сопротивлением, %.2f м" % result["range_drag"])
    ax2.plot(xv, zv, "--", label="без сопротивления, %.2f м"
             % result["range_vacuum"])
    ax2.set_xlabel("дальность, м")
    ax2.set_ylabel("высота, м")
    ax2.legend()
    ax2.grid(True)
    ax2.set_title("Траектория снаряда")
    fig.tight_layout()
    name = "%s_plot.png" % prefix
    fig.savefig(name, dpi=120)
    print("График сохранён: %s" % name)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Расчётная модель рычажной метательной установки "
                    "с упругим приводом.")
    parser.add_argument("--config",
                        help="файл конфигурации JSON (образец — ключ --json)")
    parser.add_argument("--set", action="append", default=[],
                        metavar="КЛЮЧ=ЗНАЧЕНИЕ",
                        help="переопределение параметра, например "
                             "--set N_bands=3 или --set pivot.2=170")
    parser.add_argument("--out-prefix", default="sim",
                        help="префикс выходных файлов (по умолчанию sim)")
    parser.add_argument("--plot", action="store_true",
                        help="сохранить график PNG (нужен matplotlib)")
    parser.add_argument("--json", action="store_true", dest="dump_json",
                        help="вывести объединённую конфигурацию и завершить")
    parser.add_argument("--quiet", action="store_true",
                        help="не выводить сводку расчёта")
    args = parser.parse_args(argv)

    cfg = dict(DEFAULTS)
    if args.config:
        with open(args.config, encoding="utf8") as f:
            cfg = deep_merge(cfg, json.load(f))
    for item in args.set:
        if "=" not in item:
            sys.exit("Ошибка: ожидается КЛЮЧ=ЗНАЧЕНИЕ, получено %r" % item)
        key, value = item.split("=", 1)
        set_dotted(cfg, key.strip(), value.strip())

    if args.dump_json:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0

    model = Trebuchet(cfg)
    result = model.solve()
    if result is None:
        print("Расчёт не завершён: момента упругого элемента недостаточно "
              "для поворота рычага до упора. Проверьте k1_band, N_bands, "
              "theta_stop.")
        return 1

    name_dyn, name_traj = write_csv_files(args.out_prefix, result)

    if not args.quiet:
        t_r, theta_r, omega_r = result["release"]
        print("Упругая система: N=%d, суммарная жёсткость %.1f Н/м; "
              "L0=%.1f см; упор %.0f град; I=%.2e кг*м^2"
              % (model.n_bands, model.k, model.L0 * 100,
                 math.degrees(model.theta_stop), model.I))
        print("Отрыв снаряда: t=%.3f c, theta=%.1f град, omega=%.1f рад/с"
              % (t_r, math.degrees(theta_r), omega_r))
        print("Скорость v=%.2f м/с (горизонтальная %.2f, вертикальная %.2f); "
              "угол %.1f град; высота отрыва %.2f м"
              % (result["v"], result["vx"], result["vz"],
                 result["alpha_deg"], result["h0"]))
        print("Дальность: %.2f м (с сопротивлением воздуха), %.2f м (без); "
              "максимальная высота %.2f м; время полёта %.2f с"
              % (result["range_drag"], result["range_vacuum"],
                 result["height_max"], result["flight_time"]))
        print("Файлы: %s, %s" % (name_dyn, name_traj))

    if args.plot:
        plot_png(args.out_prefix, result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
