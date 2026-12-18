# -*- coding: utf-8 -*-
"""
Динамика самодельного требушета на резинках. Запускается ВНУТРИ FreeCAD:

    exec(open("/home/vovan/NSU/Mechanics/model/trebuchet_sim.py").read())

Версия под ЧИСТУЮ сборку (2026-12-02): все детали — статичные Part::Feature
«Импорт_*» / настоящие имена (Рама, Рычаг, Ложка, Защёлка-шептало, ...),
без внешних ссылок и контейнеров. Движение: рычаг+ложка+шарик поворачиваются
вокруг мировой оси X через PPT; защёлка — вокруг своей оси штифта.
Резинка (4 живых цилиндра) создаётся макросом на месте, если её нет.

Модель: рычаг (палка+ухо+ложка+снаряд) — твёрдое тело с одной степенью
свободы. Силы: натяжение резинки k*(L(theta)-L0), демпфирование, вес.
Отрыв снаряда — пик скорости (rel_mode=0) или жёсткий упор (rel_mode=1).
Баллистика — с квадратичным сопротивлением воздуха. Единицы: СИ.
Константы — из листа «Параметры симуляции» (Params), A=имя, B=значение.
"""
import math, csv

import FreeCAD as App

DOC_NAME = globals().get("DOC_NAME", None)
CSV_MAIN = "/home/vovan/NSU/Mechanics/out/sim_dynamics.csv"
CSV_TRAJ = "/home/vovan/NSU/Mechanics/out/sim_trajectory.csv"


def _find_doc():
    if DOC_NAME:
        try:
            return App.getDocument(DOC_NAME)
        except Exception:
            pass
    for d in App.listDocuments().values():
        if d.getObject("Params") is not None and d.getObject("Импорт_Рычаг") is not None:
            return d
    for d in App.listDocuments().values():
        if "требушет" in (d.FileName or "").lower() or "trebuchet" in d.Name.lower():
            return d
    raise RuntimeError(
        "Не найден документ требушета. Откройте Требушет.FCStd — в нём должны "
        "быть таблица «Параметры симуляции» (Params) и деталь «Рычаг».")


doc = _find_doc()
print("Документ симуляции: %s  (%s)" % (doc.Name, doc.FileName or "не сохранён"))

try:
    import FreeCADGui as _Gui0
    _Gui0.setActiveDocument(doc.Name)
    _gd = _Gui0.getDocument(doc.Name)
    if getattr(_gd, "ActiveView", None) is None:
        _v3 = _Gui0.get3DViewByNum(0)
        if _v3 is not None:
            _Gui0.setActiveView(_v3)
    _Gui0.updateGui()
except Exception as _e:
    print("не удалось сделать окно 3D активным: %s" % _e)

# ---------- параметры из таблицы ----------
sheet = doc.getObject("Params")
P = {}
if sheet:
    r = 1
    while True:
        try:
            key = sheet.get("A%d" % r).strip()
        except Exception:
            break
        if not key:
            break
        try:
            P[key] = float(sheet.get("B%d" % r))
        except Exception:
            P[key] = sheet.get("B%d" % r)
        r += 1


def p(name, default):
    return P.get(name, default)


g      = p("g", 9810.0) * 1e-3          # м/с^2
k1_band = p("k1_band", 0.06) * 1e3      # Н/м на одну резинку
N_bands = int(round(p("N_bands", 0)))
if N_bands > 0:
    k_band = k1_band * N_bands
else:
    # строки N_bands нет: берём k_band, а если и её нет — ОДНА резинка k1
    # (раньше молча подставлялись 150 Н/м = старых 2 резинки)
    k_band  = p("k_band", k1_band)
    N_bands = max(1, int(round(k_band / k1_band)))
