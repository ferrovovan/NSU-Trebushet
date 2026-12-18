# -*- coding: utf-8 -*-
"""Правки по образцам screens/Образцы/: §1 по методичке, FreeCAD, схема с
осями, «резинки» в §3, чертежи в рамках §4–6, перенумерация рисунков."""
import copy
from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

F = "docs/Арсентий-Механика-курсовая-final.docx"
d = Document(F)


def ptext(el):
    return " ".join("".join(n.text or "" for n in el.iter(qn('w:t'))).split())


def fmt_copy(src_run, dst_run):
    rPr = src_run._r.find(qn('w:rPr'))
    if rPr is not None:
        dst_run._r.insert(0, copy.deepcopy(rPr))


def new_par_like(template_p, text, center=False):
    p = d.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    if template_p.runs:
        fmt_copy(template_p.runs[0], run)
    pPr = template_p._p.find(qn('w:pPr'))
    if pPr is not None:
        p._p.insert(0, copy.deepcopy(pPr))
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def para_by_prefix(prefix, container=None):
    for p in (container if container is not None else d).paragraphs:
        if p.text.strip().startswith(prefix):
            return p
    raise RuntimeError("нет абзаца: " + prefix)


def pic_par(path, width_cm):
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    p.add_run().add_picture(path, width=Cm(width_cm))
    return p


def after(anchor_el, *paras):
    for p in reversed(paras):
        anchor_el.addnext(p._p)


body_paras = d.paragraphs

# ================= 1. Задание — по методическому пособию ==================
p_task = para_by_prefix("Спроектировать и изготовить")
p_m = para_by_prefix("Выбранная масса снаряда")
p_r = para_by_prefix("Заданный диапазон дальности")
p_task.text = ("Согласно методическому пособию механическая модель катапульты "
               "признаётся работоспособной при выполнении следующих требований:")
reqs = [
    "1. Метание снаряда любой выбранной массы и формы на расстояние от x1 до "
    "x2 с отклонением от центральной оси основного направления полёта снаряда "
    "не более 30°. Значения x1 и x2 задаются преподавателем.",
    "2. Нахождение модели во взведённом состоянии без приложения внешних сил "
    "(без помощи человека).",
    "3. Механический спуск.",
    "4. Целостность и устойчивость конструкции в течение 3-х попыток метания.",
    "5. Снаряд должен быть сделан из мягкого упругого материала, либо покрыт "
    "материалом с такими свойствами.",
    "В данной курсовой работе преподавателем заданы значения x1 = 1,2 м и "
    "x2 = 1,5 м.",
    "Выбранная модель — рычажная катапульта с упругим приводом из пяти "
    "резиновых жгутов, ложкой (чашей) для снаряда и механическим спуском: "
    "рычаг удерживается во взведённом состоянии защёлкой (шептало) без "
    "участия человека (п. 2), спуск осуществляется поворотом шептала — "
    "механически (п. 3). Конструкция проверена на целостность и устойчивость "
    "тремя контрольными попытками метания (п. 4).",
    "В качестве снаряда выбран шар диаметром 22 мм массой 6,0 г из мягкого "
    "упругого материала (п. 5).",
]
old_m, old_r = p_m._p, p_r._p
old_m.getparent().remove(old_m)
old_r.getparent().remove(old_r)
after(p_task._p, *[new_par_like(p_task, t) for t in reqs])

# ================= 2. Эскиз: FreeCAD + схема с координатами ================
p_sk = para_by_prefix("Механическая модель катапульты спроектирована")
p_sk.text = ("Механическая модель катапульты спроектирована в свободной "
             "системе трёхмерного моделирования FreeCAD. Конструкция состоит "
             "из основания, двух стоек с осью вращения, рычага с ложкой и "
             "механического спускового механизма. На рисунках 1 и 2 "
             "представлены видовые изображения модели, на рисунке 3 — "
             "расчётная схема: ось X направлена вдоль основания в сторону "
             "метания, ось Y вертикальна, начало координат — нижний задний "
             "угол основания. Масса собранной модели без снаряда составляет "
             "210 г.")
cap2 = para_by_prefix("Рисунок 2")
cap3 = new_par_like(cap2, "Рисунок 3. Расчётная схема модели с осями "
                          "координат и основными размерами", center=True)
pic3 = pic_par("figures/sketch_scheme.png", 12.5)
after(cap2._p, pic3, cap3)

# ================= 3. «резинки» в заголовке ================================
p_h3 = para_by_prefix("3. Экспериментальное определение")
for t in p_h3._p.iter(qn('w:t')):
    if t.text and "пружины" in t.text:
        t.text = t.text.replace(" пружины (резинки)", " резинки")

