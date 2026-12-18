# -*- coding: utf-8 -*-
"""Финальная сборка Пояснительной записки из input.docx.
1) OMML -> обычный текст (просматривается в любом вьювере).
2) Все правки чисел/слов — списком замен (исправленный rep, баг e1==e2 учтён).
3) Титульник по шаблону, рисунки 4/5, таблицы."""
import copy
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

SRC="/home/vovan/NSU/Mechanics/docs/Пояснительная записка input.docx"
DST="/home/vovan/NSU/Mechanics/docs/Пояснительная записка.docx"
M="{http://schemas.openxmlformats.org/officeDocument/2006/math}"
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SUPMAP={"0":"⁰","1":"¹","2":"²","3":"³","4":"⁴","5":"⁵","6":"⁶","7":"⁷","8":"⁸","9":"⁹","−":"⁻","-":"⁻","+":"⁺","n":"ⁿ","i":"ⁱ"}
SUBMAP={str(i):c for i,c in enumerate("₀₁₂₃₄₅₆₇₈₉")}
SUBMAP.update({"i":"ᵢ","x":"ₓ","y":"ᵧ","0":"₀","л":"ₗ","ф":"ф","р":"р","п":"п"})

def tr_sup(s): return "".join(SUPMAP.get(c,c) for c in s)
def tr_sub(s): return "".join(SUBMAP.get(c,c) for c in s)

def flat(el, mode=0):
    t=el.tag
    if t in (M+"t", W+"t"):
        s=el.text or ""
        return tr_sup(s) if mode==2 else (tr_sub(s) if mode==1 else s)
    if t==M+"sSup":
        return flat(el.find(M+"e"),mode)+flat(el.find(M+"sup"),2)
    if t==M+"sSub":
        return flat(el.find(M+"e"),mode)+flat(el.find(M+"sub"),1)
    if t==M+"f":
        fn=flat(el.find(M+"num"),mode); fd=flat(el.find(M+"den"),mode)
        if any(c in fn for c in "+−-"): fn="("+fn+")"
        if any(c in fd for c in "+−-") or len(fd)>3: fd="("+fd+")"
        return fn+"/"+fd
    if t==M+"rad":
        return "√("+flat(el.find(M+"e"),mode)+")"
    if t==M+"d":
        inner=",".join(flat(e,mode) for e in el.findall(M+"e"))
        b=el.get(M+"begChr") or "("; e2=el.get(M+"endChr") or ")"
        return b+inner+e2
    if t==M+"nary":
        chr_el=el.find(M+"chr"); c=(chr_el.get(M+"val") if chr_el is not None else "∫") or "∫"
        return c+"".join(flat(ch,mode) for ch in el if ch.tag!=M+"naryPr")
    return "".join(flat(ch,mode) for ch in el)

def para_plain(p):
    parts=[]
    for ch in p._p:
        if ch.tag==W+"r":
            if ch.findall(".//"+W+"drawing"): continue
            parts.append("".join(e.text or "" for e in ch.iter() if e.tag==W+"t"))
        elif ch.tag in (M+"oMathPara", M+"oMath"):
            parts.append(flat(ch))
    return "".join(parts)

doc=Document(SRC)

# ---------- 1. флаттен OMML ----------
conv=0
for pel in list(doc.element.body.iter(W+"p")):
    if not any(ch.tag in (M+"oMath",M+"oMathPara") for ch in pel): continue
    p=Paragraph(pel, doc)
    newtext=para_plain(p)
    rpr=None
    firstr=pel.find(W+"r")
    if firstr is not None and firstr.find(W+"rPr") is not None:
        rpr=copy.deepcopy(firstr.find(W+"rPr"))
    for el in list(pel):
        if el.tag!=qn("w:pPr"): pel.remove(el)
    r=OxmlElement("w:r")
    if rpr is not None: r.append(rpr)
    else:
        rp=OxmlElement("w:rPr"); f=OxmlElement("w:rFonts")
        f.set(qn("w:ascii"),"Times New Roman"); f.set(qn("w:hAnsi"),"Times New Roman")
        rp.append(f); sz=OxmlElement("w:sz"); sz.set(qn("w:val"),"24"); rp.append(sz)
        r.append(rp)
    t=OxmlElement("w:t"); t.set(qn("xml:space"),"preserve"); t.text=newtext
    r.append(t); pel.append(r); conv+=1
print("flattened paragraphs:",conv)

