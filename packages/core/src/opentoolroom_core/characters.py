# SPDX-License-Identifier: Apache-2.0
"""Every printed character with its place, angle and size."""

import ctypes
import math
from dataclasses import dataclass
from typing import Any

import pypdfium2.raw as raw

from .geometry import Box, Direction, Point, around

# CAD symbol fonts keep a plain letter in the file and draw a symbol for it.
SYMBOL_FONTS = {
    "AIGDT": {
        "P": "Ø", "n": "Ø", "B": "±", "D": "⏊", "E": "⏥", "H": "∥", "I": "⌭",
        "K": "⌯", "L": "⌖", "T": "◎", "V": "⌰", "`": "±", "x": "↧", "v": "⌴", "w": "⌵", "Y": "⌵",
    },
    "SolidEdgeISO1Symbols": {"O": "Ø"},
    "SolidEdgeANSI1Symbols": {"O": "Ø", "s": "⌵", "`": "↧", "c": "⌴", "n": "⏊", "i": "∥", "r": "⏥", "u": "±"},
    "SolidEdgeANSIGDTSymbols": {"‰": "℄"},
    "Symbol_A": {"Ç": "Ø"},  # KOMPAS
}  # fmt: skip
SAME = {"⌀": "Ø", "∅": "Ø", "ø": "Ø", "\x83": "°", "º": "°", "−": "-", "\xa0": " "}
NUMBER = r"(?:\d+(?:[.,]\d+)?|[.,]\d+)"  # Inch drawings print .438 without a zero in front
UNREAD = "\ufffd"  # Stands for a sign that was seen but not recognised
DESCENT, ASCENT = -0.22, 0.78  # Bottom and top of a line of text, as a share of its size


@dataclass(frozen=True, slots=True)
class Character:
    """One character. x and y are where its baseline starts."""

    text: str
    x: float
    y: float
    angle: float
    size: float
    width: float
    font: str = ""
    drawn: bool = False  # Recognised from lines, not from text

    @property
    def corners(self) -> list[Point]:
        way = Direction.of(self.angle)
        along, up = way.local((self.x, self.y))
        return [
            way.page((along + a, up + b * self.size)) for a in (0, self.width) for b in (DESCENT, ASCENT)
        ]  # fmt: skip

    @property
    def box(self) -> Box:
        return around(self.corners)


class PageView:
    """Turns positions in the file into positions on the page as a person sees it."""

    def __init__(self, page: Any) -> None:
        self.left, self.bottom, _, _ = page.get_bbox()
        self.width, self.height = page.get_size()
        self.turn = page.get_rotation()

    def point(self, x: float, y: float) -> Point:
        x, y = x - self.left, y - self.bottom
        if self.turn == 90:
            return y, x
        if self.turn == 180:
            return self.width - x, y
        if self.turn == 270:
            return self.width - y, self.height - x
        return x, self.height - y


def read_characters(page: Any, view: PageView) -> list[Character]:
    text = page.get_textpage()
    found = []
    name = ctypes.create_string_buffer(200)
    x, y, width = ctypes.c_double(), ctypes.c_double(), ctypes.c_float()
    matrix = raw.FS_MATRIX()
    for i in range(text.count_chars()):
        if raw.FPDFText_IsGenerated(text, i):
            continue  # A space or line end that pdfium added by itself
        raw.FPDFText_GetFontInfo(text, i, name, 200, ctypes.c_int())
        font = name.value.decode("utf-8", "replace").split("+")[-1]
        code = raw.FPDFText_GetUnicode(text, i)
        raw.FPDFText_GetCharOrigin(text, i, x, y)
        raw.FPDFText_GetMatrix(text, i, matrix)
        printed = raw.FPDFText_GetFontSize(text, i)
        size = printed * math.hypot(matrix.c, matrix.d)
        if size <= 0:
            continue
        item = raw.FPDFText_GetTextObject(text, i)
        width.value = 0
        if item:
            raw.FPDFFont_GetGlyphWidth(raw.FPDFTextObj_GetFont(item), code, printed, width)
        angle = (round(math.degrees(math.atan2(-matrix.b, matrix.a)), 1) + view.turn) % 360
        along = width.value * math.hypot(matrix.a, matrix.b)
        sign = _meaning(_letter(code, font), font)
        found.append(Character(sign, *view.point(x.value, y.value), angle, size, along or size / 2, font))
    return found


def _letter(code: int, font: str) -> str:
    """The letter behind a code. KOMPAS writes the UTF-8 bytes of Russian letters into its GOST fonts as one number."""
    if code >= 0x80 and font.startswith("GOST"):
        try:
            letter = code.to_bytes((code.bit_length() + 7) // 8, "big").decode("utf-8")
            if len(letter) == 1:
                return letter
        except UnicodeDecodeError:
            pass
    return chr(code) if code < 0x110000 else UNREAD  # Damaged fonts give codes past the last one


def _meaning(char: str, font: str) -> str:
    if font in SYMBOL_FONTS and char.strip():
        if "\uf020" <= char <= "\uf07e":  # Some files keep the same letters moved up by F000
            char = chr(ord(char) - 0xF000)
        return SYMBOL_FONTS[font].get(char, char if char.isdigit() or char in ".,+-()" else UNREAD)
    if char in SAME:
        return SAME[char]
    if ("symbol" in font.lower() or font.startswith("Wingdings")) and char.isascii() and char.isalpha():
        return UNREAD  # The letter in the file is not the sign on the page
    if ord(char) < 32 or "\x7f" <= char <= "\x9f" or "\ue000" <= char <= "\uf8ff" or char in "\ufffe\uffff":
        return UNREAD  # A code without a meaning outside this one file
    return char