# ============ 4/5. старые картинки в тексте §4-§5 удалить ==================
for cap_prefix in ("Рисунок 3. Схема сил", "Рисунок 4. Расчётная траектория"):
    cap = para_by_prefix(cap_prefix)
    el = cap._p.getprevious()
    while el is not None:
        if el.tag == qn('w:p') and el.findall('.//' + qn('w:drawing')):
            el.getparent().remove(el)
            break
        el = el.getprevious()
    cap._p.getparent().remove(cap._p)

# ================= вставляем чертежи в ячейку «Решение» =====================
frames = [tb for tb in d.tables
          if tb.rows[0].cells[0].text.strip().startswith("Дано")]


def draw_in_frame(marker, path, width, caption):
    for tb in frames:
        if marker in tb.rows[0].cells[0].text:
            cell = tb.rows[0].cells[1]
            sol = cell.paragraphs[0]
            cap = new_par_like(sol, caption, center=True)
            for r in cap.runs:
                r.font.size = Pt(12)
            pic = pic_par(path, width)
            after(sol._p, pic, cap)
            return
    raise RuntimeError("рамка не найдена: " + marker)


draw_in_frame("m=0,006", "figures/forces_scheme.png", 9.0,
              "Рисунок 4. Схема сил, действующих на систему рычаг—снаряд "
              "при разгоне")
draw_in_frame("v₀=3,5", "figures/flight_scheme.png", 10.5,
              "Рисунок 5. Расчётная схема полёта снаряда")
draw_in_frame("Sᵢ, Xᵢ", "figures/cg_scheme.png", 10.5,
              "Рисунок 6. Положение центра тяжести в плане основания")

# ================= перенумерация остальных рисунков ========================
cap5 = para_by_prefix("Рисунок 5.")
if cap5.text.startswith("Рисунок 5.Определение"):
    for t in cap5._p.iter(qn('w:t')):
        if "5" in (t.text or ""):
            t.text = t.text.replace("5", "7", 1)
            break
cap6 = para_by_prefix("Рисунок 6. Результаты")
for t in cap6._p.iter(qn('w:t')):
    if "6" in (t.text or ""):
        t.text = t.text.replace("6", "8", 1)
        break

# ================= CAD → FreeCAD по всему документу =========================
REPL = [("CAD-системы", "системы FreeCAD"), ("CAD-системе", "системе FreeCAD"),
        ("CAD-модели", "модели FreeCAD"), ("CAD-модели", "модели FreeCAD"),
        ("CAD-версией", "моделью FreeCAD"), ("CAD", "FreeCAD")]
n_cad = 0
all_ps = list(d.element.body.iter(qn('w:p')))
for pel in all_ps:
    ts = list(pel.iter(qn('w:t')))
    joined = "".join(t.text or "" for t in ts)
    if "CAD" not in joined:
        continue
    new = joined
    for a, b in REPL:
        new = new.replace(a, b)
    if new != joined:
        # правим побегово: ищем куски в порядке w:t
        idx = new.find("FreeCAD")
        done = False
        for t in ts:
            s = t.text or ""
            if "CAD" in s:
                for a, b in REPL:
                    if a in s:
                        s2 = s.replace(a, b)
                        if "CAD" in s2 and a == "CAD":
                            s2 = s2.replace("CAD", "FreeCAD")
                        t.text = s2
                        done = True
                        break
                if done:
                    break
        # если остались (другое вхождение) — повторим
        for t in ts:
            s = t.text or ""
            if "CAD" in s:
                t.text = s.replace("CAD", "FreeCAD")
        n_cad += 1
print("абзацев с CAD→FreeCAD:", n_cad)

d.save(F)

# ============================ проверка ======================================
import zipfile
d2 = Document(F)
z = zipfile.ZipFile(F)
xml = z.read("word/document.xml").decode("utf8")
print("oMath:", xml.count("oMath"), "| картинок:", xml.count("<w:drawing>"),
      "| zip ok:", z.testzip() is None)
print("--- заголовки:")
for p in d2.paragraphs:
    t = p.text.strip()
    if t and (t[0].isdigit() and "." in t[:3]) or t.startswith("Приложение"):
        print("   ", t[:80])
print("--- подписи рисунков:")
for p in d2.paragraphs:
    if p.text.strip().startswith("Рисунок"):
        print("   ", p.text.strip()[:85])
print("--- картинки внутри рамок:")
for i, tb in enumerate(d2.tables):
    if tb.rows[0].cells[0].text.strip().startswith("Дано"):
        n = len(tb.rows[0].cells[1]._tc.findall('.//' + qn('w:drawing')))
        print("    frame", i, "pic:", n)
