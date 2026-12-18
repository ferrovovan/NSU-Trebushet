# -*- coding: utf-8 -*-
"""
Инструменты для работы с требушетом (документ «Требушет»).
Запускать внутри FreeCAD (консоль Python или MCP execute_code):

    import importlib, trebuchet_tools  # если файл лежит в каталоге FreeCAD
или прямо так:
    exec(open("/home/vovan/NSU/Mechanics/scripts/freecad/treb_tools.py").read())

после чего доступны функции:
    T.coin_centers()            -> (A, R) мировые м: центры отверстий обеих монеток
    T.band_shape(th_deg, r=1.4) -> форма резинки (трубка по сплайну), локальные мм
    T.refresh(th_deg=None)      -> пересобрать объект «Резинка» (RubberBand) в модели
    T.collisions()              -> проверить пересечения резинки с деталями
    T.shot(view="Right", w=900, h=650, path="_shot.png")  -> скриншот в файл
    T.run_macro(animate=True)   -> прогнать trebuchet_sim.py как из Macros
    T.lev(th_deg) / T.home()    -> повернуть рычаг (для проверки позы) / домой

Резинка = трубка Ø2.8 вдоль сплайна между центром отверстия «монеты на рычаге»
(Круг для вдевания резинки, RingFinal) и центром отверстия «монеты на нижней
стяжке» (Крючок-монета под резинки, HookCoin). Это ровно те же две точки,
между которыми считает силу физика макроса (anchors A и R0).
"""
import math
import FreeCAD as App

DOC_NAME = "Требушет"
BAND_R = 1.4  # мм, радиус трубки резинки
BAND_COLOR = (0.18, 0.12, 0.12)

# мировые мм: центры отверстий монеток (совпадают с физическими anchors)
COIN_LEVER = App.Vector(0.0, -53.2, 199.1)     # RingFinal (ушко на конце рычага)
COIN_TIE   = App.Vector(0.0, -60.0, 52.0)      # HookCoin (на нижней стяжке)
PIVOT      = App.Vector(0.0, 0.0, 160.0)       # ось рычага, мировые мм


def doc():
    return App.getDocument(DOC_NAME)


def _to_local(v):
    """мировой мм -> локальный контейнера Shapes (он повёрнут Rot Z,-90)"""
    return App.Vector(-v.y, v.x, v.z)


def lever_rot(th_deg):
    a = math.radians(th_deg)
    c, s = math.cos(a), math.sin(a)
    def rot(p):
        dy, dz = p.y - PIVOT.y, p.z - PIVOT.z
        return App.Vector(p.x, PIVOT.y + c * dy - s * dz, PIVOT.z + s * dy + c * dz)
    return rot


def coin_centers():
    """(центр монеты на стяжке, центр монеты на рычаге при th=0), мировые м"""
    return COIN_TIE * 1e-3, COIN_LEVER * 1e-3


BAND_OFF = 2.5   # мм, разнос полосок от средней плоскости (круги 10 мм =>
                 # между осями полосок полширины круга)
BAND_COLORS = {+1: (0.80, 0.10, 0.10), -1: (0.10, 0.55, 0.15)}  # право/лево


def band_shape(th_deg=0.0, r=BAND_R, side=1):
    """Одна полоска резинки: трубка радиуса r по сплайну A->R(th), смещённая
    на side*BAND_OFF вдоль осей монеток (мир X = локал Y). Возвращает
    Part.Shape в ЛОКАЛЬНЫХ мм; при отказе сплайна — цилиндр+сферы."""
    import Part
    p1 = _to_local(COIN_TIE) + App.Vector(0.0, side * BAND_OFF, 0.0)
    p2 = _to_local(lever_rot(th_deg)(COIN_LEVER)) + App.Vector(0.0, side * BAND_OFF, 0.0)
    try:
        bs = Part.BSplineCurve()
        bs.interpolate([p1, p2])
        w = Part.Wire([bs.toShape()])
        ax = p2 - p1
        prof = Part.Wire([Part.Circle(p1, ax, r).toShape()])
        pipe = w.makePipeShell([prof], True, False)
        if not pipe.isNull() and pipe.isValid() and pipe.Volume > 0.8 * math.pi * r * r * ax.Length:
            return pipe
    except Exception:
        pass
    ax = p2 - p1
    cyl = Part.makeCylinder(r, ax.Length, p1, ax)
    return cyl.fuse([Part.makeSphere(r, p1), Part.makeSphere(r, p2)])