print("Резинки: N=%d шт x %.0f Н/м => k_band=%.0f Н/м" % (N_bands, k1_band, k_band))
L0     = p("L0_band", 110.0) * 1e-3
wrap   = p("wrap_band", 40.4) * 1e-3
c_band = p("c_damp", 0.5)
m_stick, m_ring = p("m_stick", 0.0141), p("m_ring", 0.0017)
m_spoon, m_payl = p("m_spoon", 0.0022), p("m_payload", 0.10)
rho    = p("rho_air", 1.225)
Cd     = p("Cd", 0.47)
d_payl = p("d_payload", 0.05)
dt     = p("dt", 0.0005)
theta_release = math.radians(p("theta_stop", 100.0))
rel_mode = int(p("rel_mode", 1))   # по умолчанию жёсткий упор (rec_2_stop); пик скорости — строкой rel_mode=0

# ---------- геометрия (мировые координаты, мм -> м) ----------
PPT = App.Vector(p("pivot_x", 0), p("pivot_y", 0), p("pivot_z", 160)) * 1e-3

def _coin_anchor():
    """Точка крепления резинки к «монетке» = горловина крючка, ПО ГЕОМЕТРИИ:
    перемещаем/заменяем крючок — физика и отрисовка резинок следуют за ним.
    Горловина = первая сверху высота, где сечение распадается на 2 доли (губы).
    Если крючка нет/не опознал — запасной вариант из Params anchor_coin_*."""
    hook = doc.getObject("Импорт_Крючок_монета")   # Part::Feature или App::Link на сборку
    if hook is not None:
        try:
            sh = hook.Shape                        # Link безlinked/не открыт — Shape нет
        except Exception:
            sh = None
        if sh is None or sh.isNull():
            print("Якорь монетки: «Крючок-монета» без геометрии (ссылка не разведена?), беру Params.")
            hook = None
    if hook is not None:
        sh = hook.Shape; bb = sh.BoundBox
        z = bb.ZMax - 0.5
        while z > bb.ZMax - 20.0:                    # арка крючка < 20 мм
            try: ws = sh.slice(App.Vector(0, 0, 1), float(z))
            except Exception: ws = []
            if len(ws) >= 2:                         # попали в горловину
                ys = [v.Point.y for w in ws for v in w.Vertexes]
                if ys:
                    a = App.Vector(0.0, sum(ys) / len(ys), z)
                    print("Якорь монетки по геометрии: (0; %.1f; %.1f) мм" % (a.y, a.z))
                    return a
            z -= 1.0
        print("Якорь монетки: горловина не найдена, беру Params.")
    return App.Vector(p("anchor_coin_x", 0), p("anchor_coin_y", -62.1),
                      p("anchor_coin_z", 74.2))

A = _coin_anchor() * 1e-3
R0  = App.Vector(p("anchor_ring_x", -1), p("anchor_ring_y", -64.1), p("anchor_ring_z", 199.3)) * 1e-3
def _latch_axis():
    """ось штифта защёлки: строки Params важнее, иначе — мерить по живому штифту
    (цилиндр r~1.9 вдоль X), иначе старое дефолтное значение."""
    y = p("latch_axis_y", None); z = p("latch_axis_z", None)
    if y is not None and z is not None:
        return App.Vector(0, y, z)
    pin = doc.getObject("Импорт_Штифт_защёлки")
    if pin is not None:
        for f in pin.Shape.Faces:
            s = f.Surface
            if (s.TypeId == "Part::GeomCylinder" and abs(abs(s.Axis.x) - 1.0) < 1e-6
                    and 1.5 < s.Radius < 2.5):
                c = f.BoundBox.Center
                return App.Vector(0, c.y, c.z)
    return App.Vector(0, 75.7, 91.0)


LATCH_AX = _latch_axis()  # ось штифта защёлки, мир мм

# ---------- детали ----------
LEV   = doc.getObject("Импорт_Рычаг")
SPN   = doc.getObject("Импорт_Ложка")
LATCH = doc.getObject("Импорт_Защёлка_шептало")
BALL  = doc.getObject("BallWood") or doc.getObject("Шарик деревянный")
if LEV is None or SPN is None:
    raise RuntimeError("В сборке нет деталей «Рычаг»/«Ложка» (Импорт_Рычаг / Импорт_Ложка).")

