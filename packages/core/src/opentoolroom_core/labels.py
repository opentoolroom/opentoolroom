# SPDX-License-Identifier: Apache-2.0
"""The names of title block fields in several languages, and what a value of each field can look like."""

import re

# Longer names come first
LABELS = {
    "revision": r"REV(?:ISION|IS[AÃ]O|ISI[OÓ]N|ISIONE)?\.?|INDEX|[EÉ]DITION|EDICI[OÓ]N",
    "number": r"(?:DWG|DRAWING|PART|DOCUMENT)\.?\s*(?:NO\.?|NUMBER|NR\.?)|(?:CISLO\s*/\s*)?NUMBER|FILE\s*NO\.?"
    r"|(?:DRG|DES|DIB)\.?\s*(?:NO|N)\.?\s*[°º]?\.?|N\.?\s*[°º]\.?\s*DE\s*DIBUJO|ZEICHNUNGS-?\s*(?:NR\.?|NUMMER)",
    "title": r"(?:NAZEV\s*/\s*)?TITLE|DRAWING\s*TITLE|PART(?:\s*NAME)?|NAME|T[IÍ]TULO|TITRE|TITOLO|BENENNUNG",
    "material": r"MATERIALE?|MATI[EÈ]RE|WERKSTOFF|МАТЕРИАЛ|MAT(?=\s*:)",
    "scale": r"(?:MERITKO\s*/\s*)?SCALE|ESCALA|SCALA|[EÉ]CHELLE|MA(?:ß|SS)STAB|МАСШТАБ",
    "date": r"(?:RELEASE\s*|DRAWING\s*)?DATE(?:\s*OF\s*ISSUE)?|LAST\s*EDITED|DATUM|FECHA|DATA"
    r"|DERNI[EÈ]RE\s*MISE\s*[AÀ]\s*JOUR",
    "weight": r"WEIGHT|MASS|PESO|POIDS|GEWICHT|МАССА",
    "other": r"ITEM|SUB-?\s*TITLE|SHEET(?:\s*SIZE)?|FORMAT|SIZE|DRAWN(?:\s*BY)?|DWN\.?"
    r"|CHECKED(?:\s*BY)?|CHK'?D|APPROVED(?:\s*BY)?|APPV'?D"
    r"|CREATED\s*BY|DESIGNED(?:\s*BY)?|DESCRIPTION|MODEL|DEPT\.?|DOC(?:UMENT|\.)?\s*(?:TYPE|STATUS)|TECHNICAL\s*REFERENCE"
    r"|CONTACT|PROGRAM(?:ME)?|COURSE|WEBSITE|E-?MAIL|QUANTITY|QTY\.?|MANUFACTURE"
    r"|FINISH|TOLERANCES?|PROJECTION|REVISION\s*HISTORY|FOLHA|HOJA|BLATT|FEUILLE|TAILLE|UNIT[EÉ]?S|PROJECT|PG\s*NO\.?"
    r"|SIGNATURE?|ASSINATURA|FIRMA|NOME|DISEÑO\s*DE|REVISADO\s*POR|APROBADO\s*POR|DESEN\.|VERIF\.|APROV\.|MANUF\."
    r"|QUALID\.?|ACABAMENTO|GEZEICHNET|GEPRÜFT|GENEHMIGT|ЛИСТ(?:ОВ)?|ДАТА|ПОДП\.|ЛИТ\.",
}
CHINESE = {  # Also used on Japanese sheets
    "revision": "版本 版次",
    "number": "图号 圖號 図番 図面番号 零件号 图纸号",
    "title": "名称 名稱 零件名称 品名 図名",
    "material": "材料 材质 材質",
    "scale": "比例 尺度",
    "date": "日期 日付",
    "weight": "重量 质量 質量",
    "other": "数量 機型 机型 设计 設計 审核 批准 标记 变更内容 阶段标记 页次"
    " 替代 标准化 工艺 校核 主管设计 签名 年月日 更改文件号 分区 处数",
}
# A second language may stand in front, as in KRESLIL / DRAWN
FRONT = r"(?:[^\W\d]+\s*/\s*)?"
LABEL = {name: re.compile(rf"{FRONT}(?:{words})\s*(?::\s*(.*))?", re.I) for name, words in LABELS.items()}
# The start of another field. Its text is never the value of the field beside it
STARTS = re.compile(rf"(?:{'|'.join(LABELS.values())})\b.*", re.I)
HALF = re.compile(r"[^\W\d]+\s*/")  # The first of two languages, with the second one on the next line
JOINED_NUMBER = re.compile(r"(?:DWG|DRAWING|PART)\.?\s*NO\.\s*(\S*\d\S*)", re.I)  # DWG NO.HL-01
ASIAN = r"\u3000-\u303f\u3040-\u30ff\u3400-\u9fff"
MAKER = re.compile(r"(?:DRAWN|CREATED|DESIGNED)(?:\s*BY)?:?|DWN:?|设\s*计|設\s*計", re.I)
COLUMN = re.compile(r"NAME|NOME", re.I)  # Often the head of a column with the names of people