def refresh(th_deg=0.0):
    """создать/обновить две полоски резинки: RubberBandL (красная) и
    RubberBandR (зелёная); старый единый RubberBand удаляется"""
    d = doc()
    old = d.getObject("RubberBand")
    if old is not None:
        d.removeObject(old.Name)
    outs = []
    for side, name, lbl in ((-1, "RubberBandL", "Резинка (левая)"),
                            (+1, "RubberBandR", "Резинка (правая)")):
        o = d.getObject(name)
        if o is None:
            o = d.addObject("Part::Feature", name)
        o.Label = lbl
        o.Shape = band_shape(th_deg, side=side)
        o.ViewObject.ShapeColor = BAND_COLORS[side]
        o.ViewObject.Visibility = True
        try:
            d.getObject("Shapes").addObject(o)
        except Exception:
            pass
        outs.append(o)
    d.recompute()
    return outs


def collisions():
    """объёмы пересечения резинки с соседями (в текущей позе резинки)"""
    d = doc()
    bands = [d.getObject("RubberBandL"), d.getObject("RubberBandR")]
    if all(b is None for b in bands):
        return "нет объектов RubberBandL/R — сначала refresh()"
    res = []
    for name in ("HookCoin", "RingFinal", "StickFinal", "Part__Feature001",
                 "Part__Feature006", "TieBeamR", "TieBeamL"):
        o = d.getObject(name)
        if o is None or not hasattr(o, "Shape"):
            continue
        g = o.getParentGeoFeatureGroup()
        m = g.getGlobalPlacement().toMatrix() if g else App.Matrix()
        sh = o.Shape.copy()
        sh.transformShape(m)          # в мировые = в систему Shapes (он у нас в тождестве)
        for b in bands:
            if b is not None:
                v = sh.common(b.Shape).Volume
                if v > 0.001:
                    res.append((o.Label, b.Label, round(v, 2)))
    return res or "ЧИСТО"


def shot(view="Right", w=900, h=650, path="/home/vovan/NSU/Mechanics/out/_shot.png"):
    import FreeCADGui as Gui
    v = Gui.ActiveDocument.ActiveView
    getattr(v, "view" + view)()
    Gui.SendMsgToActiveView("ViewFit")
    v.saveImage(path, w, h, "White")
    return path


_BALL_BASE = {}

def lev(th_deg):
    """повернуть рычаг и шарик на th_deg вокруг оси (как pose()/ball_pose() в макросе)"""
    import FreeCADGui as Gui
    d = doc()
    lev_o = d.getObject("LeverAsm")
    base = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 0, 1), -90))
    q = App.Rotation(App.Vector(1, 0, 0), th_deg)
    dd = PIVOT - q.multVec(PIVOT)
    lev_o.Placement = App.Placement(dd, q).multiply(base)
    b = d.getObject("BallWood")
    if b is not None:
        if "base" not in _BALL_BASE:
            _BALL_BASE["base"] = App.Placement(b.Placement)
        g = b.getParentGeoFeatureGroup()
        gp = g.getGlobalPlacement() if g else App.Placement()
        W = gp.inverse().multiply(App.Placement(dd, q)).multiply(gp)
        b.Placement = W.multiply(_BALL_BASE["base"])
    d.recompute()
    Gui.updateGui()
    return True


def home():
    return lev(0.0)


def run_macro(animate=True):
    ns = {"__name__": "__main__", "ANIMATE": bool(animate)}
    exec(compile(open("/home/vovan/NSU/Mechanics/model/trebuchet_sim.py").read(),
                 "trebuchet_sim.py", "exec"), ns)
    return ns