LEV_BASE = App.Placement(LEV.Placement)
SPN_BASE = App.Placement(SPN.Placement)
LAT_BASE = App.Placement(LATCH.Placement) if LATCH is not None else None
BALL_BASE = App.Placement(BALL.Placement) if BALL is not None else None


def com_world(stat_obj):
    """центр масс мировой формы статичной детали, м
    (у Импорт_* геометрия уже мировая: Shape.CenterOfMass — она и есть мир;
    Placement.multiply здесь УБИРАТЬ нельзя — баг 10.12: у Рычага/Ложки
    ненулевой Placement и он уже встроен в Shape, повторный multVec задирал
    ЦМ рычага на 140 мм вверх и порол I и гравитационный момент)"""
    sh = stat_obj.Shape
    try:
        com = sh.CenterOfMass
    except Exception:
        com = App.Vector(0, 0, 0); V = 0.0
        for s in sh.Solids:
            com = com + s.CenterOfMass * s.Volume; V += s.Volume
        if V > 0:
            com = com * (1.0 / V)
    return com * 1e-3


# страховка: снаряд домой (в стакан ложки) — если остался после прошлого прогона
# NB: o.Shape и его грани УЖЕ мировые (placement применён геттером);
# повторный multVec(SP*.Placement) удваивает координаты — не делать!
if BALL is not None:
    _raw = BALL.Shape.copy(); _raw.Placement = App.Placement()
    _localc = _raw.BoundBox.Center                                # центр шара в локальных
    _bc = BALL.Placement.multVec(_localc)                         # центр шара, мир
    _r_ball = _raw.BoundBox.XLength / 2.0
    # Страховка ТРОГАЕТ шар только в двух бедах: (а) врос в стенку ложки
    # (пересечение > 1 мм3 — старый баг вертикальной посадки), (б) улетел и остался
    # от прошлого прогона (не касается ложки). Ручную посадку пользователя НЕ меняем.
    _inter = BALL.Shape.common(SPN.Shape).Volume
    _gap = BALL.Shape.distToShape(SPN.Shape)[0]
    if _inter > 1.0 or _gap > 2.0:
        # ПОСАДКА ВДОЛЬ ОСИ СТАКАНА (ось наклонена ~37°, вертикальный «уронить»
        # сажал шар боком в стенку — баг 02.12). Глубину седла ищем бисекцией.
        _face = None
        for _f in SPN.Shape.Faces:
            _s = _f.Surface
            if _s.TypeId == "Part::GeomCylinder" and 11.0 < _s.Radius < 12.0:
                _c = _f.BoundBox.Center
                if _face is None or _c.z > _face.BoundBox.Center.z:
                    _face = _f
        if _face is not None:
            import Part as _Part
            _a = App.Vector(_face.Surface.Axis); _a.normalize()
            _c0 = _face.BoundBox.Center
            _t0 = _a.dot(_c0)
            _tmax = max(_a.dot(_v.Point) for _v in _face.Vertexes)
            def _blocked(_d):
                _ctr = _c0 + _a * ((_tmax - _d) - _t0)
                return _Part.makeSphere(_r_ball, _ctr).common(SPN.Shape).Volume > 0.2
            _lo, _hi = 0.5, 45.0
            if _blocked(_hi):
                for _ in range(14):
                    _mid = 0.5 * (_lo + _hi)
                    if _blocked(_mid): _hi = _mid
                    else: _lo = _mid
            _tgt = _c0 + _a * ((_tmax - _lo - 0.2) - _t0)         # на упоре, зазор 0,2 мм
        else:
            _tgt = SPN.Shape.BoundBox.Center
            _tgt = App.Vector(_tgt.x, _tgt.y, _tgt.z - _r_ball + 3.0)
        print("Шарик: пересечение %.1f мм3 / зазор %.1f мм — сажу в седло (%.1f;%.1f;%.1f)."
              % (_inter, _gap, _tgt.x, _tgt.y, _tgt.z))
        _off = BALL_BASE.Rotation.multVec(_localc)
        BALL.Placement = App.Placement(_tgt - _off, BALL_BASE.Rotation)
        BALL_BASE = App.Placement(BALL.Placement)
        _bc = _tgt
    else:
        print("Шарик в ложке (зазор %.2f мм) — посадку не трогаю." % _gap)