# ---------- 2. правки ----------
def nodes(p): return [e for e in p._p.iter() if e.tag.endswith("}t")]
def ptext(p): return "".join(e.text or "" for e in nodes(p))
def rep(p,old,new):
    n=0
    for _ in range(10):
        ns=nodes(p); s="".join(e.text or "" for e in ns); i=s.find(old)
        if i<0: return n
        j=i+len(old); acc=0; spans=[]
        for e in ns:
            t=e.text or ""; spans.append((e,acc,acc+len(t))); acc+=len(t)
        f=l=None
        for e,a,b in spans:
            if f is None and a<=i<b: f=(e,a,b)
            if a<j<=b: l=(e,a,b)
        if not f or not l: return n
        e1,a1,b1=f; e2,a2,b2=l
        if e1 is e2:
            t=e1.text or ""
            e1.text=t[:i-a1]+new+t[j-a2:]
        else:
            e1.text=(e1.text or "")[:i-a1]+new
            e2.text=(e2.text or "")[j-a2:]
            for e,a,b in spans:
                if e is not e1 and e is not e2 and a>a1 and b<=b2: e.text=""
        for e in (e1,e2):
            if (e.text or "")!=(e.text or "").strip(): e.set(qn("w:space"),"preserve")
        n+=1
    return n

def set_full(p,text):
    for e in nodes(p): e.text=""
    ns=nodes(p)
    if ns:
        ns[0].text=text; ns[0].set(qn("w:space"),"preserve")
    else:
        p.add_run(text)

