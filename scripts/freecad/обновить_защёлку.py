# -*- coding: utf-8 -*-
"""
Обновить защёлку (шептало) в сборке «Требушет1».

Запускавать из FreeCAD (меню Макрос) ПОСЛЕ того, как файл защёлки сохранён.
Что делает:
  1. берёт текущую форму Body из «защёлка-шептало1.FCStd»;
  2. копирует её в объект SearLatch документа «Требушет1» (геометрию ни там,
     ни там не правит — меняются только Shape и Placement копии);
  3. подбирает высоту так, чтобы между зубом и нижней полкой рычага остался
     зазор GAP мм, и сдвигает деталь по Y, пока не исчезнут пересечения
     с деталями сборки.

Менять параметры можно ниже.
"""

GAP        = 0.5     # зазор до рычага, мм
STEP_Y     = 2.0     # шаг поиска чистого положения по Y, мм
LATCH_FILE = "защёлка-шептало1.FCStd"   # ищется по окончанию пути — не зависит от имени документа
LATCH_OBJ  = "Body"
ASM_DOC    = "Требушет1"
TARGET     = "SearLatch"
ARM        = "StickFinal"
LEVER_ASM  = "LeverAsm"
ROT_Z      = -90.0
Y_CANDIDATES = [68.0, 70.0, 72.0, 74.0, 76.0, 78.0, 66.0]
IGNORE = {"SearLatch", "StickFinal", "LeverAsm", "Trajectory",
          "RubberBandL", "RubberBandR", "BallWood", "RingFinal",
          "Part__Feature003", "SearLatchLink"}

import FreeCAD as App

V, R = App.Vector, App.Rotation


def arm_global(asm):
    a = asm.getObject(ARM)
    s = a.Shape.copy()
    s.Placement = asm.getObject(LEVER_ASM).Placement.multiply(s.Placement)
    return s


def solids(asm):
    return [o for o in asm.Objects
            if o.isDerivedFrom("Part::Feature") and o.Name not in IGNORE
            and o.ViewObject and o.ViewObject.Visibility
            and hasattr(o, "Shape") and o.Shape.Volume > 50]


def place(body, y0, t):
    s = body.Shape.copy()
    s.Placement = App.Placement(V(0.0, y0, t), R(V(0, 0, 1), ROT_Z)).multiply(s.Placement)
    return s


def fit_height(body, arm, y0):
    lo, hi = 20.0, 130.0
    for _ in range(22):
        m = (lo + hi) / 2.0
        if place(body, y0, m).common(arm).Volume > 1e-9:
            hi = m
        else:
            lo = m
    return lo - GAP


def find_doc(name_or_file):
    """Найти открытый документ по точному имени, имени файла или окончанию пути."""
    for d in App.listDocuments().values():
        if d.Name == name_or_file:
            return d
    for d in App.listDocuments().values():
        if (d.FileName or "").replace("\\", "/").endswith(name_or_file):
            return d
    raise RuntimeError("Документ «%s» не открыт. Откройте его сначала." % name_or_file)


def main():
    latch = find_doc(LATCH_FILE)
    asm = find_doc(ASM_DOC)
    latch.recompute()
    body = latch.getObject(LATCH_OBJ)
    if body is None:
        raise RuntimeError("В документе защёлки нет объекта «%s»." % LATCH_OBJ)

    arm = arm_global(asm)
    parts = solids(asm)
    chosen = None
    for y0 in Y_CANDIDATES:
        t = fit_height(body, arm, y0)
        s = place(body, y0, t)
        if sum(s.common(p.Shape).Volume for p in parts) < 0.5:
            chosen = (y0, t, s)
            break
    if chosen is None:
        y0, t = Y_CANDIDATES[0], fit_height(body, arm, Y_CANDIDATES[0])
        chosen = (y0, t, place(body, y0, t))
        print("ВНИМАНИЕ: чистое положение не найдено, оставлено первое.")
    y0, t, s = chosen

    obj = asm.getObject(TARGET)
    if obj is None:
        obj = asm.addObject("Part::Feature", TARGET)
        obj.Label = "Защёлка (шептало)"
    obj.Shape = s
    asm.recompute()
    obj.ViewObject.Visibility = True

    print("Защёлка обновлена: объём %.2f мм3" % obj.Shape.Volume)
    print("положение Y=%.2f  Z=%.2f  зазор до рычага %.2f мм"
          % (y0, t, obj.Shape.distToShape(arm)[0]))


main()