r_stick = com_world(LEV) - PPT
r_spoon = com_world(SPN) - PPT
r_ring = App.Vector(0, 0, 0)
print("ЦМ рычага r=%s мм | ЦМ ложки r=%s мм" % (
      tuple(round(v * 1e3, 1) for v in r_stick), tuple(round(v * 1e3, 1) for v in r_spoon)))
if BALL is not None:
    # ВАЖНО: центр шара, а не начало координат (у ручных сдвигов Base != центр!)
    bc = _bc * 1e-3
    r_payl = bc - PPT
    print("Снаряд: %s, мир (%.1f, %.1f, %.1f) мм, масса %.5f кг" % (
          BALL.Label, bc.x * 1e3, bc.y * 1e3, bc.z * 1e3, m_payl))
else:
    r_payl = r_spoon + App.Vector(0, 0, -0.01)

bodies = [(m_stick, r_stick), (m_ring, r_ring), (m_spoon, r_spoon)]
if m_payl > 0:
    bodies.append((m_payl, r_payl))


def perp2(r):
    return r.y ** 2 + r.z ** 2


I = sum(m * perp2(r) for m, r in bodies)


def rot_x(th):
    c, s = math.cos(th), math.sin(th)
    return lambda v: App.Vector(v.x, c * v.y - s * v.z, s * v.y + c * v.z)


def ring_at(th):
    return PPT + rot_x(th)(R0 - PPT)


def dLdtheta(th):
    e = 1e-5
    def L(t):
        return 2.0 * (ring_at(t) - A).Length + wrap
    return (L(th + e) - L(th - e)) / (2 * e)


def torques(th, om):
    R = ring_at(th)
    L = 2.0 * (R - A).Length + wrap
    F = k_band * max(0.0, L - L0)
    fvec = (A - R); fvec.normalize(); fvec = fvec * F
    rR = R - PPT
    tau_band = rR.cross(fvec).x
    tau_g = sum(-m * g * (rot_x(th)(r)).y for m, r in bodies)
    tau_d = -c_band * (dLdtheta(th) ** 2) * om
    return tau_band + tau_g + tau_d, F, L


# ---------- поза: поворот вокруг мировой оси X через PPT ----------
# ВНИМАНИЕ: Placement'ы деталей — в МИЛЛИМЕТРАХ (PPT в физике — в метрах!),
# поэтому точка оси здесь берётся в мм; иначе вращение идёт вокруг (0,0,0),
# и рычаг с защёлкой улетают за пределы стола (баг 02.12.2026).
def W_of(th_deg):
    q = App.Rotation(App.Vector(1, 0, 0), th_deg)
    Pm = PPT * 1e3
    return App.Placement(Pm - q.multVec(Pm), q)


def pose(th_deg):
    W = W_of(th_deg)
    LEV.Placement = W.multiply(LEV_BASE)
    SPN.Placement = W.multiply(SPN_BASE)


def ball_pose(th_deg):
    if BALL is None:
        return
    BALL.Placement = W_of(th_deg).multiply(BALL_BASE)


# ---------- резинка: 4 живых цилиндра, создаются при отсутствии ----------
# поза считается ОТ ФИЗИКИ: низ струны намертво на крючке-монете, верх —
# фактическая точка кольца ring_at(theta) (тот же расчёт, что в силах),
# радиус струны тоннет при растяжении (сохранение объёма резины).
R_PIN_UP, R_PIN_DN = 1.8, 2.0
STRAND_X = 4.4                       # полузазор струн по X, мм
BAND_NAMES = {"up": "Резинка (верх)", "dn": "Резинка (низ)",
              "sl": "Резинка (лево)", "sr": "Резинка (право)"}


