# -*- coding: utf-8 -*-
"""Рестайлинг расчётов в курсовой под эталоны с лекции:
- photo_2026-12-10_12-10-47.jpg: рамка «Дано/Найти» | «Решение» + «Ответ:»;
- Пружина.jpg: раздел 3 — строка «без груза», пример подстановки, разброс."""
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Pt, Cm

F = "docs/Арсентий-Механика-курсовая-final.docx"
d = Document(F)
body = d.element.body


def rich(p):
    out = []
    for ch in p._p.iter():
        if ch.tag == qn('w:t'):
            out.append(ch.text or "")
        elif ch.tag == qn('m:oMath'):
            out.append("".join(n.text or "" for n in ch.iter(qn('m:t'))))
    return "".join(out).strip()


def find_p(pred):
    for p in d.paragraphs:
        if pred(p):
            return p
    raise RuntimeError("абзац не найден")


def TNR(run, size=12, bold=False):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.bold = bold
    rf = run._r.get_or_add_rPr().get_or_add_rFonts()
    rf.set(qn('w:eastAsia'), 'Times New Roman')


def make_frame(start_p, end_p, dano, najti, answer):
    """рамка 1x2: слева Дано/Найти в рамке, справа Решение; переносятся [start..end]"""
    tbl = d.add_table(rows=1, cols=2)
    tblPr = tbl._tbl.tblPr
    tbl._tbl.replace(tblPr, parse_xml(
        '<w:tblPr %s><w:tblW w:w="0" w:type="auto"/>' % nsdecls('w') +
        '<w:tblBorders>' + ''.join(
            '<w:%s w:val="none" w:sz="0" w:space="0"/>' % s
            for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
        + '</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr>'))
    tbl._tbl.replace(tbl._tbl.find(qn('w:tblGrid')), parse_xml(
        '<w:tblGrid %s><w:gridCol w:w="2950"/><w:gridCol w:w="6410"/></w:tblGrid>'
        % nsdecls('w')))
    l, r = tbl.rows[0].cells
    l.width = Cm(5.2); r.width = Cm(11.3)
    l._tc.tcPr.append(parse_xml(
        '<w:tcBorders %s>' % nsdecls('w') + ''.join(
            '<w:%s w:val="single" w:sz="8" w:space="0" w:color="auto"/>' % s
            for s in ('top', 'left', 'bottom', 'right')) + '</w:tcBorders>'))
    # левая ячейка
    p0 = l.paragraphs[0]
    p0.paragraph_format.space_after = Pt(2)
    TNR(p0.add_run("Дано:"), 12, True)
    for line in dano:
        p = l.add_paragraph(); p.paragraph_format.space_after = Pt(0)
        TNR(p.add_run(line), 12)
    pN = l.add_paragraph(); pN.paragraph_format.space_before = Pt(6)
    TNR(pN.add_run("Найти:"), 12, True)
    for line in najti:
        p = l.add_paragraph(); p.paragraph_format.space_after = Pt(0)
        TNR(p.add_run(line), 12)
    # правая ячейка
    rp0 = r.paragraphs[0]
    rp0._p.getparent().remove(rp0._p)
    TNR(r.add_paragraph().add_run("Решение:"), 12, True)
    start_p._p.addprevious(tbl._tbl)          # таблица встаёт на место начала диапазона
    moving, started = [], False
    for el in list(body):
        if el is start_p._p:
            started = True
        if started:
            moving.append(el)
        if el is end_p._p:
            break
    assert moving and moving[-1] is end_p._p, "конец диапазона не найден"
    for el in moving:
        r._tc.append(el)                      # lxml переносит узел из body в ячейку
    TNR(r.add_paragraph().add_run(answer), 14, True)
    return tbl


# ---- собираем ссылки ДО любого перемещения ----
anchors = {
    4: (find_p(lambda p: p.text.strip().startswith("Масса снаряда")),
        find_p(lambda p: rich(p).startswith("V≈3,5"))),
    5: (find_p(lambda p: p.text.strip().startswith("Горизонтальный отсчёт")),
        find_p(lambda p: p.text.strip().startswith("Вывод: расчётная дальность"))),
    6: (find_p(lambda p: p.text.strip().startswith("Для обеспечения устойчивости")),
        find_p(lambda p: rich(p).startswith("Xц.т.≈86,1"))),
    7: (find_p(lambda p: p.text.strip().startswith("Координаты центра тяжести:")),
        find_p(lambda p: p.text.strip().startswith("Вывод: Проект выполнен"))),
}

# ---- раздел 3 по образцу «Пружина.jpg» ----
t_exp = d.tables[1]                           # 0 — титульная, 1 — опыт с резинкой
row = t_exp.add_row()
for cell, txt in zip(row.cells, ["0", "0,08", "0", "0", "—"]):
    TNR(cell.paragraphs[0].add_run(txt), 12)
t_exp.rows[0]._tr.addnext(row._tr)            # «без груза» — сразу под шапкой

pr1 = find_p(lambda p: p.text.strip().startswith("Берём среднее арифметическое"))
p = d.add_paragraph()
TNR(p.add_run("Без груза удлинение равно нулю. Для груза массой 200 г получаем "
              "k₁ = (0,20·9,8)/0,030 ≈ 65,3 Н/м."), 12)
pr1._p.addprevious(p._p)

pr2 = find_p(lambda p: p.text.strip().startswith("Для дальнейших расчётов принимаем"))
p = d.add_paragraph()
TNR(p.add_run("При удлинениях 30–80 мм отдельные оценки жёсткости составляют от "
              "56,0 до 65,3 Н/м — разброс около 8 % подтверждает справедливость "
              "закона Гука в рабочем диапазоне."), 12)
pr2._p.addnext(p._p)

# ---- рамки расчётов 7, 6, 5, 4 (порядок не важен: ссылки собраны) ----
s, e = anchors[7]
make_frame(s, e,
           ["Xф=84 мм; Yф=94 мм (подвешивание)",
            "Xр=86,1 мм; Yр=90,8 мм (CAD)",
            "L₁=1,39 м; L₂=1,35 м; L₃=1,50 м",
            "Lрасч=1,36 м"],
           ["ΔX, δX — ?", "ΔY, δY — ?", "⟨L⟩, ΔL, δL — ?"],
           "Ответ: δX≈2,5 %, δY≈3,4 %, ⟨L⟩=1,41 м, δL≈3,5 % (<20 %).")

s, e = anchors[6]
make_frame(s, e,
           ["Sᵢ, Xᵢ, Yᵢ — табл. 2",
            "M=216 г (с шариком)",
            "Опора 173,6×136,2 мм"],
           ["Xц.т., Yц.т. — ?", "Устойчива ли модель?"],
           "Ответ: ЦТ (86,1; 90,8) мм — внутри площади опоры, модель устойчива.")

s, e = anchors[5]
make_frame(s, e,
           ["v₀=3,5 м/с", "α=39°", "h=0,29 м", "g=9,8 м/с²"],
           ["L — ?", "yₘₐₓ — ?"],
           "Ответ: L ≈ 1,36 м (диапазон 1,2–1,5 м); yₘₐₓ ≈ 0,53 м.")

s, e = anchors[4]
make_frame(s, e,
           ["m=0,006 кг", "k=300 Н/м (5 резинок)", "Δx=0,126 м",
            "Δh=0,24 м", "mₗ=0,043 кг", "g=9,8 м/с²"],
           ["Eпр — ?", "V — ?"],
           "Ответ: Eпр ≈ 2,38 Дж; V ≈ 3,5 м/с.")

d.save(F)
print("сохранено")

# ============================ проверка =====================================
d2 = Document(F)
frames = []
for tb in d2.tables:
    c0 = tb.rows[0].cells[0].text
    c1 = tb.rows[0].cells[1].text if len(tb.columns) > 1 else ""
    if c0.strip().startswith("Дано"):
        frames.append((c1.strip()[:25].replace("\n", " "), "Ответ:" in c1))
print("таблиц:", len(d2.tables), "| рамок Дано/Решение:", len(frames))
for f, ok in frames:
    print("   решение «%s...» | Ответ: %s" % (f, ok))
te = d2.tables[1]
print("опыт, строки 1-2:", [c.text for c in te.rows[1].cells])
txt = "\n".join(p.text for p in d2.paragraphs)
print("пример подстановки:", "Без груза удлинение равно нулю" in txt)
print("разброс оценок:", "от 56,0 до 65,3 Н/м" in txt)
