#!/usr/bin/env python3
"""
LANG-DOOM v3 — Raycaster 2D real com inimigos em espaço 3D (Z-buffer),
escopeta pump-action estilo Doom (1993), gato de capacete pixelado da foto
real (com sorriso maníaco ao atirar) e RNG diário.

100% procedural em Python 3 stdlib (zero pip install no CI, zero JS no SVG).
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import math
import os
import random
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Importa retratos pixel-art 32x38 pré-gerados localmente (sem depender de PIL no CI)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cat_sprites import CAT_FIRE, CAT_IDLE, CAT_LEFT, CAT_RIGHT

EXCLUDED_LANGUAGES = {
    "PowerShell",
    "Shell",
    "Batchfile",
    "Makefile",
    "CMake",
    "Dockerfile",
    "Mako",
    "PLpgSQL",
    "TSQL",
    "Procfile",
    "TeX",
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
    "Dart": "DART",
    "Java": "JAVA",
    "C#": "C#",
    "Python": "PY",
    "TypeScript": "TS",
    "JavaScript": "JS",
    "HTML": "HTML",
    "CSS": "CSS",
    "C++": "CPP",
    "Kotlin": "KT",
    "Go": "GO",
    "Rust": "RS",
    "PHP": "PHP",
}


# ---------------------------------------------------------------------------
# Encoders PNG puros (RGB / RGBA)
# ---------------------------------------------------------------------------
def _png_chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def encode_png_rgb(w: int, h: int, pixels: bytearray) -> str:
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _png_chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def encode_png_rgba(w: int, h: int, pixels: bytearray) -> str:
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _png_chunk(b"IEND", b"")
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
# Sprites pixel-art 16x16 das linguagens (renderizados NO espaço 3D com Z-buffer!)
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
    """Retorna matriz 16x16 RGBA (None = transparente) representando o inimigo/logo."""
    S = 16
    spr: List[List[Optional[Tuple[int, int, int]]]] = [[None] * S for _ in range(S)]
    bg = hex_rgb(LANGUAGE_COLORS.get(lang, "#EF4444"))
    border = (min(255, bg[0] + 65), min(255, bg[1] + 65), min(255, bg[2] + 65))

    def fill_rect(x0, y0, x1, y1, col):
        for y in range(max(0, y0), min(S, y1)):
            for x in range(max(0, x0), min(S, x1)):
                spr[y][x] = col

    def draw_glyph(ch, ox, oy, col):
        g = MINI_GLYPHS.get(ch)
        if not g:
            return
        for ry, row in enumerate(g):
            for rx, b in enumerate(row):
                if b == "1" and 0 <= oy + ry < S and 0 <= ox + rx < S:
                    spr[oy + ry][ox + rx] = col

    # Fundo quadrado pixel-art arredondado com moldura brilhante
    fill_rect(1, 0, 15, 16, border)
    fill_rect(0, 1, 16, 15, border)
    if lang == "Dart":
        fill_rect(1, 1, 15, 15, (1, 36, 61))
        for y in range(3, 13):
            for x in range(3, 13):
                if (x + y >= 10) and (x - y <= 5) and (y - x <= 5):
                    spr[y][x] = (64, 196, 255) if (x + y <= 15 and y <= 8) else (1, 117, 194)
    elif lang == "Java":
        fill_rect(1, 1, 15, 15, (250, 240, 224))
        # Xícara laranja
        fill_rect(4, 8, 11, 13, (231, 111, 0))
        fill_rect(5, 13, 10, 14, (190, 84, 0))
        spr[9][11] = spr[10][12] = spr[11][12] = spr[12][11] = (231, 111, 0)
        # Vapor azul
        for vx, vy in [(6, 6), (5, 5), (6, 4), (9, 6), (8, 5), (9, 4)]:
            spr[vy][vx] = (37, 99, 235)
    elif lang == "C#":
        fill_rect(1, 1, 15, 15, (104, 33, 122))
        draw_glyph("C", 3, 5, (255, 255, 255))
        draw_glyph("#", 9, 5, (240, 220, 255))
    elif lang == "Python":
        fill_rect(1, 1, 15, 15, (18, 24, 38))
        # Cobra azul em cima
        fill_rect(5, 2, 11, 6, (55, 118, 171))
        fill_rect(3, 5, 9, 8, (55, 118, 171))
        spr[3][6] = (255, 255, 255)
        # Cobra amarela embaixo
        fill_rect(5, 10, 11, 14, (255, 212, 59))
        fill_rect(7, 8, 13, 11, (255, 212, 59))
        spr[12][9] = (18, 24, 38)
    elif lang == "TypeScript":
        fill_rect(1, 1, 15, 15, (49, 120, 198))
        draw_glyph("T", 4, 8, (255, 255, 255))
        draw_glyph("S", 9, 8, (255, 255, 255))
    elif lang == "JavaScript":
        fill_rect(1, 1, 15, 15, (240, 219, 79))
        draw_glyph("J", 5, 8, (24, 24, 27))
        draw_glyph("S", 10, 8, (24, 24, 27))
    elif lang == "HTML":
        fill_rect(1, 1, 15, 15, (227, 79, 38))
        draw_glyph("H", 6, 5, (255, 255, 255))
    elif lang == "CSS":
        fill_rect(1, 1, 15, 15, (41, 101, 241))
        draw_glyph("C", 6, 5, (255, 255, 255))
    else:
        fill_rect(1, 1, 15, 15, bg)
        draw_glyph(lang[0].upper(), 6, 5, (255, 255, 255))

    return spr


# ---------------------------------------------------------------------------
# Texturas de parede 32x32
# ---------------------------------------------------------------------------
TEX_SIZE = 32


def build_textures() -> Dict[int, List[Tuple[int, int, int]]]:
    tex: Dict[int, List[Tuple[int, int, int]]] = {}
    for tid in (1, 2, 3, 4, 5, 6):
        arr: List[Tuple[int, int, int]] = []
        for y in range(TEX_SIZE):
            for x in range(TEX_SIZE):
                n = (hash2(x, y, tid * 31) - 128) * 0.14
                if tid == 1:
                    seam = x in (0, 15, 31) or y in (0, 6, 25, 31)
                    if y >= 26:
                        r, g, b = 88 + n, 72 + n, 58 + n
                    elif seam:
                        r, g, b = 52 + n, 56 + n, 60 + n
                    else:
                        riv = -18 if (x in (2, 13, 17, 29) and y in (8, 23)) else 0
                        r, g, b = 122 + n + riv, 126 + n + riv, 130 + n + riv
                elif tid == 2:
                    if x in (0, 31) or y in (0, 31):
                        r, g, b = 34, 36, 38
                    elif 5 <= y <= 8 and x % 3 != 0 and 3 <= x <= 20:
                        r, g, b = (34, 210, 96) if hash2(x, y, 9) > 90 else (20, 64, 38)
                    elif 12 <= y <= 17 and 3 <= x <= 15:
                        r, g, b = (56, 132, 248) if (x + y) % 2 == 0 else (28, 60, 138)
                    elif 12 <= y <= 17 and 18 <= x <= 28:
                        r, g, b = (210, 218, 210) if y % 2 == 0 else (80, 90, 84)
                    elif 21 <= y <= 24 and 4 <= x <= 26:
                        r, g, b = (232, 56, 48) if hash2(x, y, 17) > 130 else (88, 22, 20)
                    else:
                        r, g, b = 62 + n, 64 + n, 68 + n
                elif tid == 3:
                    row = y // 8
                    off = 8 if row % 2 else 0
                    bx = (x + off) % 16
                    by = y % 8
                    if bx == 0 or by == 0:
                        r, g, b = 34 + n * 0.4, 36 + n * 0.4, 30 + n * 0.4
                    elif hash2(x // 2, y // 2, 99) > 175 and y > 10:
                        r, g, b = 56 + n, 88 + n, 44 + n
                    else:
                        r, g, b = 122 + n, 108 + n, 92 + n
                elif tid == 4:
                    if y < 5 or y > 26 or x < 3 or x > 28 or x in (15, 16):
                        r, g, b = 82 + n, 84 + n, 88 + n
                        if y in (5, 26) or x in (3, 28):
                            r, g, b = 46, 48, 52
                    else:
                        ridge = 15 + int(4 * math.sin(x * 0.42) + 2 * math.cos(x * 0.9))
                        if y < ridge:
                            t = y / max(1, ridge)
                            r, g, b = 148 + t * 54, 164 + t * 44, 182 + t * 28
                        else:
                            r, g, b = 72 + n, 64 + n, 58 + n
                elif tid == 5:
                    if 22 <= y <= 27:
                        stripe = ((x + y) // 4) % 2 == 0
                        r, g, b = (224, 180, 32) if stripe else (24, 24, 26)
                    elif 6 <= y <= 10 and 6 <= x <= 25:
                        r, g, b = 220, 42, 36
                    elif x in (0, 15, 16, 31) or y in (0, 31):
                        r, g, b = 28, 28, 30
                    else:
                        r, g, b = 74 + n, 72 + n, 76 + n
                else:
                    if x in (0, 31) or y in (0, 31):
                        r, g, b = 28, 28, 30
                    elif x in (3, 28) and y % 8 == 3:
                        r, g, b = 165, 165, 170
                    elif 12 <= y <= 18 and 13 <= x <= 18:
                        r, g, b = 235, 58, 42
                    else:
                        r, g, b = 96 + n, 92 + n, 88 + n
                arr.append((int(clamp(r / 255.0) * 255), int(clamp(g / 255.0) * 255), int(clamp(b / 255.0) * 255)))
        tex[tid] = arr
    return tex


# ---------------------------------------------------------------------------
# Mapa 2D conectado (4 salas E1M1)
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

BASE_WAYPOINTS: List[Tuple[float, float]] = [
    (2.4, 2.1),   # 0: Hangar
    (5.2, 2.7),   # 1: Saída Hangar
    (8.6, 2.0),   # 2: Corredor Norte
    (11.6, 2.8),  # 3: Canto Nordeste
    (10.0, 5.2),  # 4: Entrada Nukage
    (9.5, 8.2),   # 5: Passarela Nukage
    (12.2, 8.6),  # 6: Saída (Exit)
    (10.0, 10.2), # 7: Volta Nukage
    (5.8, 9.6),   # 8: Entrada Computadores
    (3.2, 8.2),   # 9: Sala de Computadores
    (3.4, 5.2),   # 10: Subindo pro Hangar
]

# 6 pontos reais dentro do mapa onde os inimigos aguardam o jogador passar!
ENEMY_SPAWNS: List[Tuple[float, float]] = [
    (4.6, 2.2),   # Hangar (próximo ao janelão)
    (8.5, 2.1),   # Corredor Norte (atrás da quina!)
    (11.3, 3.6),  # Canto Nordeste
    (9.5, 7.9),   # No meio da passarela Nukage
    (12.0, 8.6),  # Guardando a parede Exit
    (3.4, 8.2),   # Sala de Computadores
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


def sample_closed_path(waypoints: List[Tuple[float, float]], num_frames: int) -> List[Tuple[float, float, float]]:
    m = len(waypoints)
    pts: List[Tuple[float, float]] = []
    for i in range(num_frames):
        u = (i / num_frames) * m
        seg = int(u) % m
        t = u - int(u)
        p0, p1, p2, p3 = waypoints[(seg - 1) % m], waypoints[seg], waypoints[(seg + 1) % m], waypoints[(seg + 2) % m]
        t2, t3 = t * t, t * t * t
        x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
        y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
        mx, my = int(x), int(y)
        if not (0 <= my < len(WORLD_MAP) and 0 <= mx < len(WORLD_MAP[0]) and WORLD_MAP[my][mx] == 0):
            x = p1[0] * (1 - t) + p2[0] * t
            y = p1[1] * (1 - t) + p2[1] * t
        pts.append((x, y))

    out: List[Tuple[float, float, float]] = []
    look = 3
    for i in range(num_frames):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + look) % num_frames]
        out.append((x0, y0, math.atan2(y1 - y0, x1 - x0)))
    return out


# ---------------------------------------------------------------------------
# Renderizador 3D DDA + Z-Buffer + Billboards reais das linguagens!
# ---------------------------------------------------------------------------
def render_world_frame(
    px: float,
    py: float,
    angle: float,
    frame_idx: int,
    bob_y: float,
    textures: Dict[int, List[Tuple[int, int, int]]],
    enemies: List[dict],
    flash_active: bool,
) -> str:
    w, h = 160, 76
    buf = bytearray(w * h * 3)
    zbuffer = [999.0] * w
    dir_x = math.cos(angle)
    dir_y = math.sin(angle)
    plane_x = -dir_y * 0.66
    plane_y = dir_x * 0.66
    horizon = int(h / 2 + bob_y)
    map_h = len(WORLD_MAP)
    map_w = len(WORLD_MAP[0])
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
                tx = int(fx * 16) % 16
                ty = int(fy * 16) % 16
                n = (hash2(tx, ty, 21) - 128) * 0.12
                if ft == 2:
                    pulse = int(18 * math.sin((fx + fy) * 3.0 + frame_idx * 0.45))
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
                tx = int(fx * 16) % 16
                ty = int(fy * 16) % 16
                if 5 <= tx <= 10 and 5 <= ty <= 10 and (int(fx) + int(fy)) % 2 == 0:
                    r, g, b = 232, 228, 198
                    s = clamp(shade + 0.35, 0.35, 1.10)
                else:
                    n = (hash2(tx, ty, 33) - 128) * 0.14
                    edge = -18 if (tx == 0 or ty == 0) else 0
                    r, g, b = 68 + n + edge, 66 + n + edge, 62 + n + edge
                    s = shade
            bi = row_off + x * 3
            rr, gg, bb = r * s, g * s, b * s
            if flash_active:
                rr += 24; gg += 18; bb -= 6
            buf[bi] = (max(0, min(255, int(rr))) // 8) * 8
            buf[bi + 1] = (max(0, min(255, int(gg))) // 8) * 8
            buf[bi + 2] = (max(0, min(255, int(bb))) // 8) * 8
            fx += step_x
            fy += step_y

    # 2. Paredes via DDA Raycasting + preenchimento do Z-buffer!
    for x in range(w):
        cam_x = 2.0 * x / w - 1.0
        ray_dx = dir_x + plane_x * cam_x
        ray_dy = dir_y + plane_y * cam_x
        map_x = int(px)
        map_y = int(py)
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

        hit = 0
        side = 0
        for _ in range(28):
            if side_dx < side_dy:
                side_dx += delta_x
                map_x += step_x
                side = 0
            else:
                side_dy += delta_y
                map_y += step_y
                side = 1
            if not (0 <= map_y < map_h and 0 <= map_x < map_w):
                hit = 3
                break
            cell = WORLD_MAP[map_y][map_x]
            if cell > 0:
                hit = cell
                break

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

    # 3. Sprites 3D das linguagens ordenados do mais longe para o mais perto (Z-buffer REAL!)
    inv_det = 1.0 / (plane_x * dir_y - dir_x * plane_y)
    drawable = []
    for e in enemies:
        state = e["state"]  # "alive", "hit", "dying1", "dying2", "dead"
        if state == "dead":
            continue
        dx = e["x"] - px
        dy = e["y"] - py
        dist2 = dx * dx + dy * dy
        drawable.append((dist2, e, dx, dy))
    drawable.sort(key=lambda t: t[0], reverse=True)

    for dist2, e, dx, dy in drawable:
        tx = inv_det * (dir_y * dx - dir_x * dy)
        ty = inv_det * (-plane_y * dx + plane_x * dy)
        if ty <= 0.25 or ty > 10.0:
            continue
        screen_x = int((w / 2) * (1 + tx / ty))
        state = e["state"]
        # Leve flutuação enquanto vivo; cai/estilhaça quando abatido!
        hover = int(math.sin(frame_idx * 0.55 + e["phase"]) * (2.0 / max(1.0, ty))) if state == "alive" else 0
        spr_h = int(abs(h / ty) * 0.62)
        spr_w = spr_h
        if spr_h < 3:
            continue
        center_y = horizon - int(spr_h * 0.14) + hover
        if state == "dying1":
            center_y += 2
        elif state == "dying2":
            spr_h = max(3, int(spr_h * 0.45))
            center_y += int(abs(h / ty) * 0.28)

        y0 = max(0, center_y - spr_h // 2)
        y1 = min(h - 1, center_y + spr_h // 2)
        x0 = max(0, screen_x - spr_w // 2)
        x1 = min(w - 1, screen_x + spr_w // 2)

        shade = clamp(1.18 - (ty / 8.0) + flash_boost, 0.20, 1.10)
        spr = e["sprite"]

        # Barra de vida vermelha em cima do inimigo vivo!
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
                continue  # OCULTADO ATRÁS DA PAREDE OU PILAR!!
            u = int(((sx - (screen_x - spr_w // 2)) / max(1, spr_w)) * 16)
            if not (0 <= u < 16):
                continue
            for sy in range(y0, y1 + 1):
                v = int(((sy - (center_y - spr_h // 2)) / max(1, spr_h)) * 16)
                if not (0 <= v < 16):
                    continue
                col = spr[v][u]
                if col is None:
                    continue
                bi = (sy * w + sx) * 3
                if state == "hit":
                    # Flash branco misturado à cor original (mantém o logo legível no impacto!)
                    buf[bi] = min(255, int(col[0] * 0.35 + 175))
                    buf[bi + 1] = min(255, int(col[1] * 0.35 + 170))
                    buf[bi + 2] = min(255, int(col[2] * 0.35 + 150))
                elif state == "dying1":
                    # Estilhaça com buracos transparentes reais (mostra a sala atrás!)
                    if hash2(u, v, frame_idx * 7 + 13) > 135:
                        continue
                    if (u + v + frame_idx) % 2 == 0:
                        buf[bi], buf[bi + 1], buf[bi + 2] = 248, 176, 40
                    else:
                        buf[bi], buf[bi + 1], buf[bi + 2] = 232, 56, 32
                elif state == "dying2":
                    if hash2(u, v, frame_idx * 11 + 29) > 95:
                        continue
                    buf[bi] = (int(col[0] * 0.45) // 8) * 8
                    buf[bi + 1] = (int(col[1] * 0.25) // 8) * 8
                    buf[bi + 2] = (int(col[2] * 0.25) // 8) * 8
                else:
                    buf[bi] = (max(0, min(255, int(col[0] * shade))) // 8) * 8
                    buf[bi + 1] = (max(0, min(255, int(col[1] * shade))) // 8) * 8
                    buf[bi + 2] = (max(0, min(255, int(col[2] * shade))) // 8) * 8

        # Partículas de explosão pixelada voando ao redor no frame de hit/dying1!
        if state in ("hit", "dying1"):
            rad = int(spr_w * (0.65 if state == "hit" else 0.95))
            for pi in range(10):
                ang = (pi / 10.0) * math.pi * 2.0 + frame_idx * 0.4
                px_e = int(screen_x + math.cos(ang) * rad * (0.55 + (pi % 3) * 0.22))
                py_e = int(center_y + math.sin(ang) * rad * 0.72)
                pcol = (248, 240, 120) if pi % 3 == 0 else ((248, 112, 24) if pi % 3 == 1 else (232, 40, 32))
                for dy_p in (0, 1):
                    for dx_p in (0, 1):
                        xx, yy = px_e + dx_p, py_e + dy_p
                        if 0 <= xx < w and 0 <= yy < h and ty - 0.1 < zbuffer[xx]:
                            bi = (yy * w + xx) * 3
                            buf[bi], buf[bi + 1], buf[bi + 2] = pcol

    return encode_png_rgb(w, h, buf)


# ---------------------------------------------------------------------------
# Escopeta Clássica DOOM (1993) — larga, robusta, cano achatado + madeira + mãos!
# ---------------------------------------------------------------------------
def render_doom_shotgun(state: str) -> str:
    w, h = 148, 92
    buf = bytearray(w * h * 4)

    # Muzzle flash clássico do Doom (vertical em gota/chama amarela-laranja-branca!)
    if state == "fire":
        cx, cy = 74, 24
        for y in range(2, 48):
            for x in range(44, 104):
                dx = (x - cx) * 1.1
                dy = (y - cy) * 0.85
                # Formato chama vertical pontuda em cima + alargada na boca do cano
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

    # Cinemática de disparo e pump inclinado (clássico reload do Doom 1993!)
    tilt = 0.0
    x_off = 0.0
    y_off = 0.0
    if state == "fire":
        y_off = 5.0
    elif state == "pump1":
        tilt = -0.34
        x_off = -4.0
        y_off = 4.0
    elif state == "pump2":
        tilt = -0.18
        x_off = -2.0
        y_off = 6.0

    def paint(x0: int, y0: int, r: float, g: float, b: float) -> None:
        rx, ry = x0 - 74.0, y0 - 82.0
        nx = rx * math.cos(tilt) - ry * math.sin(tilt) + 74.0 + x_off
        ny = rx * math.sin(tilt) + ry * math.cos(tilt) + 82.0 + y_off
        set_rgba(buf, w, h, int(round(nx)), int(round(ny)), r, g, b)
        if tilt != 0.0:
            set_rgba(buf, w, h, int(round(nx)) + 1, int(round(ny)), r, g, b)

    # 1. Cano curto, LARGO e robusto (não um cone fino!) — aço grafite azulado com brilho cilíndrico
    for y in range(34, 62):
        # Largura mais paralela (autêntico da combat shotgun de 1993!)
        half = 10 + int((y - 34) * 0.16)
        for x in range(74 - half, 74 + half + 1):
            nx = (x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 405) - 128) * 0.12
            # Shading suave de aço escuro no estilo sprites da id Software
            if abs(nx) > 0.88:
                r, g, b = 18, 20, 22
            elif -0.30 < nx < 0.22:
                r, g, b = 166 + n, 170 + n, 178 + n  # brilho dorsal metálico
            elif -0.60 < nx < 0.55:
                r, g, b = 108 + n, 112 + n, 118 + n
            else:
                r, g, b = 62 + n, 64 + n, 70 + n
            # Reflexo quente laranja no disparo
            if state == "fire" and y < 52:
                r += 42; g += 18; b -= 12
            # Pequeno relevo central na boca
            if abs(nx) < 0.08 and y < 44:
                r -= 20; g -= 20; b -= 18
            paint(x, y, r, g, b)

    # Anel horizontal espesso / boca chata do cano + massa de mira escura
    for x in range(63, 86):
        paint(x, 34, 48, 50, 56)
        paint(x, 35, 186, 188, 196)
        paint(x, 36, 36, 38, 42)
    for y in range(31, 34):
        for x in range(72, 77):
            paint(x, y, 52, 54, 58)
    paint(74, 30, 210, 212, 220)

    # 2. Telha / bomba (forend) de madeira nogueira ranhurada larga e marcante
    py0 = 56 if state == "pump1" else (52 if state == "pump2" else 48)
    for y in range(py0, py0 + 16):
        half = 14 + int((y - py0) * 0.14)
        for x in range(74 - half, 74 + half + 1):
            nx = abs(x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 503) - 128) * 0.16
            if nx > 0.90:
                paint(x, y, 22, 16, 12)
                continue
            groove = -28 if (y % 3 == 0) else 10
            sh = 1.0 - nx * 0.38
            paint(x, y, (118 + groove + n) * sh, (76 + groove * 0.7 + n) * sh, (42 + groove * 0.5 + n) * sh)

    # 3. Corpo / receptor largo + coronha de madeira escura descendo até a barra
    for y in range(62, 92):
        half = 16 + int((y - 62) * 0.60)
        for x in range(74 - half, 74 + half + 1):
            nx = (x - 74.0) / max(1.0, half)
            n = (hash2(x, y, 601) - 128) * 0.12
            if abs(nx) > 0.90:
                paint(x, y, 18, 16, 16)
            elif abs(nx) < 0.42:
                # Trilho/receptor central de aço pesado
                sh = 1.0 - abs(nx) * 0.42
                paint(x, y, (118 + n) * sh, (118 + n) * sh, (124 + n) * sh)
            else:
                # Laterais da coronha em madeira/couro escuro
                sh = 1.0 - abs(nx) * 0.32
                paint(x, y, (92 + n) * sh, (64 + n) * sh, (44 + n) * sh)

    # 4. Mãos / luvas arredondadas clássicas abraçando a escopeta sem blocos quadrados!
    # Esquerda (punho curvo segurando a telha do pump por baixo)
    hy0 = py0 + 10
    for y in range(hy0, 92):
        progress = (y - hy0) / max(1.0, 92 - hy0)
        # Curva orgânica arredondada
        cx_l = 58 - progress * 8
        rx_l = 9 + math.sin(min(1.0, progress * 1.4) * math.pi / 2) * 7
        for x in range(int(cx_l - rx_l), int(cx_l + rx_l) + 1):
            dx_n = abs(x - cx_l) / max(1.0, rx_l)
            n = (hash2(x, y, 619) - 128) * 0.14
            if dx_n > 0.88 or (y == hy0 and dx_n > 0.5):
                paint(x, y, 22, 16, 14)
            elif y < hy0 + 9:
                # Dedos curvos cor de pele sombreados
                sh = 1.0 - dx_n * 0.36
                kn = -20 if ((x % 4 == 0) and y < hy0 + 6) else 0
                paint(x, y, (198 + n + kn) * sh, (148 + n + kn) * sh, (112 + n + kn) * sh)
            else:
                sh = 1.0 - dx_n * 0.35
                paint(x, y, (90 + n) * sh, (66 + n) * sh, (50 + n) * sh)

    # Direita (luva arredondada apoiando a base da coronha)
    hy_r = 70
    for y in range(hy_r, 92):
        progress = (y - hy_r) / max(1.0, 92 - hy_r)
        cx_r = 90 + progress * 6
        rx_r = 7 + math.sin(min(1.0, progress * 1.4) * math.pi / 2) * 6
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

    # 5. Cartucho vermelho e latão ejetando para a direita durante o pump!
    if state == "pump1":
        for cy in range(32, 38):
            for cx in range(96, 106):
                set_rgba(buf, w, h, cx, cy, *(228, 192, 68) if cx < 99 else (218, 36, 36))
        set_rgba(buf, w, h, 98, 31, 255, 244, 152)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# HUD STBAR 320x44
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
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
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
        col = idx % 3
        row = idx // 3
        ax = 111 + col * 11
        ay = 6 + row * 12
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
# Simulação completa da run com inimigos no mapa 3D e detecção de disparo!
# ---------------------------------------------------------------------------
def build_doom_svg(top_hud: List[Tuple[str, float]], targets_ranked: List[Tuple[str, float]], rng_seed: str) -> str:
    rng = random.Random(rng_seed)

    # RNG diário: ponto inicial, direção e ordem dos inimigos nas 6 salas!
    shift = rng.randrange(len(BASE_WAYPOINTS))
    waypoints = BASE_WAYPOINTS[shift:] + BASE_WAYPOINTS[:shift]
    if rng.random() < 0.5:
        waypoints = list(reversed(waypoints))

    spawns = list(ENEMY_SPAWNS)
    rng.shuffle(spawns)
    encounter = list(targets_ranked)
    rng.shuffle(encounter)

    enemies = []
    for i, (lang, pct) in enumerate(encounter):
        sx, sy = spawns[i % len(spawns)]
        enemies.append({
            "id": i,
            "lang": lang,
            "pct": pct,
            "x": sx,
            "y": sy,
            "phase": rng.random() * 6.28,
            "sprite": make_lang_sprite(lang),
            "state": "alive",
            "hit_frame": None,
        })

    num_frames = 96
    total = 14.4  # ~6.7 FPS realistas
    textures = build_textures()
    path_samples = sample_closed_path(waypoints, num_frames)

    # Rastreamento do estado da escopeta, gato, munição e inimigos por frame!
    ammo = rng.randint(52, 96)
    cooldown = 0
    world_imgs: List[str] = []
    world_css: List[str] = []
    frame_gun_state: List[str] = []
    frame_cat_state: List[str] = []
    frame_ammo: List[int] = []
    frame_arms: List[int] = []
    last_arms = 0
    f_step = 100.0 / num_frames

    for fi, (px, py, ang) in enumerate(path_samples):
        dir_x, dir_y = math.cos(ang), math.sin(ang)
        plane_x, plane_y = -dir_y * 0.66, dir_x * 0.66
        inv_det = 1.0 / (plane_x * dir_y - dir_x * plane_y)

        # Atualiza inimigos atingidos anteriormente
        for e in enemies:
            if e["hit_frame"] is not None:
                dt_f = fi - e["hit_frame"]
                if dt_f == 0:
                    e["state"] = "hit"
                elif dt_f in (1, 2):
                    e["state"] = "dying1"
                elif dt_f in (3, 4):
                    e["state"] = "dying2"
                else:
                    e["state"] = "dead"

        # Dispara automaticamente se um inimigo vivo estiver na mira e próximo!
        fired_now = False
        if cooldown == 0:
            best = None
            for e in enemies:
                if e["state"] != "alive":
                    continue
                dx, dy = e["x"] - px, e["y"] - py
                ty = inv_det * (-plane_y * dx + plane_x * dy)
                tx = inv_det * (dir_y * dx - dir_x * dy)
                if 1.7 < ty < 4.5:
                    screen_x = (160 / 2) * (1 + tx / ty)
                    if abs(screen_x - 80) <= 32:
                        if best is None or ty < best[0]:
                            best = (ty, e)
            if best is not None:
                target_e = best[1]
                target_e["hit_frame"] = fi
                target_e["state"] = "hit"
                fired_now = True
                ammo = max(1, ammo - 1)
                last_arms = target_e["id"]
                cooldown = 5  # fire (1) + pump1 (2) + pump2 (2)

        # Estado da escopeta neste frame
        if fired_now:
            g_state = "fire"
        elif cooldown in (4, 3):
            g_state = "pump1"
        elif cooldown in (2, 1):
            g_state = "pump2"
        else:
            g_state = "idle"

        # Estado do gato neste frame (sorriso maníaco no disparo + pump, senão olhando pros lados!)
        if fired_now or cooldown >= 2:
            c_state = "fire"
        elif (fi // 12) % 4 == 0:
            c_state = "left"
        elif (fi // 12) % 4 == 2:
            c_state = "right"
        else:
            c_state = "idle"

        bob = math.sin(fi * 0.68) * 1.8
        uri = render_world_frame(px, py, ang, fi, bob, textures, enemies, fired_now)
        ws = fi * f_step
        we = (fi + 1) * f_step
        world_imgs.append(f'<image class="wf-{fi}" href="{uri}" x="0" y="0" width="320" height="152" preserveAspectRatio="none"/>')
        world_css.append(
            f'@keyframes wf-{fi}{{0%,{max(0.0, ws - 0.01):.2f}%{{opacity:0;}}{ws:.2f}%,{we:.2f}%{{opacity:1;}}{min(100.0, we + 0.01):.2f}%,100%{{opacity:0;}}}}'
            f'.wf-{fi}{{animation:wf-{fi} {total:.2f}s step-end infinite;}}'
        )

        frame_gun_state.append(g_state)
        frame_cat_state.append(c_state)
        frame_ammo.append(ammo)
        frame_arms.append(last_arms)
        if cooldown > 0:
            cooldown -= 1

    # Gera CSS compacto por intervalo contíguo para cada camada (gun, cat, ammo, arms)!
    def intervals_css(cls: str, values: List[str], match_val: str) -> str:
        stops = []
        i = 0
        while i < len(values):
            if values[i] == match_val:
                j = i
                while j + 1 < len(values) and values[j + 1] == match_val:
                    j += 1
                s = i * f_step
                e = (j + 1) * f_step
                if s > 0:
                    stops.append(f"{max(0.0, s - 0.01):.2f}%{{opacity:0;}}")
                stops.append(f"{s:.2f}%,{e:.2f}%{{opacity:1;}}")
                if e < 100.0:
                    stops.append(f"{min(100.0, e + 0.01):.2f}%{{opacity:0;}}")
                i = j + 1
            else:
                i += 1
        if not stops:
            return f".{cls}{{opacity:0;}}"
        base0 = "0%{opacity:1;}" if values[0] == match_val else "0%{opacity:0;}"
        end100 = "100%{opacity:1;}" if values[-1] == match_val else "100%{opacity:0;}"
        return f"@keyframes {cls}{{{base0}{''.join(stops)}{end100}}}.{cls}{{animation:{cls} {total:.2f}s step-end infinite;}}"

    gun_idle = render_doom_shotgun("idle")
    gun_fire = render_doom_shotgun("fire")
    gun_p1 = render_doom_shotgun("pump1")
    gun_p2 = render_doom_shotgun("pump2")
    hud_uri = render_hud_base(top_hud[:4])

    gun_state_css = (
        intervals_css("g-idle", frame_gun_state, "idle")
        + intervals_css("g-fire", frame_gun_state, "fire")
        + intervals_css("g-p1", frame_gun_state, "pump1")
        + intervals_css("g-p2", frame_gun_state, "pump2")
    )
    cat_state_css = (
        intervals_css("c-left", frame_cat_state, "left")
        + intervals_css("c-right", frame_cat_state, "right")
        + intervals_css("c-fire", frame_cat_state, "fire")
    )

    unique_ammo = sorted(set(frame_ammo), reverse=True)
    ammo_imgs = []
    ammo_css = []
    for av in unique_ammo:
        cls = f"am-{av}"
        ammo_imgs.append(f'<image class="{cls}" href="{render_red_number_png(str(av))}" x="3" y="158" width="44" height="18"/>')
        ammo_css.append(intervals_css(cls, [str(v) for v in frame_ammo], str(av)))

    arms_imgs = []
    arms_css = []
    for idx in range(len(encounter)):
        cls = f"ar-{idx}"
        col, row = idx % 3, idx // 3
        ax, ay = 111 + col * 11, 158 + row * 12
        arms_imgs.append(
            f'<g class="{cls}">'
            f'<rect x="{ax}" y="{ay}" width="10" height="10" fill="#7F1D1D" fill-opacity="0.72" stroke="#FDE047" stroke-width="0.9"/>'
            f'<text x="{ax + 5}" y="{ay + 7.6}" text-anchor="middle" font-family="Courier New,monospace" font-size="6.8" font-weight="900" fill="#FDE047">{idx + 1}</text>'
            f'</g>'
        )
        arms_css.append(intervals_css(cls, [str(v) for v in frame_arms], str(idx)))

    bob_css = """
      image{image-rendering:pixelated;image-rendering:crisp-edges;}
      @keyframes gun-u-bob{
        0%  {transform:translate(0px,0px);}
        12% {transform:translate(-8px,4px);}
        25% {transform:translate(0px,7px);}
        38% {transform:translate(8px,4px);}
        50% {transform:translate(0px,0px);}
        62% {transform:translate(-8px,4px);}
        75% {transform:translate(0px,7px);}
        88% {transform:translate(8px,4px);}
        100%{transform:translate(0px,0px);}
      }
      .gun-wrap{animation:gun-u-bob 2.40s ease-in-out infinite;}
    """

    killed_count = sum(1 for e in enemies if e["hit_frame"] is not None)
    print(f"Inimigos atingidos no trajeto: {killed_count}/{len(enemies)} (seed={rng_seed})")

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="466" viewBox="0 0 320 196" role="img" aria-label="LANG-DOOM E1M1 — gato de capacete pixel-art percorrendo 4 salas com inimigos reais no mapa">
  <!-- run-seed: {rng_seed} | kills: {killed_count}/{len(enemies)} -->
  <style>
    {bob_css}
    {gun_state_css}
    {cat_state_css}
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
      <g class="gun-wrap">
        <image class="g-idle" href="{gun_idle}" x="86" y="62" width="148" height="92"/>
        <image class="g-fire" href="{gun_fire}" x="86" y="62" width="148" height="92"/>
        <image class="g-p1"   href="{gun_p1}"   x="86" y="62" width="148" height="92"/>
        <image class="g-p2"   href="{gun_p2}"   x="86" y="62" width="148" height="92"/>
      </g>
    </g>

    <image href="{hud_uri}" x="0" y="152" width="320" height="44"/>
    {''.join(ammo_imgs)}
    {''.join(arms_imgs)}

    <!-- Retrato pixel-art fiel ao gato de capacete enviado pelo proprietário -->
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

    rng_seed = os.environ.get("DOOM_SEED", "").strip() or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    if "--seed" in sys.argv:
        rng_seed = sys.argv[sys.argv.index("--seed") + 1]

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

    svg = build_doom_svg(items[:4], items, rng_seed)
    out_path = out_dir / "doom-languages.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"Gerado {out_path} ({out_path.stat().st_size} bytes, seed={rng_seed}) com {len(items)} linguagens.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