def _mk_band():
    grp = doc.getObject("RubberPack")
    if grp is None:
        grp = doc.addObject("App::DocumentObjectGroup", "RubberPack")
        grp.Label = "Резинка (подсборка)"
    Aw, Rw = A * 1e3, R0 * 1e3        # мир мм
    home = {}
    objs = {}
    def cyl(key, r, h, base, dirv):
        nm = BAND_NAMES[key]
        o = next((x for x in doc.Objects
                  if x.Label == nm and x.isDerivedFrom("Part::Primitive")), None)
        if o is None:
            o = doc.addObject("Part::Cylinder", nm.replace("(", "_").replace(")", "").replace(" ", "_"))
        o.Label = nm
        o.Radius, o.Height = r, h
        rot = App.Rotation(App.Vector(0, 0, 1), dirv)
        o.Placement = App.Placement(base, rot)
        if o not in grp.Group:
            grp.addObject(o)
        home[key] = (App.Placement(o.Placement), float(o.Height), float(o.Radius))
        objs[key] = o                # NB: ссылку держим сразу — getObject по Label не работает
        return o
    cyl("dn", R_PIN_DN, 12.0, Aw - App.Vector(6, 0, 0), App.Vector(1, 0, 0))
    cyl("up", R_PIN_UP, 10.0, Rw - App.Vector(5, 0, 0), App.Vector(1, 0, 0))
    for sgn, key in ((-1, "sl"), (+1, "sr")):
        b = App.Vector(sgn * STRAND_X, Aw.y, Aw.z)
        t = App.Vector(Rw.x + sgn * STRAND_X, Rw.y, Rw.z)
        cyl(key, 1.0, (t - b).Length, b, t - b)
    return grp, home, objs


RUBBER, BAND_HOME, BAND_OBJS = _mk_band()
# струны: ключ -> (объект, низ(неподвижный), верх(домой), радиус(домой))
_STRAND = {}
for _k, _s in (("sl", -1), ("sr", +1)):
    _pl, _h, _r = BAND_HOME[_k]
    _STRAND[_k] = (BAND_OBJS[_k], _pl.multVec(App.Vector(0, 0, 0)),
                   _pl.multVec(App.Vector(0, 0, _h)), _r)


def _band_restore():
    for _k, (_plc, _h, _r) in BAND_HOME.items():
        o = BAND_OBJS.get(_k)
        if o is None:
            continue
        try:
            o.Radius, o.Height = _r, _h
        except Exception:
            pass
        o.Placement = _plc


def band_pose(th_deg):
    """струны натягиваются от текущего угла рычага (внешний фактор — он)."""
    W = W_of(min(max(th_deg, 0.0), 100.0))
    up = BAND_OBJS.get("up")
    if up is not None:
        up.Placement = W.multiply(BAND_HOME["up"][0])
    Pm = PPT * 1e3
    ring = Pm + rot_x(math.radians(th_deg))(R0 * 1e3 - Pm)   # мир мм, как в силах
    for _k, _sgn in (("sl", -1.0), ("sr", 1.0)):
        ent = _STRAND.get(_k)
        if ent is None:
            continue
        o, b0, t0, r0 = ent
        t = App.Vector(ring.x + _sgn * STRAND_X, ring.y, ring.z)
        axis = t - b0
        if axis.Length < 1.0:
            continue
        L_home = (t0 - b0).Length
        try:
            o.Height = axis.Length
            o.Radius = max(0.35, r0 * math.sqrt(L_home / axis.Length))
        except Exception:
            pass
        o.Placement = App.Placement(b0, App.Rotation(App.Vector(0, 0, 1), axis))