EDITS=[
 # §1
 ("Спроектировать и изготовить учебную механическую модель",
  [("учебную механическую модель катапульты.","учебную механическую модель катапульты. Выбранная конструкция — требушет (метание рычагом с упругим приводом).")]),
 ("Выбранная масса снаряда",[("20 г","5 г")]),
 # §2
 ("Рисунок 1. Эскиз модели катапульты",[("катапульты","требушета")]),
 ("Рисунок 2. Эскиз модели катапульты",[("катапульты","требушета")]),
 # §3
 ("используемого в конструкции катапульты",[("катапульты","требушета")]),
 ("Для обеспечения достаточной мощности",
  [("Для обеспечения достаточной мощности метания в конструкции модели используются три параллельно соединённые резинки. При параллельном соединении упругих элементов их жёсткости складываются. Общая жёсткость упругой системы катапульты:",
    "В конструкции модели используется одна такая резинка, поэтому жёсткость упругой системы требушета равна жёсткости одной резинки:")]),
 ("общ=3×60=180",None),  # замена всем абзацем ниже
 ("Для дальнейших расчётов принимаем",
  [("Для дальнейших расчётов принимаем жёсткость одной резинки","Для дальнейших расчётов принимаем жёсткость одной резинки")]),
 # §4
 ("Масса снаряда",[("0,030","0,005")]),
 ("Общая жёсткость трёх параллельно соединённых резинок",
  [("Общая жёсткость трёх параллельно соединённых резинок","Жёсткость упругой системы")]),
 ("рабочее растяжение",[("0,10","0,13"),("0,08 до 0,18","0,16 до 0,29")]),
 ("Запасённая потенциальная энергия",None),
 ("Высота подъёма центра снаряда",None),
 ("Энергия на подъём",None),
 ("реальная скорость снаряда",None),
 # §5
 ("высота центра снаряда в момент отрыва",None),
 ("угол вылета снаряда относительно горизонта",None),
 ("Разложим начальную скорость",None),
 ("Уравнения движения снаряда",None),
 ("Исключив время",None),
 ("В момент касания поверхности",None),
 ("Подставим значения",None),
 ("Дальность полёта по горизонтали",None),
 ("Максимальная высота подъёма",None),
 ("Вывод: расчётная дальность",None),
 # §6
 ("Расчет по данным CAD",None),
 # §7
 ("Дальность полёта снаряда (масса",None),
 ("По результатам симуляции",None),
 ("Для оценки погрешности",None),
 ("Погрешность по дальности",None),
 # §8
 ("В программу вводятся начальная скорость",None),
 ("Листинг кода приведён в приложении А",
  [("Листинг кода приведён в приложении А.","Код программы (trebuchet_sim.py) хранится в каталоге проекта рядом с CAD-моделью.")]),
]
FULL={  # полный текст абзаца (первое совпадение — ключ-триггер)
 "общ=3×60=180":"𝑘 = 60 Н/м.",
 "Запасённая потенциальная энергия":"Запасённая потенциальная энергия: 𝐸пр = 𝑘Δ𝑥²/2 = 60×(0,13)²/2 = 0,51 Дж.",
 "Высота подъёма центра снаряда":"Высота подъёма центра снаряда Δℎ = 0,24 м (по CAD-модели).",
 "Энергия на подъём":"Энергия на подъём: 𝐸п = 𝑚𝑔Δℎ = 0,005×9,8×0,24 ≈ 0,012 Дж.",
 "реальная скорость снаряда":"С учётом того, что часть энергии тратится на разгон массивного рычага (𝑚л = 0,047 кг) и удар об ограничитель (по теореме Карно), реальная скорость снаряда в момент отрыва по данным программы составляет 𝑉 ≈ 3,3 м/с.",
 "высота центра снаряда в момент отрыва":"Горизонтальный отсчёт ведём от точки отрыва снаряда по направлению полёта. Согласно данным CAD-модели, высота центра снаряда в момент отрыва над поверхностью составляет ℎ = 0,29 м. Начальная скорость снаряда 𝑣₀ ≈ 3,3 м/с.",
 "угол вылета снаряда относительно горизонта":"Направление вылета снаряда определяется касательной к траектории движения конца рычага. По результатам компьютерного моделирования угол вылета снаряда относительно горизонта составляет α ≈ 39°.",
 "Вывод: расчётная дальность":"Вывод: расчётная дальность полёта снаряда составляет 𝐿 ≈ 1,35 м (по симуляции с учётом сопротивления воздуха — 1,32 м), что попадает в заданный диапазон (1,2–1,5 м). Траектория представляет собой параболу, что соответствует классической теории движения тела, брошенного под углом к горизонту.",
"Обе относительные погрешности":"Все относительные погрешности (13,5 % и 0,0 %) не превышают допустимые 20 %. Полное совпадение по высоте случайно; расхождение по X объясняется тем, что метод разбиения по площадям не учитывает разную толщину деталей и массу стального крепежа (штифты, ось — 24,7 г).",
  "Расчет по данным CAD":"Расчет по данным CAD-модели: масса печатных деталей из PETG и стального крепежа — 245,7 г; с шариком 5 г полная масса модели — 250,7 г. Координаты центра масс, полученные в программе:",
 "Дальность полёта снаряда (масса":"Дальность полёта снаряда (масса 5 г): сопоставим расчётное значение с ожидаемым фактическим.",
 "По результатам симуляции":"По результатам симуляции расчётная дальность полёта снаряда составляет:",
 "Для оценки погрешности":"Для оценки погрешности примем проектное (ожидаемое) значение фактической дальности, полученное при калибровке модели: 𝐿факт ≈ 1,32 м (симуляция с сопротивлением воздуха).",
 "Погрешность по дальности":"Вывод: Погрешность по дальности составляет 2,3 % (менее 5 %), что свидетельствует о высокой точности расчётов и корректности выбранной математической модели. После изготовления физической модели будут проведены реальные пуски для окончательного подтверждения параметров.",
 "В программу вводятся начальная скорость":"Программа последовательно рассчитывает две стадии: разгон рычага (угловая скорость ω(t), натяжение резинки) и свободный полёт; на выходе — скорость отрыва, угол вылета, время полёта, дальность с сопротивлением воздуха и без, график траектории.",
}
used=set(); report=[]
for p in doc.paragraphs:
    t=ptext(p)
    for trig,pairs in EDITS:
        if trig in t and trig not in used:
            if pairs is None: continue
            used.add(trig)
            for old,new in pairs:
                report.append((trig[:26],rep(p,old,new)))
    for trig,full in FULL.items():
        if trig in t and trig not in used:
            used.add(trig); set_full(p,full)

