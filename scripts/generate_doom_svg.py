#!/usr/bin/env python3
"""
LANG-DOOM v5 — Curta animado fluido (~30s) em SVG puro (zero JS) inspirado
no Doom E1M1 (1993), com mapa FIXO detalhado (sem RNG):

  1. Porta blindada inicial abrindo verticalmente estilo Doom
  2. Tour rápido e fluido pelas 6 áreas temáticas do E1M1 encontrando as 6
     principais linguagens reais no mapa 3D (Z-buffer), com pausa legível +
     etiqueta retro, disparo da escopeta Doom, muzzle flash, pump-action com
     ejeção de cartucho e cara de maníaco estilo Doomguy no gato de capacete!
  3. Entrada na cabine do elevador de saída (EXIT) com porta fechando
  4. Tela clássica de finalização de fase (E1M1 FINISHED — KILLS 100%,
     linguagens e percentuais reais, TIME sincronizado com a duração real)

100% conectado a assets/.languages.sig (sem dependências externas no CI).
"""

from __future__ import annotations

import base64
import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cat_sprites import CAT_FIRE, CAT_IDLE, CAT_LEFT, CAT_RIGHT

EXCLUDED_LANGUAGES = {
    "PowerShell", "Shell", "Batchfile", "Makefile", "CMake",
    "Dockerfile", "Mako", "PLpgSQL", "TSQL", "Procfile", "TeX",
}

LANGUAGE_COLORS: Dict[str, str] = {
    "Dart": "#0175C2",
    "Java": "#E76F00",
    "C#": "#9B4F96",
    "Python": "#3776AB",
    "TypeScript": "#3178C6",
    "JavaScript": "#F0DB4F",
    "HTML": "#E34F26",
    "CSS": "#2965F1",
    "C++": "#00599C",
    "Kotlin": "#7F52FF",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "PHP": "#777BB4",
}

SHORT_CODES: Dict[str, str] = {
    "Dart": "DART", "Java": "JAVA", "C#": "C#", "Python": "PY",
    "TypeScript": "TS", "JavaScript": "JS", "HTML": "HTML", "CSS": "CSS",
    "C++": "CPP", "Kotlin": "KT", "Go": "GO", "Rust": "RS", "PHP": "PHP",
}


# ---------------------------------------------------------------------------
# Encoders PNG puros (RGB / RGBA compactos)
# ---------------------------------------------------------------------------
def _chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def encode_png_rgb(w: int, h: int, pixels: bytearray) -> str:
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def encode_png_rgba(w: int, h: int, pixels: bytearray) -> str:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def set_rgba(buf: bytearray, w: int, h: int, x: int, y: int, r: float, g: float, b: float, a: float = 255) -> None:
    if 0 <= x < w and 0 <= y < h:
        i = (y * w + x) * 4
        buf[i] = max(0, min(255, int(r)))
        buf[i + 1] = max(0, min(255, int(g)))
        buf[i + 2] = max(0, min(255, int(b)))
        buf[i + 3] = max(0, min(255, int(a)))