def _rubber_pack(visible):
    if RUBBER.ViewObject is not None:
        RUBBER.ViewObject.Visibility = bool(visible)


_rubber_pack(True)
if BALL is not None and BALL.ViewObject is not None:
    BALL.ViewObject.Visibility = True   # шарик могли выключить между прогонами

# ---------- защёлка спуска ----------
LATCH_SWING_DEG = -30


def latch_swing(a_deg):
    if LATCH is None or LAT_BASE is None:
        return
    q = App.Rotation(App.Vector(1, 0, 0), a_deg)
    La = LATCH_AX  # мм — та же размерность, что у Placement (см. W_of)
    W = App.Placement(La - q.multVec(La), q)
    LATCH.Placement = W.multiply(LAT_BASE)


GUI = False
try:
    import FreeCADGui as Gui
    GUI = True
except Exception:
    pass

# ---------- темп воспроизведения ----------
SHOW_ACCEL_SEC  = float(globals().get("SHOW_ACCEL_SEC", 2.5))
T_ACCEL_SEC     = float(globals().get("T_ACCEL_SEC", 0.10))
PLAY_SCALE      = float(globals().get("PLAY_SCALE", 2.0))
PLAY_FPS        = float(globals().get("PLAY_FPS", 30.0))
PAUSE_RELEASE   = float(globals().get("PAUSE_RELEASE", 0.4))
FRAME_CAP       = float(globals().get("FRAME_CAP", 0.20))
import time as _time
_clock = [_time.perf_counter()]
ACCEL_SCALE = SHOW_ACCEL_SEC / max(1e-3, T_ACCEL_SEC)


def pace(dt_model, extra=0.0, scale=1.0):
    if not (ANIMATE and GUI):
        return
    want = min(max(dt_model * scale, 1.0 / PLAY_FPS), FRAME_CAP) + extra
    wait = want - (_time.perf_counter() - _clock[0])
    if wait > 0:
        _time.sleep(wait)
    _clock[0] = _time.perf_counter()
    Gui.updateGui()


# ---------- основной прогон ----------
ANIMATE = globals().get("ANIMATE", True)
_tr = doc.getObject("Trajectory")
if ANIMATE and GUI:
    if _tr is not None and _tr.ViewObject is not None:
        _tr.ViewObject.Visibility = False
    try:
        Gui.SendMsgToActiveView("ViewFit")
    except Exception:
        pass
    print("Старт через 1 с…")
    _time.sleep(1.0)
    _clock[0] = _time.perf_counter()
    if LATCH is not None and LATCH_SWING_DEG:
        for _i in range(1, 9):
            latch_swing(LATCH_SWING_DEG * _i / 8.0)
            Gui.updateGui()
            _time.sleep(0.012)

th, om, t = 0.0, 0.0, 0.0
rows = []
released = None
om_peak, th_peak, t_peak = 0.0, 0.0, 0.0
n = 0


def restore_all():
    latch_swing(0.0)
    _band_restore()
    _rubber_pack(True)
    pose(0.0)
    if BALL is not None:
        BALL.Placement = BALL_BASE
        if BALL.ViewObject is not None:
            BALL.ViewObject.Visibility = True


try:
    while t < 1.0:
        tau, F, L = torques(th, om)
        al = tau / I
        om += al * dt
        th += om * dt
        t += dt
        rows.append((t, math.degrees(th), om, L * 1e3, F, tau))
        if ANIMATE and GUI and (n % 4 == 0):
            pose(math.degrees(th))
            ball_pose(math.degrees(th))
            if n % 8 == 0:
                band_pose(math.degrees(th))
            pace(4 * dt, scale=ACCEL_SCALE)
        if released is None:
            if om > om_peak:
                om_peak, th_peak, t_peak = om, th, t
            peaked = (rel_mode == 0 and om_peak > 1.0 and om < 0.985 * om_peak)
            if rel_mode == 1:
                do_release = th >= theta_release
            else:
                do_release = (th >= theta_release or (F == 0.0 and t > 0.02)
                              or (peaked and th > math.radians(8)))
            if do_release:
                released = (t_peak, th_peak, om_peak) if (peaked and th < theta_release) else (t, th, om)
                break
        n += 1
