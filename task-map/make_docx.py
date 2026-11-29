"""Build a printable DOCX answer sheet with the completed map."""

import os

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

MAP = "result/karta-kuka-zapolnennaya.png"
OUT = "result/karta-kuka-otvet.docx"

CONTINENTS = "Евразия (Европа и Азия), Африка, Северная Америка, Южная Америка, Австралия, Антарктида"
OCEANS = ("Тихий, Атлантический, Индийский, Северный Ледовитый "
          "(на карте также показан Южный океан у берегов Антарктиды)")
MAIN_CITIES = [
    ("Лондон", "Великобритания, на реке Темзе"),
    ("Париж", "Франция, на реке Сене"),
    ("Москва", "Россия, на реке Москве"),
    ("Пекин", "Китай"),
    ("Эдо (Токио)", "Япония, на берегу Тихого океана"),
    ("Дели", "Индия"),
    ("Каир", "Египет, в дельте Нила"),
    ("Рио-де-Жанейро", "Бразилия, на берегу Атлантического океана"),
]
EXTRA_CITIES = [
    ("Нью-Йорк", "США"), ("Сан-Франциско", "США"), ("Кито", "Эквадор"),
    ("Лима", "Перу"), ("Кейптаун", "ЮАР"), ("Стамбул", "Турция"),
    ("Мумбаи", "Индия"), ("Гонконг", "Китай"), ("Джакарта", "Индонезия"),
    ("Сидней", "Австралия"), ("Гонолулу", "США, Гавайские острова"),
]

doc = Document()
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)

h = doc.add_heading("Контурная карта: «Вокруг света во времена капитана Кука»", level=1)
h.alignment = WD_ALIGN_PARAGRAPH.CENTER

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(MAP, width=Cm(25))

doc.add_page_break()
doc.add_heading("Задание 1. Материки и океаны", level=2)
doc.add_paragraph("Материки: " + CONTINENTS + ".")
doc.add_paragraph("Океаны: " + OCEANS + ".")

doc.add_heading("Задание 2. Города-точки", level=2)
doc.add_paragraph("Города, указанные в задании (отмечены на карте красным):")
for name, note in MAIN_CITIES:
    doc.add_paragraph(f"{name} — {note}", style="List Bullet")

doc.add_paragraph("Дополнительно подписаны другие города-точки карты:")
for name, note in EXTRA_CITIES:
    doc.add_paragraph(f"{name} — {note}", style="List Bullet")

doc.add_heading("Пояснения", level=2)
doc.add_paragraph(
    "Подписи нанесены прямо на контурную карту: материки — тёмно-красным, "
    "океаны — синим, города — красными точками с подписями. "
    "Названия городов даны в том виде, в каком они приводятся в задании "
    "(для Токио указано историческое название эпохи Кука — Эдо).")

os.makedirs("result", exist_ok=True)
doc.save(OUT)
print("saved", OUT, os.path.getsize(OUT), "bytes")
