# -*- coding: utf-8 -*-
"""1) Каждая глава — с новой страницы.
2) Картинки и подписи «Рисунок…» из рамок расчётов — вынести за рамки."""
from docx import Document
from docx.oxml.ns import qn
import re

F = "docs/Арсентий-Механика-курсовая-final.docx"
d = Document(F)
DRA = ('.//' + qn('w:drawing'), './/' + qn('w:pict'), './/' + qn('w:object'))

# ---------- 2) картинки из расчётных рамок ----------
moved = 0
for tb in d.tables:
    if not tb.rows[0].cells[0].text.strip().startswith("Дано"):
        continue
    rcell = tb.rows[0].cells[1]._tc
    victims = []
    for pel in list(rcell.iter(qn('w:p'))):
        text = "".join(n.text or "" for n in pel.iter(qn('w:t')))
        if any(pel.findall(s) for s in DRA) or text.strip().startswith("Рисунок"):
            victims.append(pel)
    for pel in victims:
        tb._tbl.addprevious(pel)        # перенос узла из ячейки в body перед таблицей
        moved += 1
print("вынесено абзацев из рамок:", moved)

# ссылки на рисунки внутри решения (если всплывут текстовые «см. рисунок»)
cleared = 0
for tb in d.tables:
    if not tb.rows[0].cells[0].text.strip().startswith("Дано"):
        continue
    for tnode in tb.rows[0].cells[1]._tc.iter(qn('w:t')):
        t = tnode.text or ""
        new = re.sub(r'\s*\(?\s*(см\.?\s+рис(унок)?\.?\s*\d+|рис(унок)?\.?\s*\d+)\s*\)?\.?', '', t, flags=re.I)
        if new != t:
            tnode.text = new; cleared += 1
print("текстовых ссылок на рисунки убрано:", cleared)

# ---------- 1) новая страница для каждой главы ----------
n_pb = 0
for p in d.paragraphs:
    st = p.style.name
    t = p.text.strip()
    if st.startswith("Heading") and (re.match(r'^[1-9]\.\s', t) or t.startswith("Приложение")):
        p.paragraph_format.page_break_before = True
        n_pb += 1
print("глав с новой страницы:", n_pb)

d.save(F)

# ---------- проверка ----------
d2 = Document(F)
pb = [p.text.strip()[:40] for p in d2.paragraphs
      if p.paragraph_format.page_break_before and p.text.strip()]
print("page_break_before:", *pb, sep="\n   ")
for ti, tb in enumerate(d2.tables):
    if not tb.rows[0].cells[0].text.strip().startswith("Дано"):
        continue
    rcell = tb.rows[0].cells[1]._tc
    pics = sum(1 for pel in rcell.iter(qn('w:p')) if any(pel.findall(s) for s in DRA))
    caps = sum(1 for pel in rcell.iter(qn('w:p'))
               if "".join(n.text or "" for n in pel.iter(qn('w:t'))).strip().startswith("Рисунок"))
    print("рамка %d: картинок=%d подписей=%d" % (ti, pics, caps))
import zipfile
z = zipfile.ZipFile(F)
xml = z.read("word/document.xml").decode("utf8")
print("рисунков в документе всего:", xml.count("<w:drawing>"), "| zip ok:", z.testzip() is None)