DATE = re.compile(
    r"(?<![\d.])\d{1,4}([./-])\d{1,2}\1\d{1,4}(?:\s+BE\b)?(?![\d.])"
    r"|\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日|\b\d{1,2}(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\d{4}\b"
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+[^\W\d_]{3,}\.?\s+\d{4}\b|\b[^\W\d_]{3,}\s+\d{1,2},?\s+\d{4}\b",
    re.I,
)
SHEET_COUNT = re.compile(r"\d+\s*of\s*\d+", re.I)  # 1 of 1 is never the number of a drawing
RATIO = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?\s*:\s*\d+(?:[.,]\d+)?(?![\d.,]*:)")
NO_SCALE = re.compile(r"N\.?\s*T\.?\s*S\.?", re.I)
EMPTY = {"", "none", "n/a", "na", "?", "-", "--", "tbd", "x"}


def label_of(text: str) -> tuple[str, str] | None:
    """The title block field that a text names, and what stands behind the colon."""
    text = text.replace("\uff1a", ":").strip()
    if HALF.fullmatch(text):
        return "other", ""
    if joined := JOINED_NUMBER.fullmatch(text):
        return "number", joined[1]
    if re.search(rf"[{ASIAN}]", text):
        return _asian_label(text)
    # Some fonts leave gaps inside a word, as in DW G N O. Then only the whole text can be the label
    for form in (text, "".join(text.split())):
        for name, pattern in LABEL.items():
            if found := pattern.fullmatch(form):
                return (name, (found[1] or "").strip()) if form == text or not found[1] else None
    return None


def _asian_label(text: str) -> tuple[str, str] | None:
    """A Chinese or Japanese label, alone or with the English one, as in 比例 SCALE and 材料 / Material S235."""
    head, _, behind = text.partition(":")
    latin = " ".join(re.sub(rf"[{ASIAN}·/]+", " ", head).split())
    latin = re.sub(r"^k?g\s+", "", latin)
    if latin:
        for name, words in LABELS.items():
            pattern = rf"(?:{words})(?:\s+(.*))?"
            if found := re.fullmatch(pattern, latin, re.I):
                return name, behind.strip() or (found[1] or "").strip()
        return None
    first = re.split(r"[·/]", "".join(head.split()))[0]
    for name, words in CHINESE.items():
        if first in words.split():
            return name, behind.strip()
    return None


def starts_field(text: str) -> bool:
    """True for the start of another field, also when the font leaves gaps inside words, as in FIN ISH."""
    return bool(STARTS.fullmatch(text.strip()) or label_of(text))


def fitting(name: str, value: str) -> str:
    """The part of a text that can be the value of this field, or nothing.

    A wrong neighbour is worse than an empty field, so a date must look like one.
    """
    value = re.sub(r"^[\s:]+|(?:\s*[:-])+$", "", value.replace("\uff1a", ":"))
    if value.lower() in EMPTY:
        return ""
    if name == "date":
        return found[0] if (found := DATE.search(value)) else ""
    if name == "scale":
        found = RATIO.search(value) or NO_SCALE.fullmatch(value)
        return found[0] if found else ""
    if name == "number" and SHEET_COUNT.fullmatch(value):
        return ""
    if name == "weight" and not re.search(r"\d", value):
        return ""
    if name == "revision" and (len(value) > 12 or len(value.split()) > 2 or DATE.search(value)):
        return ""
    return value