finally:
    if released is None:
        restore_all()

if released is None:
    print("Снаряд не сорвался (нет достаточного момента).")
    latch_swing(0.0)
    _rubber_pack(True)
    raise SystemExit

t_r, th_r, om_r = released
Rsp = rot_x(th_r)(r_payl)
vel = om_r * App.Vector(0, -Rsp.z, Rsp.y)
speed = vel.Length
print("=== Отрыв снаряда ===")
print("t=%.3f с, угол рычага %.1f°, omega=%.1f рад/с" % (t_r, math.degrees(th_r), om_r))
print("Скорость снаряда v=%.2f м/с (верт %.2f, гориз %.2f)" % (speed, vel.z, -vel.y))

# ---------- баллистика ----------
A_front = math.pi * d_payl ** 2 / 4.0
Z_SURF = 0.0
Z_STOP = Z_SURF + d_payl / 2.0


def ballistic(drag=True):
    x, z, vx, vz = -Rsp.y, PPT.z + Rsp.z, -vel.y, vel.z
    y0 = z
    tz = [0.0]; xs = [x]; zs = [z]
    tt = 0.0
    while z > Z_STOP and tt < 30.0:
        xp, zp = x, z
        sp = math.hypot(vx, vz)
        ax = -0.5 * rho * Cd * A_front * sp * vx / m_payl if drag else 0.0
        az = -g - 0.5 * rho * Cd * A_front * sp * vz / m_payl if drag else -g
        vx += ax * dt * 10; vz += az * dt * 10
        x += vx * dt * 10; z += vz * dt * 10
        tt += dt * 10
        if z <= Z_STOP < zp:
            f = (zp - Z_STOP) / (zp - z)
            x = xp + (x - xp) * f
            tt -= dt * 10 * (1.0 - f)
            z = Z_STOP
        tz.append(tt); xs.append(x); zs.append(z)
    return tz, xs, zs, x, y0


td, xd, zd, rng_d, y0 = ballistic(True)
tv, xv, zv, rng_v, _ = ballistic(False)

print("=== Баллистика (высота отрыва %.2f м, угол траектории %.1f°) ===" % (
      y0, math.degrees(math.atan2(vel.z, math.hypot(vel.x, vel.y)))))
print("Дальность без воздуха: %.2f м, с воздухом: %.2f м (потери %.0f%%)" % (
      rng_v, rng_d, 100 * (1 - rng_d / rng_v) if rng_v else 0))
print("Макс. высота: %.2f м, время полёта: %.2f с" % (max(zd), td[-1]))

# ---------- дальномер ----------
LANDING_MARK_OFF = 16.0
_lm = doc.getObject("LandingMark")
for _rn in ("RulerStrip", "RulerScale"):
    _ro = doc.getObject(_rn)
    if _ro is not None and _ro.ViewObject is not None:
        _ro.ViewObject.Visibility = True
if _lm is not None:
    _y = -min(max(rng_d, 0.0) * 1e3 + LANDING_MARK_OFF, 1.66 * 1e3)
    _lm.Placement = App.Placement(App.Vector(0.0, _y, 0.0), App.Rotation())
    if _lm.ViewObject is not None:
        _lm.ViewObject.Visibility = True
    print("Метка приземления: шар на %.0f см, штырёк метки на %.0f см" % (
        min(rng_d, 1.66) * 100, -_y / 10.0))