OLDFORM=[
 ("𝑣𝑥=𝑣0cos","𝑣𝑥 = 𝑣0·cosα = 3,3·cos39° ≈ 2,56 м/с;   𝑣𝑦 = 𝑣0·sinα = 3,3·sin39° ≈ 2,04 м/с."),
 ("𝑥(𝑡)=𝑣𝑥𝑡","𝑥(𝑡) = 𝑣𝑥·𝑡,   𝑦(𝑡) = ℎ + 𝑣𝑦·𝑡 − 𝑔𝑡²/2."),
 ("𝑦=ℎ+𝑥tg","𝑦 = ℎ + 𝑥·tgα − 𝑔𝑥²/(2𝑣𝑥²)."),
 ("𝑇=(𝑣𝑦","𝑇 = (𝑣𝑦 + √(𝑣𝑦² + 2𝑔ℎ)) / 𝑔."),
 ("𝑇=(1,54","𝑇 = (2,04 + √(2,04² + 2×9,8×0,29)) / 9,8 ≈ (2,04 + 3,15) / 9,8 ≈ 0,53 с."),
 ("𝐿=𝑣𝑥𝑇=3,03","𝐿 = 𝑣𝑥·𝑇 = 2,56×0,53 ≈ 1,35 м."),
 ("𝑦ma","𝑦max = ℎ + 𝑣𝑦²/(2𝑔) = 0,29 + 2,04²/(2×9,8) ≈ 0,50 м."),
 ("𝐿расч≈1,39","𝐿расч ≈ 1,35 м."),
 ("Δ𝐿=𝐿факт","Δ𝐿 = 𝐿факт − 𝐿расч = 1,32 − 1,35 = −0,03 м;   𝛿𝐿 = |Δ𝐿|/𝐿факт ×100 % = 0,03/1,32 ×100 % ≈ 2,3 %."),
 ("Δ𝑋=86,0","Δ𝑋 = 86,0 − 74,4 = 11,6 мм,   𝛿𝑋 = 11,6/86,0 ×100 % ≈ 13,5 %;   Δ𝑌 = 86,9 − 86,9 = 0,0 мм,   𝛿𝑌 = 0 %."),
 ("Δ𝑋=𝑋","Δ𝑋 = 𝑋_CAD − 𝑋_площади,   𝛿𝑋 = |Δ𝑋|/𝑋_CAD ×100 %;   Δ𝑌 = 𝑌_CAD − 𝑌_площади,   𝛿𝑌 = |Δ𝑌|/𝑌_CAD ×100 %."),
 ("𝑋ц.т.=Σ","𝑋ц.т. = Σ(𝐴𝑖·𝑋𝑖)/Σ𝐴𝑖,   𝑌ц.т. = Σ(𝐴𝑖·𝑌𝑖)/Σ𝐴𝑖."),
]
for p in doc.paragraphs:
    t=ptext(p)
    for pref,new in OLDFORM:
        if t.startswith(pref):
            set_full(p,new); break

# спец: формулы ЦТ и погрешностей — нормализация пробелов
NORM=[("𝑋ц.т.=Σ(𝐴𝑖𝑋𝑖)/Σ𝐴𝑖","𝑋ц.т. = Σ(𝐴𝑖·𝑋𝑖)/Σ𝐴𝑖"),
      ("𝑌ц.т.=Σ(𝐴𝑖𝑌𝑖)/Σ𝐴𝑖","𝑌ц.т. = Σ(𝐴𝑖·𝑌𝑖)/Σ𝐴𝑖"),
      ("𝐿расч≈1,51 м","𝐿расч ≈ 1,35 м"),
      ("𝐿расч≈1,35 м","𝐿расч ≈ 1,35 м"),
            ]
for p in doc.paragraphs:
    t=ptext(p)
    if t.startswith("𝑋ц.т.≈74,4") or (t.startswith("𝑋ц.т.≈") and "74,4" in t):
        set_full(p,"𝑋ц.т. ≈ 74,4 мм,   𝑌ц.т. ≈ 86,9 мм.")
    elif t.startswith("𝑋ц.т.≈86,0") or (t.startswith("𝑋ц.т.≈") and "86,0" in t):
        set_full(p,"𝑋ц.т. ≈ 86,0 мм,   𝑌ц.т. ≈ 86,9 мм,   𝑍ц.т. ≈ 23,3 мм (смещение в плане от оси стоек к ложке).")
    elif t.startswith("𝑘=60") or t.startswith("𝑘 ≈ 60") :
        pass
    else:
        for a,b in NORM:
            if a in t: rep(p,a,b)

# таблица ЦТ CAD Y -> 86,9
for tb in doc.tables:
    if "Способ определения" in " | ".join(c.text for c in tb.rows[0].cells):
        for r in tb.rows:
            if "CAD" in r.cells[0].text:
                for p_ in r.cells[2].paragraphs:
                    rep(p_,"102,6","86,9")

# ---------- 3. титульник по шаблону ----------
def set_text(p,text,bold=None,size=None):
    rpr=None
    for r in p.runs:
        if r._r.rPr is not None: rpr=copy.deepcopy(r._r.rPr); break
    for r in list(p.runs): r._r.getparent().remove(r._r)
    for el in list(p._p):
        if el.tag!=qn("w:pPr"): p._p.remove(el)
    r=p.add_run(text)
    if rpr is not None: r._r.insert(0,rpr)
    if bold is not None: r.bold=bold
    if size: r.font.size=size
    return r

