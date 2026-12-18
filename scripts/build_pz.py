# -*- coding: utf-8 -*-
"""Сборка «Пояснительная записка.docx» из черновика: правки чисел под
текущую модель (шар 5 г, 1 резинка k=60 Н/м) + вставка рисунков 4 и 5."""
import copy, sys
from docx import Document
from docx.shared import Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

SRC = "/home/vovan/NSU/Mechanics/docs/Пояснительная записка input.docx"
DST = "/home/vovan/NSU/Mechanics/docs/Пояснительная записка.docx"
IMG4 = "/home/vovan/NSU/Mechanics/out/sim_plot.png"
IMG5 = "/home/vovan/NSU/Mechanics/screens/pz_fig5_freecad.png"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

def text_nodes(p):
    out = []
    for el in p._p.iter():
        q = el.tag
        if q.endswith("}t"):  # w:t и m:t
            out.append(el)
    return out

def para_text(p):
    return "".join(el.text or "" for el in text_nodes(p))

def replace_in_para(p, old, new, count=None):
    """Замена old->new внутри абзаца, в т.ч. поперёк w:t/m:t узлов."""
    done = 0
    while True:
        nodes = text_nodes(p)
        s = "".join(el.text or "" for el in nodes)
        i = s.find(old)
        if i < 0:
            return done
        j = i + len(old)
        # границы узлов
        acc = 0; spans = []
        for el in nodes:
            t = el.text or ""
            spans.append((el, acc, acc + len(t)))
            acc += len(t)
        first = last = None
        for el, a, b in spans:
            if first is None and a <= i < b:
                first = (el, a, b)
            if a < j <= b:
                last = (el, a, b)
        if first is None or last is None:
            return done
        el1, a1, b1 = first; el2, a2, b2 = last
        prefix = (el1.text or "")[: i - a1]
        suffix = (el2.text or "")[j - a2 :]
        el1.text = prefix + new
        el2.text = suffix
        for el, a, b in spans:
            if a > a1 and b <= b2:
                el.text = ""
        # неразрывность: w:t с пробелами на концах
        for e in (el1, el2):
            t = e.text or ""
            if t != t.strip():
                e.set("{%s}space" % W, "preserve")
        done += 1
        if count and done >= count:
            return done

doc = Document(SRC)

# ---------- точечные правки: (признак абзаца, [(old,new),...]) ----------
EDITS = [
    # Раздел 1 — масса снаряда
    ("Выбранная масса снаряда", [("20 г", "5 г")]),
    # Раздел 3 — одна резинка
    ("При параллельном соединении", [
        ("Для обеспечения достаточной мощности метания в конструкции модели используются три параллельно соединённые резинки. При параллельном соединении упругих элементов их жёсткости складываются. Общая жёсткость упругой системы катапульты:",
         "В конструкции модели используется одна такая резинка, поэтому жёсткость упругой системы катапульты равна жёсткости одной резинки:"),
    ]),
    ("общ=3×60=180", [("общ=3×60=180", "=60")]),
    # Раздел 4
    ("Масса снаряда", [
        ("0,030", "0,005"),
        ("Общая жёсткость трёх параллельно соединённых резинок", "Жёсткость упругой системы"),
        ("180", "60"),
    ]),
    ("рабочее растяжение", [
        ("0,10", "0,13"),
        ("0,08 до 0,18", "0,16 до 0,29"),
    ]),
    ("Запасённая потенциальная энергия", [
        ("180×", "60×"),
        ("0,10", "0,13"),
        ("=0,9 Дж", "=0,51 Дж"),
    ]),
    ("Высота подъёма центра снаряда", [("0,32", "0,24")]),
    ("Энергия на подъём", [
        ("0,030", "0,005"),
        ("×0,32", "×0,24"),
        ("0,094", "0,012"),
    ]),
    ("реальная скорость снаряда", [
        ("3,4 м/с", "3,5 м/с"),
    ]),
    # Раздел 5
    ("высота центра снаряда в момент отрыва", [
        ("0,32", "0,29"),
        ("3,4 м/с", "3,5 м/с"),
    ]),
    ("угол вылета снаряда относительно горизонта", [("27", "38")]),
    ("4×cos27", [("4×cos27", "3,5×cos38≈2,74"), ("4×sin27", "3,5×sin38≈2,16")]),
    ("1,54", [
        ("1,54", "2,16"),
        ("0,32", "0,29"),
        ("2,93", "3,22"),
        ("0,46", "0,55"),
    ]),
    ("3,03", [
        ("3,03", "2,74"),
        ("0,46", "0,55"),
        ("1,39", "1,51"),
    ]),
    ("0,44", [
        ("=0,32", "=0,29"),
        ("1,54", "2,16"),
        ("0,44", "0,53"),
    ]),
    # Раздел 6
    ("Расчет по данным CAD", [("254,8", "245,7")]),
    ("102,6 мм", [("102,6", "86,9"), ("79,0", "23,3 — смещение в плане от оси стоек в сторону ложки")]),
    ("Центр масс расположен на плоскости симметрии", [
        ("(X = 86 мм)", "(X ≈ 86 мм от левого края основания)"),
    ]),
    # Раздел 7
    ("Дальность полёта снаряда (масса 30 г)", [("(масса 30 г)", "(масса 5 г)")]),
    ("1,39", [("1,39", "1,51")]),
    ("что попадает", [("что попадает", "(по симуляции с учётом сопротивления воздуха — 1,48 м), что попадает")]),
    ("Для оценки погрешности", [
        ("1,34", "1,48"),
        ("(среднее по трём виртуальным пускам: 1,30 м; 1,36 м; 1,36 м)",
         "по результатам симуляции с учётом сопротивления воздуха"),
    ]),
    ("34−1,51", [
        ("1,34", "1,48"),
        ("−0,05", "−0,03"),
        ("0,05", "0,03"),
        ("3,7", "2,0"),
    ]),
    ("Обе относительные погрешности (13,5% и 15,3%)", [
        ("(13,5% и 15,3%)", "(13,5 % и 0,0 %)"),
        ("Превышение порога в 5% объясняется тем, что метод разбиения по площадям не учитывает разную толщину деталей и массу стального крепежа, который составляет значительную часть массы модели.",
         "Совпадение по высоте (Y) случайно и точного смысла не несёт; расхождение по X (13,5 %) объясняется тем, что метод разбиения по площадям не учитывает разную толщину деталей и массу стального крепежа (штифты, ось — 24,7 г)."),
    ]),
    ("ΔY=102,6", [
        ("102,6−86,9=15,7", "86,9−86,9=0,0"),
        ("15,7", "0,0"),
        ("102,6", "86,9"),
        ("15,3", "0,0"),
    ]),
    ("Вывод:Все относительные погрешности", []),
    ("Погрешность по дальности составляет 3,7%", [
        ("3,7%", "2,0 %"),
    ]),
    # Раздел 8
    ("Листинг кода приведён в приложении А", [
        ("Листинг кода приведён в приложении А.",
         "Код программы (trebuchet_sim.py) хранится в каталоге проекта рядом с CAD-моделью."),
    ]),
    ("В программу вводятся начальная скорость", [
        ("В программу вводятся начальная скорость, угол вылета и высота отрыва. Программа вычисляет время полёта, дальность и строит график траектории.",
         "Программа интегрирует разгон рычага (ω(t), натяжение резинки), затем рассчитывает баллистику: время полёта, дальность с сопротивлением воздуха и без, и строит графики."),
    ]),
]