# ---------- файлы ----------
try:
    with open(CSV_MAIN, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "theta_deg", "omega_rad_s", "L_band_mm", "F_band_N", "tau_Nm"])
        w.writerows([list(map(lambda x: round(x, 6), r)) for r in rows])
    with open(CSV_TRAJ, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "x_m", "z_m", "t_no_drag", "x_no_drag", "z_no_drag"])
        for i in range(len(td)):
            j = int(i * len(td) / max(1, len(tv))) if tv else 0
            j = min(j, len(tv) - 1)
            w.writerow([round(td[i], 5), round(xd[i], 4), round(zd[i], 4),
                        round(tv[j], 5), round(xv[j], 4), round(zv[j], 4)])
    print("CSV: %s, %s" % (CSV_MAIN, CSV_TRAJ))
except Exception as e:
    print("CSV записать не удалось: %s (на симуляцию не влияет)" % e)

# ---------- траектория в 3D (мировы координаты, контейнеров больше нет) ----------
import Part

P0 = (PPT + r_payl) * 1e3
Pm = (PPT + rot_x(th_r * 0.5)(r_payl)) * 1e3
P1 = (PPT + rot_x(th_r)(r_payl)) * 1e3
arc_edge = Part.Arc(P0, Pm, P1).toShape()

st = max(1, len(xd) // 120)
fpts = [App.Vector(0.0, -x * 1e3, z * 1e3) for x, z in zip(xd[::st], zd[::st])]
clean = []
for q in fpts:
    if not clean or (q - clean[-1]).Length > 0.3:
        clean.append(q)
if (clean[0] - P1).Length <= 0.3:
    clean[0] = P1
else:
    clean.insert(0, P1)
bs = Part.BSplineCurve(); bs.interpolate(clean)
tr = doc.getObject("Trajectory")
if not tr:
    tr = doc.addObject("Part::Feature", "Trajectory")
tr.Label = "Траектория снаряда"
tr.Shape = Part.Wire([arc_edge, bs.toShape()])
if tr.ViewObject is not None:
    tr.ViewObject.LineColor = (0.9, 0.1, 0.1)
    tr.ViewObject.LineWidth = 3.0
    if ANIMATE and GUI:
        tr.ViewObject.Visibility = False
    else:
        tr.ViewObject.Visibility = True
doc.recompute()

# ---------- анимация полёта шарика ----------
if ANIMATE and GUI and BALL is not None:
    pace(0.0, extra=PAUSE_RELEASE)
    step = max(1, len(xd) // 70)
    _dtp = (step * dt * 10) if len(xd) > 1 else 0.02
    _rot = App.Placement(BALL_BASE).Rotation
    for i in range(0, len(xd), step):
        BALL.Placement = App.Placement(App.Vector(0.0, -xd[i] * 1e3, zd[i] * 1e3), _rot)
        pace(_dtp, scale=PLAY_SCALE)
    BALL.Placement = App.Placement(App.Vector(0.0, -xd[-1] * 1e3, zd[-1] * 1e3), _rot)
    pace(0.0, extra=PAUSE_RELEASE)

# домой
restore_all()
if ANIMATE and GUI and tr is not None:
    tr.ViewObject.Visibility = True

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    ax1.plot([r[1] for r in rows], [r[2] for r in rows], label="omega(t)")
    ax1.plot([r[0] for r in rows], [r[4] for r in rows], label="F_band(t)", alpha=.7)
    ax1.set_xlabel("theta, deg / t, s"); ax1.legend(); ax1.grid(True)
    ax1.set_title("Разгон рычага")
    ax2.plot(xd, zd, label="с воздухом, %0.2f м" % rng_d)
    ax2.plot(xv, zv, "--", label="без воздуха, %0.2f м" % rng_v)
    ax2.set_xlabel("дальность, м"); ax2.set_ylabel("высота, м")
    ax2.legend(); ax2.grid(True); ax2.set_title("Траектория снаряда")
    fig.tight_layout()
    fig.savefig("/home/vovan/NSU/Mechanics/out/sim_plot.png", dpi=120)
    print("График: /home/vovan/NSU/Mechanics/out/sim_plot.png")
except Exception as e:
    print("matplotlib недоступен в FreeCAD (%s) — график построим отдельно" % e)