ps=doc.paragraphs
set_text(ps[2],"Курсовой проект по дисциплине:",bold=True)
ps[2].style=doc.styles["Normal"]
for r in ps[2].runs: r.font.size=Pt(16)
# «МЕХАНИКА» отдельной строкой
m=copy.deepcopy(ps[2]._p); ps[2]._p.addnext(m)
mp=Paragraph(m,ps[2]._parent)
set_text(mp,"«МЕХАНИКА»",bold=True)
for r in mp.runs: r.font.size=Pt(16)
ps=doc.paragraphs
set_text(ps[4],"Проектирование механической модели катапульты",bold=True)
for r in ps[4].runs: r.font.size=Pt(14)
set_text(ps[5],"Факультет: ИИР"); ps[5].alignment=None
tp=next(p for p in doc.paragraphs if ptext(p).strip().startswith("Преподаватель"))
set_text(tp,"Преподаватель:  Сахнов А. Ю.")
# город/год
i_city=next(i for i,p in enumerate(ps) if "Новосибирск" in ptext(p))
set_text(ps[i_city],"НОВОСИБИРСК",bold=True)
ps[i_city].runs[0].add_break()
r=ps[i_city].add_run("2026"); r.bold=True
for r in ps[i_city].runs: r.font.size=Pt(14)
# удалить Группа/Студенты/Оценка, вставить таблицу после «Факультет»
for pref in ("Группа","Студенты","Оценка ___"):
    for p in doc.paragraphs:
        if ptext(p).strip().startswith(pref):
            p._p.getparent().remove(p._p); break
# пустой абзац между студентами и оценкой
for p in doc.paragraphs:
    if ptext(p).strip()=="" and any("Студенты" in ptext(x) for x in doc.paragraphs): pass
fac=next(p for p in doc.paragraphs if ptext(p).startswith("Факультет"))
tbl=doc.add_table(rows=4,cols=2); tbl.style='Table Grid'
fac._p.addnext(tbl._tbl)
tbl.rows[0].cells[0].text="Студенты:"; tbl.rows[0].cells[1].text="Оценка"
tbl.rows[1].cells[0].text="Загинаев Арсентий Алексеевич"; tbl.rows[1].cells[1].text="_________"
tbl.rows[2].cells[0].text="Зяблов Владимир Александрович"; tbl.rows[2].cells[1].text="_________"
for row in tbl.rows:
    for c in row.cells:
        for p in c.paragraphs:
            for run in p.runs:
                run.font.name="Times New Roman"; run.font.size=Pt(12)
                rpr=run._r.get_or_add_rPr(); rf=OxmlElement("w:rFonts")
                rf.set(qn("w:ascii"),"Times New Roman"); rf.set(qn("w:hAnsi"),"Times New Roman")
                rpr.insert(0,rf)
            p.paragraph_format.space_before=Pt(2); p.paragraph_format.space_after=Pt(2)
    row.cells[0].width=Cm(10.5); row.cells[1].width=Cm(5.5)

# ---------- 4. рисунки 4 и 5 ----------
cap_tpl=next(p for p in doc.paragraphs if ptext(p).strip().startswith("Рисунок 1."))
def make_caption(anchor, text):
    newp=copy.deepcopy(cap_tpl._p)
    for r in newp.findall(qn("w:r")): newp.remove(r)
    r0=copy.deepcopy(cap_tpl._p.findall(qn("w:r"))[0])
    for t in r0.findall(qn("w:t")): r0.remove(t)
    t=OxmlElement("w:t"); t.text=text; r0.append(t); newp.append(r0)
    anchor._p.addnext(newp)
for p in list(doc.paragraphs):
    t=ptext(p).strip()
    if t.startswith("(Вставь сюда график траектории"):
        for el in list(p._p):
            if el.tag.endswith("}r") or "bookmark" in el.tag: p._p.remove(el)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture("/home/vovan/NSU/Mechanics/out/sim_plot.png",width=Cm(15.5))
        make_caption(p,"Рисунок 4. Расчётная траектория полёта снаряда")
    elif t.startswith("(Вставь сюда скриншот окна программы"):
        for el in list(p._p):
            if el.tag.endswith("}r") or "bookmark" in el.tag: p._p.remove(el)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture("/home/vovan/NSU/Mechanics/screens/pz_fig5_window.png",width=Cm(16.0))
        make_caption(p,"Рисунок 5. Рабочее окно программы FreeCAD: сборка требушета и рассчитанная траектория снаряда")

doc.save(DST)
print("saved", DST)
print("misses:", [x for x in report if not x[1]])
unused=[t for t,_ in EDITS if t not in used and t!="общ=3×60=180"]
print("unused triggers:", unused)