report = []
for trigger, pairs in EDITS:
    hits = [p for p in doc.paragraphs if trigger in para_text(p)]
    for p in hits:
        for old, new in pairs:
            if new is None:
                continue
            n = replace_in_para(p, old, new)
            report.append((trigger[:32], old[:34], n))
    if not hits:
        report.append((trigger[:32], "NO-PARAGRAPH", 0))

# ---------- таблицы: CAD-строка ЦТ ----------
for tb in doc.tables:
    head = " | ".join(c.text.strip() for c in tb.rows[0].cells)
    if "Способ определения" in head:
        for r in tb.rows:
            if "CAD" in r.cells[0].text:
                for cell, val in ((r.cells[1], "86,0"), (r.cells[2], "86,9")):
                    ps = cell.paragraphs
                    found = False
                    for p in ps:
                        nodes = text_nodes(p)
                        s = "".join(el.text or "" for el in nodes)
                        if "102,6" in s or "86" in s:
                            if "102,6" in s:
                                replace_in_para(p, "102,6", "86,9")
                                found = True
                    _ = found
    if "Элемент конструкции" in head:
        pass

# таблица ЦТ: ячейка Y CAD 102,6 -> 86,9 (по cells)
tb3 = [t for t in doc.tables if "Способ определения" in " | ".join(c.text for c in t.rows[0].cells)]
if tb3:
    tb = tb3[0]
    row = [r for r in tb.rows if "CAD" in r.cells[0].text][0]
    for cell, old, new in ((row.cells[1], "86,0", "86,0"), (row.cells[2], "102,6", "86,9")):
        for p in cell.paragraphs:
            replace_in_para(p, old, new)

# ---------- вставка рисунков 4 и 5 ----------
def make_caption_after(anchor_p, template_p, text):
    new_p = copy.deepcopy(template_p._p)
    # удалить все runs, кроме первого (стиль pPr сохраняем)
    for r in new_p.findall("{%s}r" % W):
        new_p.remove(r)
    r = copy.deepcopy(template_p._p.findall("{%s}r" % W)[0])
    for t in r.findall("{%s}t" % W):
        r.remove(t)
    from docx.oxml.ns import qn
    t = r.makeelement(qn("w:t"), {})
    t.text = text
    r.append(t)
    new_p.append(r)
    anchor_p._p.addnext(new_p)
    from docx.text.paragraph import Paragraph
    return Paragraph(new_p, anchor_p._parent)

caption_template = None
for p in doc.paragraphs:
    if p.text.strip().startswith("Рисунок 1."):
        caption_template = p
        break

for p in list(doc.paragraphs):
    t = para_text(p).strip()
    if t.startswith("(Вставь сюда график траектории"):
        # очистить runs, вставить картинку
        for el in list(p._p):
            if el.tag.endswith("}r") or el.tag.endswith("}bookmarkStart") or el.tag.endswith("}bookmarkEnd"):
                p._p.remove(el)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(IMG4, width=Cm(15.5))
        make_caption_after(p, caption_template, "Рисунок 4. Расчётная траектория полёта снаряда")
    elif t.startswith("(Вставь сюда скриншот окна программы"):
        for el in list(p._p):
            if el.tag.endswith("}r") or el.tag.endswith("}bookmarkStart") or el.tag.endswith("}bookmarkEnd"):
                p._p.remove(el)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(IMG5, width=Cm(14.5))
        make_caption_after(p, caption_template, "Рисунок 5. Рабочее окно программы (FreeCAD) с рассчитанной траекторией")

doc.save(DST)

print("=== ОТЧЁТ ЗАМЕН ===")
misses = 0
for trig, old, n in report:
    flag = "" if n else "  <<< НЕ НАЙДЕНО"
    if not n:
        misses += 1
    print(f"{trig:34} | {old:36} | {n}{flag}")
print("misses:", misses)
print("saved:", DST)
