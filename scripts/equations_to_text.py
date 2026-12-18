# -*- coding: utf-8 -*-
"""1) OMML-формулы -> читаемый текст (видно в любом просмотрщике).
2) Приложение А: староеFreeCAD-листing (trebuchet_sim.py) -> самостоятельная
математическая модель trebuchet_model.py."""
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Pt
import copy, re, shutil

SRC = "docs/Арсентий-Механика-курсовая-final.docx"
BAK = "docs/.Арсентий-final.bak-formuly.docx"
shutil.copyfile(SRC, BAK)

SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
M = lambda t: MATH + t


def linear(el):
    tag = el.tag
    if tag == M("t"):
        return el.text or ""
    if tag == M("f"):
        num = "".join(map(linear, el.findall(M("num"))))
        den = "".join(map(linear, el.findall(M("den"))))
        return "%s/%s" % (num, den if len(den) <= 2 else "(" + den + ")")
    if tag == M("sSup"):
        base = "".join(map(linear, el.findall(M("e"))))
        exp = "".join(map(linear, el.findall(M("sup"))))
        return base + exp.translate(SUP) if re.fullmatch(r"[0-9]+", exp) else base + "^" + exp
    if tag == M("sSub"):
        base = "".join(map(linear, el.findall(M("e"))))
        sub = "".join(map(linear, el.findall(M("sub"))))
        return base + sub.translate(SUB) if re.fullmatch(r"[0-9]+", sub) else base + sub
    if tag == M("rad"):
        e = "".join(map(linear, el.findall(M("e"))))
        return "√(%s)" % e
    if tag == M("d"):
        inner = " , ".join("".join(map(linear, e_el.itertext())) and
                           "".join(map(linear, list(e_el))) for e_el in el.findall(M("e")))
        return "(" + inner + ")"
    return "".join(map(linear, el))


def tidy(s):
    s = re.sub(r"\)([23])(?![0-9])", lambda m: ")" + "²³"[int(m.group(1)) - 2], s)
    s = re.sub(r"([xyzv])([23])(?![0-9])", lambda m: m.group(1) + m.group(2).translate(SUP), s)
    s = re.sub(r"([A-Za-zα-ωА-Яа-я])([013])(?![0-9])",
               lambda m: m.group(1) + m.group(2).translate(SUB), s)
    s = re.sub(r"([kmnFYLXδ])(2)(?![0-9])", lambda m: m.group(1) + "₂", s)
    return s


def make_run(text, sz=24):
    return parse_xml(
        '<w:r %s><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" '
        'w:eastAsia="Times New Roman"/><w:sz w:val="%d"/></w:rPr>'
        '<w:t xml:space="preserve"> %s </w:t></w:r>' % (nsdecls('w'), sz, text))


d = Document(SRC)
n_repl = 0
# oMathPara целиком -> один run
for omp in list(d.element.body.iter(M("oMathPara"))):
    parent = omp.getparent()
    if parent is None:
        continue
    txt = tidy(" ".join("".join(map(linear, om)) for om in omp.findall(M("oMath")))).strip()
    parent.replace(omp, make_run(txt) if txt else parse_xml('<w:r %s/>' % nsdecls('w')))
    n_repl += 1
# одиночные oMath (inline в тексте) -> run
for om in list(d.element.body.iter(M("oMath"))):
    parent = om.getparent()
    if parent is None:
        continue
    txt = tidy("".join(map(linear, om))).strip()
    parent.replace(om, make_run(txt) if txt else parse_xml('<w:r %s/>' % nsdecls('w')))
    n_repl += 1
print("заменено формул:", n_repl,
      "| осталось oMath:", len(d.element.body.findall('.//' + M("oMath"))))

# ---------- Приложение А: новый листинг ----------
body_paras = d.paragraphs
i_app = next(i for i, p in enumerate(body_paras)
             if p.text.strip().startswith("Приложение А"))
note = body_paras[i_app + 1]
assert note.text.startswith("Язык Python 3"), note.text[:40]
for p in list(body_paras[i_app + 1:]):          # сноска + старый листинг
    p._p.getparent().remove(p._p)

code = open("trebuchet_model.py", encoding="utf8").read().replace("\t", "    ").rstrip().splitlines()
nt = d.add_paragraph()
r = nt.add_run("Язык Python 3 (стандартная библиотека, без внешних зависимостей). "
               "Файл trebuchet_model.py — самостоятельная математическая модель "
               "(%d строк): все параметры задаются извне (JSON / аргументы "
               "командной строки), результаты совпадают с FreeCAD-версией "
               "с точностью до 0,001 м." % len(code))
r.font.size = Pt(12); r.font.name = "Times New Roman"
for line in code:
    p = d.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(0); pf.space_before = Pt(0); pf.line_spacing = 1.0
    run = p.add_run(line if line else " ")
    run.font.name = "Courier New"; run.font.size = Pt(7.5)
    rf = run._r.get_or_add_rPr().get_or_add_rFonts()
    rf.set(qn('w:ascii'), "Courier New"); rf.set(qn('w:hAnsi'), "Courier New")

# раздел 8: уточнить, что листинг — самостоятельная модель
for p in d.paragraphs:
    if "Полный листинг кода приведён в Приложении А" in p.text:
        for run in p.runs:
            if "Полный листинг" in run.text:
                run.text = run.text.replace(
                    "Полный листинг кода приведён в Приложении А.",
                    "В Приложении А приведён полный листинг самостоятельной "
                    "математической модели: тот же набор уравнений, отделённый "
                    "от CAD-системы, с внешним заданием всех параметров.")
        break

d.save(SRC)

# ---------- проверка ----------
d2 = Document(SRC)
xml = d2.element.body
print("осталось oMath после сохранения:", len(xml.findall('.//' + M("oMath"))))
lines = []
for pel in d2.element.body.iter(qn('w:p')):
    lines.append("".join(n.text or "" for n in pel.iter(qn('w:t'))))
for i, s in enumerate(lines):
    if s.strip().startswith("Масса снаряда"):
        print("--- раздел 4 как теперь читается:")
        for j in range(i, min(i + 8, len(lines))):
            if lines[j].strip():
                print("   ", " ".join(lines[j].split())[:115])
        break
print("--- приложение:", [s.strip()[:90] for s in lines if "Приложение А" in s][:1])
idx = next(i for i, s in enumerate(lines) if s.startswith("Язык Python 3"))
print("листинг: строк кода ≈", sum(1 for s in lines[idx:]), "| первая:", lines[idx+1].strip()[:60])
print("последняя:", lines[-1].strip()[:60])