def hash2(x: int, y: int, seed: int = 0) -> int:
    n = (x * 374761393 + y * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFF


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def hex_rgb(hx: str) -> Tuple[int, int, int]:
    hx = hx.lstrip("#")
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


# ---------------------------------------------------------------------------
# Fonte bitmap 5x7
# ---------------------------------------------------------------------------
FONT_5X7: Dict[str, List[str]] = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "%": ["11001", "11010", "00100", "00100", "01011", "10011", "00000"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(buf, w, h, text, x, y, scale, c_top, c_bot, shadow=(20, 12, 12)) -> None:
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            set_rgba(buf, w, h, cx + rx * scale + sx + 1, y + ry * scale + sy + 1, *shadow)
        for ry, row in enumerate(glyph):
            t = ry / 6.0
            cr = int(c_top[0] * (1 - t) + c_bot[0] * t)
            cg = int(c_top[1] * (1 - t) + c_bot[1] * t)
            cb = int(c_top[2] * (1 - t) + c_bot[2] * t)
            for rx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            set_rgba(buf, w, h, cx + rx * scale + sx, y + ry * scale + sy, cr, cg, cb)
        cx += 6 * scale


def bevel_box(buf, w, h, x0, y0, x1, y1, inset=False) -> None:
    tl = (36, 36, 38) if inset else (170, 170, 172)
    br = (165, 165, 168) if inset else (42, 42, 44)
    for x in range(x0, x1 + 1):
        set_rgba(buf, w, h, x, y0, *tl)
        set_rgba(buf, w, h, x, y1, *br)
    for y in range(y0, y1 + 1):
        set_rgba(buf, w, h, x0, y, *tl)
        set_rgba(buf, w, h, x1, y, *br)


# ---------------------------------------------------------------------------
# Sprites pixel-art 20x20 das linguagens (bem nítidos no espaço 3D!)
# ---------------------------------------------------------------------------
MINI_GLYPHS: Dict[str, List[str]] = {
    "C": ["0111", "1000", "1000", "1000", "0111"],
    "#": ["0101", "1111", "0101", "1111", "0101"],
    "T": ["1111", "0100", "0100", "0100", "0100"],
    "S": ["0111", "1000", "0110", "0001", "1110"],
    "J": ["0011", "0001", "0001", "1001", "0110"],
    "H": ["1001", "1001", "1111", "1001", "1001"],
    "P": ["1110", "1001", "1110", "1000", "1000"],
    "D": ["1110", "1001", "1001", "1001", "1110"],
}


def make_lang_sprite(lang: str) -> List[List[Optional[Tuple[int, int, int]]]]:
    S = 20
    spr: List[List[Optional[Tuple[int, int, int]]]] = [[None] * S for _ in range(S)]
    bg = hex_rgb(LANGUAGE_COLORS.get(lang, "#EF4444"))
    border = (min(255, bg[0] + 70), min(255, bg[1] + 70), min(255, bg[2] + 70))

    def fill(x0, y0, x1, y1, col):
        for y in range(max(0, y0), min(S, y1)):
            for x in range(max(0, x0), min(S, x1)):
                spr[y][x] = col

    def glyph(ch, ox, oy, col):
        g = MINI_GLYPHS.get(ch)
        if not g:
            return
        for ry, row in enumerate(g):
            for rx, b in enumerate(row):
                if b == "1":
                    fill(ox + rx, oy + ry, ox + rx + 1, oy + ry + 1, col)

    fill(1, 0, 19, 20, border)
    fill(0, 1, 20, 19, border)
    if lang == "Dart":
        fill(1, 1, 19, 19, (1, 36, 61))
        for y in range(3, 17):
            for x in range(3, 17):
                if (x + y >= 13) and (x - y <= 6) and (y - x <= 6):
                    spr[y][x] = (64, 196, 255) if (x + y <= 19 and y <= 10) else (1, 117, 194)
    elif lang == "Java":
        fill(1, 1, 19, 19, (250, 240, 224))
        fill(5, 10, 13, 16, (231, 111, 0))
        fill(6, 16, 12, 17, (186, 80, 0))
        spr[11][13] = spr[12][14] = spr[13][14] = spr[14][13] = (231, 111, 0)
        for vx, vy in [(7, 8), (6, 7), (7, 6), (6, 5), (11, 8), (10, 7), (11, 6), (10, 5)]:
            spr[vy][vx] = (37, 99, 235)
    elif lang == "C#":
        fill(1, 1, 19, 19, (104, 33, 122))
        glyph("C", 4, 7, (255, 255, 255))
        glyph("#", 11, 7, (240, 220, 255))
    elif lang == "Python":
        fill(1, 1, 19, 19, (18, 24, 38))
        fill(6, 3, 14, 7, (55, 118, 171))
        fill(3, 6, 11, 10, (55, 118, 171))
        spr[4][8] = (255, 255, 255)
        fill(6, 13, 14, 17, (255, 212, 59))
        fill(9, 10, 17, 14, (255, 212, 59))
        spr[15][11] = (18, 24, 38)
    elif lang == "TypeScript":
        fill(1, 1, 19, 19, (49, 120, 198))
        glyph("T", 6, 11, (255, 255, 255))
        glyph("S", 12, 11, (255, 255, 255))
    elif lang == "JavaScript":
        fill(1, 1, 19, 19, (240, 219, 79))
        glyph("J", 7, 11, (24, 24, 27))
        glyph("S", 13, 11, (24, 24, 27))
    elif lang == "HTML":
        fill(1, 1, 19, 19, (227, 79, 38))
        glyph("H", 8, 7, (255, 255, 255))
    elif lang == "CSS":
        fill(1, 1, 19, 19, (41, 101, 241))
        glyph("C", 8, 7, (255, 255, 255))
    else:
        fill(1, 1, 19, 19, bg)
        glyph(lang[0].upper(), 8, 7, (255, 255, 255))
    return spr


# ---------------------------------------------------------------------------
# Texturas de parede 32x32 detalhadas
# ---------------------------------------------------------------------------
TEX_SIZE = 32


def build_textures() -> Dict[int, List[Tuple[int, int, int]]]:
    tex: Dict[int, List[Tuple[int, int, int]]] = {}
    for tid in (1, 2, 3, 4, 5, 6, 7):
        arr: List[Tuple[int, int, int]] = []
        for y in range(TEX_SIZE):
            for x in range(TEX_SIZE):
                n = (hash2(x, y, tid * 31) - 128) * 0.14
                if tid == 1:
                    # Hangar cinza-aço detalhado + rodapé marrom
                    seam = x in (0, 15, 31) or y in (0, 6, 25, 31)
                    if y >= 26:
                        r, g, b = 88 + n, 72 + n, 58 + n
                    elif seam:
                        r, g, b = 50 + n, 54 + n, 58 + n
                    else:
                        riv = -20 if (x in (2, 13, 17, 29) and y in (8, 23)) else 0
                        r, g, b = 124 + n + riv, 128 + n + riv, 134 + n + riv
                elif tid == 2:
                    # Console de computadores (LEDs verdes, azuis e vermelhos)
                    if x in (0, 31) or y in (0, 31):
                        r, g, b = 32, 34, 38
                    elif 4 <= y <= 7 and x % 3 != 0 and 3 <= x <= 21:
                        r, g, b = (34, 214, 98) if hash2(x, y, 9) > 85 else (18, 60, 34)
                    elif 11 <= y <= 17 and 3 <= x <= 15:
                        r, g, b = (56, 136, 248) if (x + y) % 2 == 0 else (26, 56, 132)
                    elif 11 <= y <= 17 and 18 <= x <= 28:
                        r, g, b = (212, 222, 212) if y % 2 == 0 else (74, 86, 80)
                    elif 21 <= y <= 24 and 4 <= x <= 26:
                        r, g, b = (232, 58, 48) if hash2(x, y, 17) > 125 else (86, 22, 20)
                    else:
                        r, g, b = 60 + n, 62 + n, 66 + n
                elif tid == 3:
                    # Tijolo marrom-cinza com musgo verde
                    row = y // 8
                    off = 8 if row % 2 else 0
                    bx = (x + off) % 16
                    by = y % 8
                    if bx == 0 or by == 0:
                        r, g, b = 34 + n * 0.4, 36 + n * 0.4, 30 + n * 0.4
                    elif hash2(x // 2, y // 2, 99) > 172 and y > 10:
                        r, g, b = 56 + n, 90 + n, 44 + n
                    else:
                        r, g, b = 124 + n, 110 + n, 94 + n
                elif tid == 4:
                    # Janelão do Hangar com montanhas e céu
                    if y < 5 or y > 26 or x < 3 or x > 28 or x in (15, 16):
                        r, g, b = 82 + n, 84 + n, 90 + n
                        if y in (5, 26) or x in (3, 28):
                            r, g, b = 44, 46, 52
                    else:
                        ridge = 15 + int(4 * math.sin(x * 0.42) + 2 * math.cos(x * 0.9))
                        if y < ridge:
                            t = y / max(1, ridge)
                            r, g, b = 148 + t * 56, 166 + t * 44, 186 + t * 28
                        else:
                            r, g, b = 72 + n, 64 + n, 58 + n
                elif tid == 5:
                    # Parede do elevador / EXIT com zebra amarela e interruptor vermelho!
                    if 22 <= y <= 27:
                        stripe = ((x + y) // 4) % 2 == 0
                        r, g, b = (228, 186, 36) if stripe else (22, 22, 24)
                    elif 10 <= y <= 17 and 11 <= x <= 20:
                        r, g, b = (226, 48, 38) if (12 <= x <= 19 and 12 <= y <= 15) else (44, 44, 48)
                    elif x in (0, 15, 16, 31) or y in (0, 31):
                        r, g, b = 26, 26, 28
                    else:
                        r, g, b = 74 + n, 72 + n, 76 + n
                elif tid == 6:
                    # Pilar metálico rebiteado com farol vermelho
                    if x in (0, 31) or y in (0, 31):
                        r, g, b = 28, 28, 30
                    elif x in (3, 28) and y % 8 == 3:
                        r, g, b = 168, 168, 174
                    elif 12 <= y <= 18 and 13 <= x <= 18:
                        r, g, b = 238, 56, 42
                    else:
                        r, g, b = 96 + n, 92 + n, 88 + n
                else:
                    # Porta metálica blindada (abertura/elevador)
                    if x in (0, 1, 30, 31) or y in (0, 31) or x in (15, 16):
                        r, g, b = 30, 30, 32
                    elif 25 <= y <= 29:
                        stripe = ((x + y) // 4) % 2 == 0
                        r, g, b = (220, 176, 30) if stripe else (28, 28, 30)
                    elif 6 <= y <= 22 and (4 <= x <= 13 or 18 <= x <= 27):
                        hi = 14 if (y in (6, 14) or x in (4, 18)) else -10
                        r, g, b = 104 + n + hi, 102 + n + hi, 96 + n + hi
                    else:
                        r, g, b = 78 + n, 76 + n, 72 + n
                arr.append((int(clamp(r / 255.0) * 255), int(clamp(g / 255.0) * 255), int(clamp(b / 255.0) * 255)))
        tex[tid] = arr
    return tex


# ---------------------------------------------------------------------------
# Mapa FIXO e detalhado do E1M1 (sem RNG!)
# ---------------------------------------------------------------------------
WORLD_MAP: List[List[int]] = [
    [4, 4, 1, 1, 1, 1, 1, 3, 3, 3, 3, 3, 3, 3, 3, 3],
    [4, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 3],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3],
    [1, 0, 0, 6, 0, 0, 0, 0, 0, 6, 0, 0, 0, 0, 0, 3],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 3],
    [1, 1, 0, 0, 0, 1, 1, 3, 3, 0, 0, 3, 3, 3, 3, 3],
    [2, 2, 0, 0, 0, 2, 2, 3, 3, 0, 0, 3, 5, 5, 5, 5],
    [2, 0, 0, 0, 0, 0, 2, 3, 0, 0, 0, 0, 0, 0, 0, 5],
    [2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6, 0, 5],
    [2, 0, 0, 2, 0, 0, 2, 3, 0, 0, 0, 0, 0, 0, 0, 5],
    [2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5],
    [2, 2, 2, 0, 0, 2, 2, 3, 3, 3, 3, 5, 5, 5, 5, 5],
    [3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 5, 5, 5, 5, 5],
]


def floor_type(wx: float, wy: float) -> int:
    mx, my = int(wx), int(wy)
    if mx < 6 and my < 6:
        return 0
    if mx < 7 and my >= 6:
        return 1
    if 7 <= mx < 12 and 6 <= my < 11:
        if 8.2 <= my <= 9.6 or 8.4 <= mx <= 9.8:
            return 3
        return 2
    if mx >= 12 and my >= 6:
        return 3
    return 1


# 6 posições FIXAS e cinematográficas (1 em cada sala!)
ENEMY_SPOTS: List[Tuple[float, float]] = [
    (4.9, 2.2),   # 0: Hangar (Dart — bem à frente da janela do céu!)
    (8.6, 2.1),   # 1: Corredor Norte (Java — tijolo/musgo!)
    (11.3, 3.8),  # 2: Sala de Pilares (C# — farol vermelho!)
    (9.4, 7.6),   # 3: Passarela Nukage (Python — sobre gosma verde!)
    (3.9, 8.6),   # 4: Sala de Computadores (TypeScript — LEDs tech!)
    (12.2, 8.6),  # 5: Sala Exit / Elevador (JavaScript — faixa zebra!)
]


# ---------------------------------------------------------------------------
# Renderizador 3D DDA + Z-Buffer + Sobreposição de Porta (abertura/fechamento)
# ---------------------------------------------------------------------------
def render_world_frame(
    px: float,
    py: float,
    angle: float,
    tick: int,
    bob_y: float,
    textures: Dict[int, List[Tuple[int, int, int]]],
    enemies: List[dict],
    flash_active: bool = False,
    door_open: float = 1.0,  # 0.0 = totalmente fechada, 1.0 = totalmente aberta!
) -> bytearray:
    w, h = 160, 76
    buf = bytearray(w * h * 3)
    zbuffer = [999.0] * w
    dir_x, dir_y = math.cos(angle), math.sin(angle)
    plane_x, plane_y = -dir_y * 0.66, dir_x * 0.66
    horizon = int(h / 2 + bob_y)
    map_h, map_w = len(WORLD_MAP), len(WORLD_MAP[0])
    flash_boost = 0.22 if flash_active else 0.0

    # 1. Floorcasting / Ceilingcasting
    for y in range(h):
        is_floor = y >= horizon
        p = (y - horizon) if is_floor else (horizon - y)
        if p == 0:
            p = 1
        row_dist = (0.5 * h) / p
        shade = clamp(1.18 - (row_dist / 7.5) + flash_boost, 0.14, 1.15)
        step_x = row_dist * (2 * plane_x) / w
        step_y = row_dist * (2 * plane_y) / w
        fx = px + row_dist * (dir_x - plane_x)
        fy = py + row_dist * (dir_y - plane_y)
        row_off = y * w * 3
        for x in range(w):
            if is_floor:
                ft = floor_type(fx, fy)
                tx, ty = int(fx * 16) % 16, int(fy * 16) % 16
                n = (hash2(tx, ty, 21) - 128) * 0.12
                if ft == 2:
                    pulse = int(18 * math.sin((fx + fy) * 3.0 + tick * 0.5))
                    r, g, b = 36 + n + pulse * 0.4, 178 + n + pulse, 42 + n * 0.5
                    s = clamp(shade + 0.25, 0.28, 1.15)
                elif ft == 0:
                    edge = -24 if (tx == 0 or ty == 0) else 0
                    r, g, b = 104 + n + edge, 94 + n + edge, 82 + n + edge
                    s = shade
                elif ft == 1:
                    edge = -26 if (tx % 8 == 0 or ty % 8 == 0) else 0
                    r, g, b = 88 + n + edge, 92 + n + edge, 98 + n + edge
                    s = shade
                else:
                    edge = -28 if (tx in (0, 15) or ty in (0, 15)) else 0
                    r, g, b = 94 + n + edge, 92 + n + edge, 90 + n + edge
                    s = shade
            else:
                tx, ty = int(fx * 16) % 16, int(fy * 16) % 16
                if 5 <= tx <= 10 and 5 <= ty <= 10 and (int(fx) + int(fy)) % 2 == 0:
                    r, g, b = 232, 228, 198
                    s = clamp(shade + 0.35, 0.35, 1.10)
                else:
                    n = (hash2(tx, ty, 33) - 128) * 0.14
                    edge = -18 if (tx == 0 or ty == 0) else 0
                    r, g, b = 68 + n + edge, 66 + n + edge, 62 + n + edge
                    s = shade
            rr, gg, bb = r * s, g * s, b * s
            if flash_active:
                rr += 24; gg += 18; bb -= 6
            bi = row_off + x * 3
            buf[bi] = (max(0, min(255, int(rr))) // 8) * 8
            buf[bi + 1] = (max(0, min(255, int(gg))) // 8) * 8
            buf[bi + 2] = (max(0, min(255, int(bb))) // 8) * 8
            fx += step_x
            fy += step_y

    # 2. Paredes DDA
    for x in range(w):
        cam_x = 2.0 * x / w - 1.0
        ray_dx = dir_x + plane_x * cam_x
        ray_dy = dir_y + plane_y * cam_x
        map_x, map_y = int(px), int(py)
        delta_x = abs(1.0 / ray_dx) if abs(ray_dx) > 1e-6 else 1e9
        delta_y = abs(1.0 / ray_dy) if abs(ray_dy) > 1e-6 else 1e9
        if ray_dx < 0:
            step_x, side_dx = -1, (px - map_x) * delta_x
        else:
            step_x, side_dx = 1, (map_x + 1.0 - px) * delta_x
        if ray_dy < 0:
            step_y, side_dy = -1, (py - map_y) * delta_y
        else:
            step_y, side_dy = 1, (map_y + 1.0 - py) * delta_y

        hit, side = 0, 0
        for _ in range(28):
            if side_dx < side_dy:
                side_dx += delta_x; map_x += step_x; side = 0
            else:
                side_dy += delta_y; map_y += step_y; side = 1
            if not (0 <= map_y < map_h and 0 <= map_x < map_w):
                hit = 3; break
            cell = WORLD_MAP[map_y][map_x]
            if cell > 0:
                hit = cell; break

        if hit == 0:
            continue
        perp = max(0.08, (side_dx - delta_x) if side == 0 else (side_dy - delta_y))
        zbuffer[x] = perp
        line_h = int(h / perp)
        draw_start = max(0, horizon - line_h // 2)
        draw_end = min(h - 1, horizon + line_h // 2)
        wall_x = (py + perp * ray_dy) if side == 0 else (px + perp * ray_dx)
        wall_x -= math.floor(wall_x)
        tex_x = int(wall_x * TEX_SIZE) % TEX_SIZE
        t_arr = textures[hit]
        shade = clamp(1.18 - (perp / 7.8) + flash_boost, 0.14, 1.15)
        if side == 1:
            shade *= 0.78
        if hit == 4:
            shade = max(shade, 0.78)
        step_t = TEX_SIZE / max(1, line_h)
        tex_pos = (draw_start - (horizon - line_h // 2)) * step_t
        for y in range(draw_start, draw_end + 1):
            tex_y = int(tex_pos) % TEX_SIZE
            tex_pos += step_t
            tr, tg, tb = t_arr[tex_y * TEX_SIZE + tex_x]
            rr, gg, bb = tr * shade, tg * shade, tb * shade
            if flash_active:
                rr += 22; gg += 16; bb -= 4
            bi = (y * w + x) * 3
            buf[bi] = (max(0, min(255, int(rr))) // 8) * 8
            buf[bi + 1] = (max(0, min(255, int(gg))) // 8) * 8
            buf[bi + 2] = (max(0, min(255, int(bb))) // 8) * 8

    # 3. Sprites 3D das linguagens (Z-buffer REAL!)
    inv_det = 1.0 / (plane_x * dir_y - dir_x * plane_y)
    drawable = []
    for e in enemies:
        if e["state"] == "dead":
            continue
        dx, dy = e["x"] - px, e["y"] - py
        drawable.append((dx * dx + dy * dy, e, dx, dy))
    drawable.sort(key=lambda t: t[0], reverse=True)

    for _, e, dx, dy in drawable:
        tx = inv_det * (dir_y * dx - dir_x * dy)
        ty = inv_det * (-plane_y * dx + plane_x * dy)
        if ty <= 0.30 or ty > 10.0:
            continue
        screen_x = int((w / 2) * (1 + tx / ty))
        state = e["state"]
        hover = int(math.sin(tick * 0.55) * (2.0 / max(1.0, ty))) if state == "alive" else 0
        spr_h = int(abs(h / ty) * 0.68)
        spr_w = spr_h
        if spr_h < 4:
            continue
        center_y = horizon - int(spr_h * 0.14) + hover
        if state == "dying2":
            spr_h = max(3, int(spr_h * 0.45))
            center_y += int(abs(h / ty) * 0.28)
        y0, y1 = max(0, center_y - spr_h // 2), min(h - 1, center_y + spr_h // 2)
        x0, x1 = max(0, screen_x - spr_w // 2), min(w - 1, screen_x + spr_w // 2)
        shade = clamp(1.22 - (ty / 8.0) + flash_boost, 0.22, 1.12)
        spr = e["sprite"]

        if state == "alive" and spr_h >= 12:
            bar_y = y0 - 3
            if 0 <= bar_y < h:
                for bx in range(max(0, screen_x - spr_w // 3), min(w, screen_x + spr_w // 3)):
                    if ty < zbuffer[bx]:
                        bi = (bar_y * w + bx) * 3
                        buf[bi], buf[bi + 1], buf[bi + 2] = 232, 48, 40
                        if bar_y - 1 >= 0:
                            b2 = ((bar_y - 1) * w + bx) * 3
                            buf[b2], buf[b2 + 1], buf[b2 + 2] = 24, 24, 24

        for sx in range(x0, x1 + 1):
            if ty >= zbuffer[sx]:
                continue
            u = int(((sx - (screen_x - spr_w // 2)) / max(1, spr_w)) * 20)
            if not (0 <= u < 20):
                continue
            for sy in range(y0, y1 + 1):
                v = int(((sy - (center_y - spr_h // 2)) / max(1, spr_h)) * 20)
                if not (0 <= v < 20):
                    continue
                col = spr[v][u]
                if col is None:
                    continue
                bi = (sy * w + sx) * 3
                if state == "hit":
                    buf[bi] = min(255, int(col[0] * 0.35 + 175))
                    buf[bi + 1] = min(255, int(col[1] * 0.35 + 170))
                    buf[bi + 2] = min(255, int(col[2] * 0.35 + 150))
                elif state == "dying1":
                    if hash2(u, v, tick * 7 + 13) > 135:
                        continue
                    buf[bi], buf[bi + 1], buf[bi + 2] = (248, 176, 40) if (u + v + tick) % 2 == 0 else (232, 56, 32)
                elif state == "dying2":
                    if hash2(u, v, tick * 11 + 29) > 95:
                        continue
                    buf[bi] = (int(col[0] * 0.45) // 8) * 8
                    buf[bi + 1] = (int(col[1] * 0.25) // 8) * 8
                    buf[bi + 2] = (int(col[2] * 0.25) // 8) * 8
                else:
                    buf[bi] = (max(0, min(255, int(col[0] * shade))) // 8) * 8
                    buf[bi + 1] = (max(0, min(255, int(col[1] * shade))) // 8) * 8
                    buf[bi + 2] = (max(0, min(255, int(col[2] * shade))) // 8) * 8

        if state in ("hit", "dying1"):
            rad = int(spr_w * (0.62 if state == "hit" else 0.92))
            for pi in range(10):
                ang_p = (pi / 10.0) * math.pi * 2.0 + tick * 0.4
                px_e = int(screen_x + math.cos(ang_p) * rad * (0.55 + (pi % 3) * 0.22))
                py_e = int(center_y + math.sin(ang_p) * rad * 0.72)
                pcol = (248, 240, 120) if pi % 3 == 0 else ((248, 112, 24) if pi % 3 == 1 else (232, 40, 32))
                for dy_p in (0, 1):
                    for dx_p in (0, 1):
                        xx, yy = px_e + dx_p, py_e + dy_p
                        if 0 <= xx < w and 0 <= yy < h and ty - 0.1 < zbuffer[xx]:
                            bi = (yy * w + xx) * 3
                            buf[bi], buf[bi + 1], buf[bi + 2] = pcol

    # 4. Porta metálica blindada deslizando verticalmente (Abertura inicial / Elevador final!)
    if door_open < 0.99:
        door_bottom = int(h * (1.0 - door_open))
        d_tex = textures[7]
        for y in range(0, door_bottom):
            # Mapeia textura da porta subindo (efeito real de porta Doom 1993!)
            ty = int(((y + (h - door_bottom)) / h) * TEX_SIZE) % TEX_SIZE
            for x in range(w):
                # Molduras laterais escuras de elevador
                if x < 10 or x >= w - 10:
                    r, g, b = 42, 40, 44
                elif x in (10, 11, w - 12, w - 11):
                    stripe = ((y // 4) % 2 == 0)
                    r, g, b = (224, 184, 32) if stripe else (24, 24, 26)
                else:
                    tx = int(((x - 12) / (w - 24)) * TEX_SIZE) % TEX_SIZE
                    r, g, b = d_tex[ty * TEX_SIZE + tx]
                # Sombra pesada na borda inferior da porta subindo
                if y >= door_bottom - 3:
                    r, g, b = int(r * 0.45), int(g * 0.45), int(b * 0.45)
                bi = (y * w + x) * 3
                buf[bi] = (max(0, min(255, int(r))) // 8) * 8
                buf[bi + 1] = (max(0, min(255, int(g))) // 8) * 8
                buf[bi + 2] = (max(0, min(255, int(b))) // 8) * 8

    return buf


def render_banner_overlay(buf: bytearray, w: int, h: int, label: str, color_hex: str) -> None:
    """Pinta uma plaquinha retro limpa no topo da tela para dar tempo de ler a linguagem."""
    col = hex_rgb(color_hex)
    text_w = len(label) * 6 - 1
    bw = text_w + 10
    bh = 11
    x0 = (w - bw) // 2
    y0 = 4
    for y in range(y0, y0 + bh):
        for x in range(x0, x0 + bw):
            if y in (y0, y0 + bh - 1) or x in (x0, x0 + bw - 1):
                bi = (y * w + x) * 3
                buf[bi], buf[bi + 1], buf[bi + 2] = col
            else:
                bi = (y * w + x) * 3
                buf[bi], buf[bi + 1], buf[bi + 2] = 16, 16, 20
    # Desenha texto bitmap em RGB direto
    cx = x0 + 5
    for ch in label.upper():
        g = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(g):
            for rx, bit in enumerate(row):
                if bit == "1":
                    xx, yy = cx + rx, y0 + 2 + ry
                    if 0 <= xx < w and 0 <= yy < h:
                        bi = (yy * w + xx) * 3
                        buf[bi], buf[bi + 1], buf[bi + 2] = 248, 248, 244
        cx += 6


# ---------------------------------------------------------------------------
# Tela de finalização de fase estilo DOOM (E1M1 FINISHED — 320x152)
# ---------------------------------------------------------------------------
def render_intermission_screen(items: List[Tuple[str, float]], time_str: str = "00:30") -> str:
    w, h = 320, 152
    buf = bytearray(w * h * 4)
    # Fundo de pedra/tijolo escuro estilo Intermission 1993
    for y in range(h):
        for x in range(w):
            row = y // 12
            off = 12 if row % 2 else 0
            bx, by = (x + off) % 24, y % 12
            n = (hash2(x, y, 777) - 128) * 0.16
            if bx == 0 or by == 0:
                base = 24 + n * 0.3
            else:
                base = 52 + n
            set_rgba(buf, w, h, x, y, base + 4, base, base - 2)

    # Moldura chanfrada externa discreta
    bevel_box(buf, w, h, 4, 4, w - 5, h - 5, inset=False)

    # Título clássico vermelho 3D bitmap
    title = "E1M1 FINISHED"
    tx = (w - len(title) * 12) // 2
    draw_text(buf, w, h, title, tx, 12, 2, (255, 78, 56), (148, 12, 12))
    draw_text(buf, w, h, "LANG-DOOM  DU3101", 109, 29, 1, (226, 226, 228), (148, 148, 156))

    # Linha divisória
    for x in range(18, w - 18):
        set_rgba(buf, w, h, x, 40, 168, 168, 174)
        set_rgba(buf, w, h, x, 41, 34, 34, 36)

    # Coluna esquerda: KILLS / ITEMS / TIME
    draw_text(buf, w, h, "KILLS", 22, 52, 2, (228, 228, 232), (148, 148, 154))
    draw_text(buf, w, h, "100%", 96, 52, 2, (255, 224, 96), (206, 140, 16))
    draw_text(buf, w, h, "ITEMS", 22, 76, 2, (228, 228, 232), (148, 148, 154))
    draw_text(buf, w, h, "100%", 96, 76, 2, (255, 224, 96), (206, 140, 16))
    draw_text(buf, w, h, "TIME", 22, 102, 2, (228, 228, 232), (148, 148, 154))
    draw_text(buf, w, h, time_str, 88, 102, 2, (255, 78, 56), (148, 12, 12))

    # Coluna direita: tabela STACK com percentuais reais das 6 linguagens!
    bevel_box(buf, w, h, 172, 48, 302, 134, inset=True)
    for y in range(49, 134):
        for x in range(173, 302):
            set_rgba(buf, w, h, x, y, 22, 22, 26)
    draw_text(buf, w, h, "STACK RANK", 184, 53, 1, (96, 165, 250), (37, 99, 235))
    for i, (lang, pct) in enumerate(items[:6]):
        ry = 66 + i * 11
        code = SHORT_CODES.get(lang, lang[:4]).ljust(4)[:4]
        pstr = f"{pct:4.1f}%"
        draw_text(buf, w, h, code, 184, ry, 1, (228, 228, 232), (164, 164, 170))
        draw_text(buf, w, h, pstr, 252, ry, 1, (255, 224, 96), (206, 140, 16))

    draw_text(buf, w, h, "ENTERING NEXT LEVEL...", 91, 136, 1, (196, 196, 202), (116, 116, 124))
    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Escopeta Clássica DOOM (1993) — versão refinada da v3!
# ---------------------------------------------------------------------------
def render_doom_shotgun(state: str) -> str:
    w, h = 148, 92
    buf = bytearray(w * h * 4)

    if state == "fire":
        cx, cy = 74, 24
        for y in range(2, 48):
            for x in range(44, 104):
                dx, dy = (x - cx) * 1.1, (y - cy) * 0.85
                taper = 1.0 - max(0.0, (26 - y) / 26.0) * 0.52
                dist = math.sqrt((dx / max(0.35, taper)) ** 2 + dy ** 2)
                ang = math.atan2(dy, dx)
                spikes = 14.0 + 6.0 * math.sin(ang * 7.0) + (hash2(x, y, 77) / 255.0) * 5.0
                if dist < spikes and y < 44:
                    r = dist / max(1.0, spikes)
                    if r < 0.34:
                        set_rgba(buf, w, h, x, y, 255, 255, 238)
                    elif r < 0.62:
                        set_rgba(buf, w, h, x, y, 255, 212, 54)
                    elif r < 0.82:
                        set_rgba(buf, w, h, x, y, 238, 86, 18)
                    else:
                        set_rgba(buf, w, h, x, y, 168, 22, 18)

    tilt, x_off, y_off = 0.0, 0.0, 0.0
    if state == "fire":
        y_off = 5.0
    elif state == "pump1":
        tilt, x_off, y_off = -0.34, -4.0, 4.0
    elif state == "pump2":
        tilt, x_off, y_off = -0.18, -2.0, 6.0

    def paint(x0: int, y0: int, r: float, g: float, b: float) -> None:
        rx, ry = x0 - 74.0, y0 - 82.0
        nx = rx * math.cos(tilt) - ry * math.sin(tilt) + 74.0 + x_off
        ny = rx * math.sin(tilt) + ry * math.cos(tilt) + 82.0 + y_off
        set_rgba(buf, w, h, int(round(nx)), int(round(ny)), r, g, b)
        if tilt != 0.0:
            set_rgba(buf, w, h, int(round(nx)) + 1, int(round(ny)), r, g, b)

    for y in range(34, 62):
        half = 10 + int((y - 34) * 0.16)
        for x in range(74 - half, 74 + half + 1):
            nx = (x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 405) - 128) * 0.12
            if abs(nx) > 0.88:
                r, g, b = 18, 20, 22
            elif -0.30 < nx < 0.22:
                r, g, b = 166 + n, 170 + n, 178 + n
            elif -0.60 < nx < 0.55:
                r, g, b = 108 + n, 112 + n, 118 + n
            else:
                r, g, b = 62 + n, 64 + n, 70 + n
            if state == "fire" and y < 52:
                r += 42; g += 18; b -= 12
            if abs(nx) < 0.08 and y < 44:
                r -= 20; g -= 20; b -= 18
            paint(x, y, r, g, b)

    for x in range(63, 86):
        paint(x, 34, 48, 50, 56); paint(x, 35, 186, 188, 196); paint(x, 36, 36, 38, 42)
    for y in range(31, 34):
        for x in range(72, 77):
            paint(x, y, 52, 54, 58)
    paint(74, 30, 210, 212, 220)

    py0 = 56 if state == "pump1" else (52 if state == "pump2" else 48)
    for y in range(py0, py0 + 16):
        half = 14 + int((y - py0) * 0.14)
        for x in range(74 - half, 74 + half + 1):
            nx = abs(x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 503) - 128) * 0.16
            if nx > 0.90:
                paint(x, y, 22, 16, 12); continue
            groove = -28 if (y % 3 == 0) else 10
            sh = 1.0 - nx * 0.38
            paint(x, y, (118 + groove + n) * sh, (76 + groove * 0.7 + n) * sh, (42 + groove * 0.5 + n) * sh)

    for y in range(62, 92):
        half = 16 + int((y - 62) * 0.60)
        for x in range(74 - half, 74 + half + 1):
            nx = (x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 601) - 128) * 0.12
            if abs(nx) > 0.90:
                paint(x, y, 18, 16, 16)
            elif abs(nx) < 0.42:
                sh = 1.0 - abs(nx) * 0.42
                paint(x, y, (118 + n) * sh, (118 + n) * sh, (124 + n) * sh)
            else:
                sh = 1.0 - abs(nx) * 0.32
                paint(x, y, (92 + n) * sh, (64 + n) * sh, (44 + n) * sh)

    hy0 = py0 + 10
    for y in range(hy0, 92):
        prog = (y - hy0) / max(1.0, 92 - hy0)
        cx_l = 58 - prog * 8
        rx_l = 9 + math.sin(min(1.0, prog * 1.4) * math.pi / 2) * 7
        for x in range(int(cx_l - rx_l), int(cx_l + rx_l) + 1):
            dx_n = abs(x - cx_l) / max(1.0, rx_l)
            n = (hash2(x, y, 619) - 128) * 0.14
            if dx_n > 0.88 or (y == hy0 and dx_n > 0.5):
                paint(x, y, 22, 16, 14)
            elif y < hy0 + 9:
                sh = 1.0 - dx_n * 0.36
                kn = -20 if ((x % 4 == 0) and y < hy0 + 6) else 0
                paint(x, y, (198 + n + kn) * sh, (148 + n + kn) * sh, (112 + n + kn) * sh)
            else:
                sh = 1.0 - dx_n * 0.35
                paint(x, y, (90 + n) * sh, (66 + n) * sh, (50 + n) * sh)

    hy_r = 70
    for y in range(hy_r, 92):
        prog = (y - hy_r) / max(1.0, 92 - hy_r)
        cx_r = 90 + prog * 6
        rx_r = 7 + math.sin(min(1.0, prog * 1.4) * math.pi / 2) * 6
        for x in range(int(cx_r - rx_r), int(cx_r + rx_r) + 1):
            dx_n = abs(x - cx_r) / max(1.0, rx_r)
            n = (hash2(x, y, 631) - 128) * 0.14
            if dx_n > 0.88 or (y == hy_r and dx_n > 0.5):
                paint(x, y, 22, 16, 14)
            elif y < hy_r + 7:
                sh = 1.0 - dx_n * 0.36
                paint(x, y, (190 + n) * sh, (140 + n) * sh, (106 + n) * sh)
            else:
                sh = 1.0 - dx_n * 0.35
                paint(x, y, (82 + n) * sh, (60 + n) * sh, (46 + n) * sh)

    if state == "pump1":
        for cy in range(32, 38):
            for cx in range(96, 106):
                set_rgba(buf, w, h, cx, cy, *(228, 192, 68) if cx < 99 else (218, 36, 36))
        set_rgba(buf, w, h, 98, 31, 255, 244, 152)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# HUD STBAR 320x44
# ---------------------------------------------------------------------------
def render_hud_base(top4: List[Tuple[str, float]]) -> str:
    w, h = 320, 44
    buf = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            n = (hash2(x, y, 701) - 128) * 0.24
            grain = (hash2(x // 2, y // 2, 709) - 128) * 0.14
            base = 122 + n + grain
            set_rgba(buf, w, h, x, y, base, base - 1, base - 3)
    for px0, px1 in [(0, 49), (50, 108), (109, 144), (145, 180), (181, 236), (237, 252), (253, 319)]:
        bevel_box(buf, w, h, px0, 0, px1, h - 1, inset=False)
    for y in range(3, h - 3):
        for x in range(147, 179):
            set_rgba(buf, w, h, x, y, 40, 40, 42)
    bevel_box(buf, w, h, 147, 3, 178, h - 3, inset=True)
    draw_text(buf, w, h, "AMMO", 12, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "HEALTH", 61, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMS", 115, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMOR", 193, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "100%", 55, 8, 2, (255, 66, 52), (145, 10, 10))
    draw_text(buf, w, h, "100%", 184, 8, 2, (255, 66, 52), (145, 10, 10))
    for ki, (c1, c2) in enumerate([((56, 130, 246), (22, 68, 170)), ((250, 204, 21), (180, 120, 10)), ((239, 68, 68), (153, 27, 27))]):
        ky = 7 + ki * 12
        bevel_box(buf, w, h, 240, ky, 249, ky + 7, inset=True)
        for y in range(ky + 1, ky + 7):
            for x in range(241, 249):
                set_rgba(buf, w, h, x, y, *(c1 if y < ky + 4 else c2))
    for ri, (lang, pct) in enumerate(top4[:4]):
        code = SHORT_CODES.get(lang, lang[:4]).ljust(4)[:4]
        val = f"{int(round(pct)):>2}%"
        ry = 5 + ri * 9
        draw_text(buf, w, h, code, 256, ry, 1, (220, 220, 222), (156, 156, 160))
        draw_text(buf, w, h, val, 294, ry, 1, (255, 224, 96), (210, 148, 20))
    for idx in range(6):
        col, row = idx % 3, idx // 3
        ax, ay = 111 + col * 11, 6 + row * 12
        bevel_box(buf, w, h, ax, ay, ax + 9, ay + 9, inset=True)
        draw_text(buf, w, h, str(idx + 1), ax + 2, ay + 2, 1, (160, 160, 164), (108, 108, 112))
    return encode_png_rgba(w, h, buf)


def render_red_number_png(num_str: str) -> str:
    w, h = 44, 18
    buf = bytearray(w * h * 4)
    x_off = max(0, (w - len(num_str) * 12) // 2)
    draw_text(buf, w, h, num_str, x_off, 2, 2, (255, 72, 54), (140, 8, 8))
    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Timeline coreografada fluida (~30s — passo rápido + leitura clara!)
# ---------------------------------------------------------------------------
def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_ang(a: float, b: float, t: float) -> float:
    d = ((b - a + math.pi) % (2 * math.pi)) - math.pi
    return a + d * t


def build_doom_svg(items: List[Tuple[str, float]]) -> str:
    textures = build_textures()
    enemies = [
        {
            "id": i,
            "lang": lang,
            "pct": pct,
            "x": ENEMY_SPOTS[i][0],
            "y": ENEMY_SPOTS[i][1],
            "sprite": make_lang_sprite(lang),
            "state": "alive",
        }
        for i, (lang, pct) in enumerate(items[:6])
    ]

    # Cada quadro é (duração_s, uri, gun_state, cat_state, ammo, active_arm, show_gun)
    frames: List[Tuple[float, str, str, str, int, int, bool]] = []
    ammo = 94
    tick = 0

    def push(dur: float, px: float, py: float, ang: float, g_st: str = "idle", c_st: str = "idle",
             arm: int = 0, flash: bool = False, door: float = 1.0, banner: Optional[Tuple[str, str]] = None,
             show_gun: bool = True, bob: float = 0.0):
        nonlocal tick
        buf = render_world_frame(px, py, ang, tick, bob, textures, enemies, flash, door)
        if banner:
            render_banner_overlay(buf, 160, 76, banner[0], banner[1])
        uri = encode_png_rgb(160, 76, buf)
        frames.append((dur, uri, g_st, c_st, ammo, arm, show_gun))
        tick += 1

    def walk(x0, y0, a0, x1, y1, a1, steps: int, step_dur: float, arm: int):
        for s in range(steps):
            t = (s + 1) / steps
            bob = math.sin((s + 1) * 0.95) * 1.6
            c_st = "left" if (s % 9 < 3) else ("right" if (s % 9 >= 6) else "idle")
            push(step_dur, lerp(x0, x1, t), lerp(y0, y1, t), lerp_ang(a0, a1, t), "idle", c_st, arm, bob=bob)

    def encounter(e_idx: int, px: float, py: float, ang: float):
        """Pausa legível para ver a linguagem + tiro + pump + cara de maníaco!"""
        nonlocal ammo
        e = enemies[e_idx]
        lbl = f"{e['lang'].upper()}  {e['pct']:.1f}%"
        col = LANGUAGE_COLORS.get(e["lang"], "#EF4444")
        # 1.40s olhando pro inimigo com placa clara no topo (tempo bom sem travar!)
        push(0.70, px, py, ang, "idle", "idle", e_idx, banner=(lbl, col))
        push(0.70, px, py, ang, "idle", "left", e_idx, banner=(lbl, col))
        # Disparo + cara de maníaco estilo Doomguy!
        e["state"] = "hit"
        ammo -= 1
        push(0.16, px, py, ang, "fire", "fire", e_idx, flash=True, banner=(lbl, col))
        # Pump 1 + cartucho ejetando + estilhaços transparentes
        e["state"] = "dying1"
        push(0.18, px, py, ang, "pump1", "fire", e_idx, banner=(lbl, col))
        push(0.16, px, py, ang, "pump1", "fire", e_idx)
        # Pump 2 + restos sumindo
        e["state"] = "dying2"
        push(0.16, px, py, ang, "pump2", "fire", e_idx)
        e["state"] = "dead"
        push(0.14, px, py, ang, "idle", "idle", e_idx)

    # --- ATO 1: Porta blindada abrindo no Hangar ---
    push(0.55, 2.1, 2.2, 0.0, "idle", "idle", 0, door=0.0)
    for d in [0.14, 0.30, 0.48, 0.66, 0.84, 1.0]:
        push(0.14, 2.1, 2.2, 0.0, "idle", "idle", 0, door=d)
    push(0.30, 2.1, 2.2, 0.0, "idle", "right", 0, door=1.0)

    # --- ATO 2: Hangar -> Inimigo #0 (Dart) ---
    walk(2.1, 2.2, 0.0, 2.9, 2.2, 0.0, 4, 0.16, 0)
    encounter(0, 2.9, 2.2, 0.0)

    # --- ATO 3: Passagem -> Corredor Norte -> Inimigo #1 (Java) ---
    walk(2.9, 2.2, 0.0, 6.2, 2.1, 0.0, 9, 0.14, 0)
    encounter(1, 6.2, 2.1, 0.0)

    # --- ATO 4: Contornando canto -> Sala de Pilares -> Inimigo #2 (C#) ---
    walk(6.2, 2.1, 0.0, 10.2, 2.1, 0.35, 8, 0.14, 1)
    walk(10.2, 2.1, 0.35, 11.2, 2.2, 1.50, 5, 0.14, 1)
    encounter(2, 11.2, 2.2, 1.52)

    # --- ATO 5: Descendo para Passarela Nukage -> Inimigo #3 (Python) ---
    walk(11.2, 2.2, 1.52, 9.6, 5.2, 1.68, 9, 0.14, 2)
    encounter(3, 9.6, 5.2, 1.65)

    # --- ATO 6: Cruzando o Nukage -> Sala de Computadores -> Inimigo #4 (TypeScript) ---
    walk(9.6, 5.2, 1.65, 9.4, 9.4, 2.95, 9, 0.14, 3)
    walk(9.4, 9.4, 2.95, 6.0, 8.8, 3.05, 9, 0.14, 3)
    encounter(4, 6.0, 8.8, 3.05)

    # --- ATO 7: Voltando para o Corredor de Saída (Exit) -> Inimigo #5 (JavaScript) ---
    walk(6.0, 8.8, 3.05, 9.4, 8.7, 0.0, 10, 0.14, 4)
    encounter(5, 9.4, 8.7, 0.0)

    # --- ATO 8: Entrando no elevador de saída (EXIT) + porta fechando ---
    walk(9.4, 8.7, 0.0, 11.4, 8.6, 0.0, 8, 0.14, 5)
    for d in [0.85, 0.65, 0.42, 0.20, 0.0]:
        push(0.15, 11.4, 8.6, 0.0, "idle", "idle", 5, door=d, banner=("EXIT", "#EAB308"))
    push(0.45, 11.4, 8.6, 0.0, "idle", "fire", 5, door=0.0, banner=("EXIT", "#EAB308"), show_gun=False)

    # --- ATO 9: Tela clássica de finalização de fase (E1M1 FINISHED — 4.2s!) ---
    inter_dur = 4.20
    run_secs = int(round(sum(d for d, *_ in frames) + inter_dur))
    time_str = f"{run_secs // 60:02d}:{run_secs % 60:02d}"
    inter_uri = render_intermission_screen(items, time_str)
    frames.append((inter_dur, inter_uri, "idle", "fire", ammo, 5, False))

    total = sum(d for d, *_ in frames)
    print(f"Total frames: {len(frames)} | Duração exata: {total:.2f}s | Kills: 6/6")

    # Monta CSS proporcional exato às durações reais de cada quadro!
    world_imgs: List[str] = []
    world_css: List[str] = []
    g_states: List[Tuple[float, float, str]] = []
    c_states: List[Tuple[float, float, str]] = []
    a_states: List[Tuple[float, float, int]] = []
    ar_states: List[Tuple[float, float, int]] = []
    sg_states: List[Tuple[float, float, bool]] = []

    acc = 0.0
    for fi, (dur, uri, g_st, c_st, am, arm, show_gun) in enumerate(frames):
        p0 = (acc / total) * 100.0
        acc += dur
        p1 = (acc / total) * 100.0
        g_states.append((p0, p1, g_st))
        c_states.append((p0, p1, c_st))
        a_states.append((p0, p1, am))
        ar_states.append((p0, p1, arm))
        sg_states.append((p0, p1, show_gun))

        world_imgs.append(f'<image class="f{fi}" href="{uri}" x="0" y="0" width="320" height="152" preserveAspectRatio="none"/>')
        if fi == 0:
            world_css.append(f"@keyframes f{fi}{{0%,{p1:.2f}%{{opacity:1;}}{min(100.0, p1 + 0.01):.2f}%,100%{{opacity:0;}}}}.f{fi}{{animation:f{fi} {total:.2f}s step-end infinite;}}")
        elif fi == len(frames) - 1:
            world_css.append(f"@keyframes f{fi}{{0%,{max(0.0, p0 - 0.01):.2f}%{{opacity:0;}}{p0:.2f}%,100%{{opacity:1;}}}}.f{fi}{{animation:f{fi} {total:.2f}s step-end infinite;}}")
        else:
            world_css.append(f"@keyframes f{fi}{{0%,{max(0.0, p0 - 0.01):.2f}%{{opacity:0;}}{p0:.2f}%,{p1:.2f}%{{opacity:1;}}{min(100.0, p1 + 0.01):.2f}%,100%{{opacity:0;}}}}.f{fi}{{animation:f{fi} {total:.2f}s step-end infinite;}}")

    def span_css(cls: str, spans: List[Tuple[float, float, object]], target_val: object) -> str:
        merged: List[Tuple[float, float]] = []
        for p0, p1, val in spans:
            if val == target_val:
                if merged and abs(merged[-1][1] - p0) < 0.001:
                    merged[-1] = (merged[-1][0], p1)
                else:
                    merged.append((p0, p1))
        if not merged:
            return f".{cls}{{opacity:0;}}"
        parts = [f"0%{{opacity:{1 if merged[0][0] <= 0.001 else 0};}}"]
        for p0, p1 in merged:
            if p0 > 0.001:
                parts.append(f"{max(0.0, p0 - 0.01):.2f}%{{opacity:0;}}")
            parts.append(f"{p0:.2f}%,{p1:.2f}%{{opacity:1;}}")
            if p1 < 99.999:
                parts.append(f"{min(100.0, p1 + 0.01):.2f}%{{opacity:0;}}")
        parts.append(f"100%{{opacity:{1 if merged[-1][1] >= 99.999 else 0};}}")
        return f"@keyframes {cls}{{{''.join(parts)}}}.{cls}{{animation:{cls} {total:.2f}s step-end infinite;}}"

    gun_idle = render_doom_shotgun("idle")
    gun_fire = render_doom_shotgun("fire")
    gun_p1 = render_doom_shotgun("pump1")
    gun_p2 = render_doom_shotgun("pump2")
    hud_uri = render_hud_base(items[:4])

    gun_css = (
        span_css("g-idle", g_states, "idle")
        + span_css("g-fire", g_states, "fire")
        + span_css("g-p1", g_states, "pump1")
        + span_css("g-p2", g_states, "pump2")
        + span_css("g-show", sg_states, True)
    )
    cat_css = (
        span_css("c-left", c_states, "left")
        + span_css("c-right", c_states, "right")
        + span_css("c-fire", c_states, "fire")
    )

    unique_ammo = sorted({v for _, _, v in a_states}, reverse=True)
    ammo_imgs = []
    ammo_css = []
    for av in unique_ammo:
        cls = f"am-{av}"
        ammo_imgs.append(f'<image class="{cls}" href="{render_red_number_png(str(av))}" x="3" y="158" width="44" height="18"/>')
        ammo_css.append(span_css(cls, a_states, av))

    arms_imgs = []
    arms_css = []
    for idx in range(len(enemies)):
        cls = f"ar-{idx}"
        col, row = idx % 3, idx // 3
        ax, ay = 111 + col * 11, 158 + row * 12
        arms_imgs.append(
            f'<g class="{cls}">'
            f'<rect x="{ax}" y="{ay}" width="10" height="10" fill="#7F1D1D" fill-opacity="0.72" stroke="#FDE047" stroke-width="0.9"/>'
            f'<text x="{ax + 5}" y="{ay + 7.6}" text-anchor="middle" font-family="Courier New,monospace" font-size="6.8" font-weight="900" fill="#FDE047">{idx + 1}</text>'
            f'</g>'
        )
        arms_css.append(span_css(cls, ar_states, idx))

    bob_css = """
      image{image-rendering:pixelated;image-rendering:crisp-edges;}
      @keyframes gun-u-bob{
        0%  {transform:translate(0px,0px);}
        25% {transform:translate(-6px,4px);}
        50% {transform:translate(0px,7px);}
        75% {transform:translate(6px,4px);}
        100%{transform:translate(0px,0px);}
      }
      .gun-wrap{animation:gun-u-bob 1.1s ease-in-out infinite;}
    """

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="466" viewBox="0 0 320 196" role="img" aria-label="LANG-DOOM E1M1 — curta fluido de {int(round(total))} segundos com porta inicial, 6 linguagens no mapa, elevador e tela final de fase">
  <!-- duration: {total:.2f}s | frames: {len(frames)} -->
  <style>
    {bob_css}
    {gun_css}
    {cat_css}
    {''.join(ammo_css)}
    {''.join(arms_css)}
    {''.join(world_css)}
  </style>
  <defs>
    <clipPath id="vpClip"><rect x="0" y="0" width="320" height="152"/></clipPath>
    <clipPath id="cardClip"><rect x="0" y="0" width="320" height="196" rx="4"/></clipPath>
  </defs>

  <g clip-path="url(#cardClip)">
    <g clip-path="url(#vpClip)">
      {''.join(world_imgs)}
      <g class="g-show">
        <g class="gun-wrap">
          <image class="g-idle" href="{gun_idle}" x="86" y="62" width="148" height="92"/>
          <image class="g-fire" href="{gun_fire}" x="86" y="62" width="148" height="92"/>
          <image class="g-p1"   href="{gun_p1}"   x="86" y="62" width="148" height="92"/>
          <image class="g-p2"   href="{gun_p2}"   x="86" y="62" width="148" height="92"/>
        </g>
      </g>
    </g>

    <image href="{hud_uri}" x="0" y="152" width="320" height="44"/>
    {''.join(ammo_imgs)}
    {''.join(arms_imgs)}

    <image href="{CAT_IDLE}" x="148" y="156" width="30" height="36"/>
    <image class="c-left"  href="{CAT_LEFT}"  x="148" y="156" width="30" height="36"/>
    <image class="c-right" href="{CAT_RIGHT}" x="148" y="156" width="30" height="36"/>
    <image class="c-fire"  href="{CAT_FIRE}"  x="148" y="156" width="30" height="36"/>
  </g>
  <rect x="0.5" y="0.5" width="319" height="195" rx="4" fill="none" stroke="#30363D" stroke-width="1"/>
</svg>
'''


def main() -> int:
    out_dir = Path(os.environ.get("OUTPUT_DIR", "assets"))
    out_dir.mkdir(parents=True, exist_ok=True)
    sig_file = out_dir / ".languages.sig"

    if "--from-json" in sys.argv:
        idx = sys.argv.index("--from-json")
        payload = json.loads(Path(sys.argv[idx + 1]).read_text(encoding="utf-8"))
        totals = {k: int(v) for k, v in payload["totals"].items() if k not in EXCLUDED_LANGUAGES}
        grand = sum(totals.values())
        ordered = sorted(totals.items(), key=lambda x: x[1], reverse=True)[:6]
        items = [(k, (v / grand) * 100.0) for k, v in ordered]
    elif sig_file.exists():
        raw = json.loads(sig_file.read_text(encoding="utf-8"))
        items = [(k, float(p)) for k, p in raw if k != "Outras"][:6]
    else:
        print("Nenhuma fonte de linguagens encontrada.", file=sys.stderr)
        return 1

    svg = build_doom_svg(items)
    out_path = out_dir / "doom-languages.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"Gerado {out_path} ({out_path.stat().st_size} bytes) com {len(items)} linguagens.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
