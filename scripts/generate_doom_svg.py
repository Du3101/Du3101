#!/usr/bin/env python3
"""
Gera animação SVG pura (CSS @keyframes, zero JS — compatível com GitHub README)
com estética autêntica de FPS 320x200 pixel-art de 1993 (corredor em perspectiva
com texturas procedurais de pedra/musgo/tech-panel, escurecimento por distância,
arma metálica pixelada com muzzle flash flamejante, explosão de pixels e barra
HUD inferior em pedra chanfrada com fonte bitmap vermelha e rosto pixel-art).

100% procedural e original (zero sprites/WADs de terceiros, zero dependências
além da biblioteca padrão do Python 3).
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
from typing import Dict, List, Tuple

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
# Encoder PNG mínimo em Python puro (RGBA 8-bit)
# ---------------------------------------------------------------------------
def encode_png_rgba(w: int, h: int, pixels: bytearray) -> str:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)  # filter type 0
        raw.extend(pixels[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def set_px(buf: bytearray, w: int, h: int, x: int, y: int, r: int, g: int, b: int, a: int = 255) -> None:
    if 0 <= x < w and 0 <= y < h:
        i = (y * w + x) * 4
        buf[i] = max(0, min(255, r))
        buf[i + 1] = max(0, min(255, g))
        buf[i + 2] = max(0, min(255, b))
        buf[i + 3] = max(0, min(255, a))


def hash2(x: int, y: int, seed: int = 0) -> int:
    n = (x * 374761393 + y * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFF


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


# ---------------------------------------------------------------------------
# Texturas procedurais 1993 (cobblestone, tijolo/musgo, teto, tech-panel)
# ---------------------------------------------------------------------------
def tex_cobble(u: float, v: float) -> Tuple[int, int, int]:
    tx = int(u * 32) % 32
    ty = int(v * 32) % 32
    # Grade irregular de pedras
    row = ty // 8
    off = 8 if (row % 2 == 1) else 0
    bx = (tx + off) % 16
    by = ty % 8
    n = (hash2(tx, ty, 11) - 128) * 0.22
    cell_var = (hash2((tx + off) // 16, row, 23) - 128) * 0.14
    edge = 1 if (bx == 0 or by == 0) else 0
    hi = 1 if (bx == 1 or by == 1) else 0
    base = 104 + n + cell_var
    if edge:
        base -= 44
    elif hi:
        base += 16
    return (int(base), int(base - 2), int(base - 5))


def tex_ceiling(u: float, v: float) -> Tuple[int, int, int]:
    tx = int(u * 32) % 32
    ty = int(v * 32) % 32
    n = (hash2(tx, ty, 31) - 128) * 0.25
    seam = (tx % 16 == 0) or (ty % 16 == 0)
    base = 66 + n
    if seam:
        base -= 22
    return (int(base + 4), int(base), int(base - 6))


def tex_wall_brick_moss(u: float, v: float, is_left: bool) -> Tuple[int, int, int]:
    tx = int(u * 64) % 64
    ty = int(v * 64) % 64
    n = (hash2(tx, ty, 47) - 128) * 0.22

    # Painel de computador na parede esquerda perto do jogador (como imagem 1)
    if is_left and 0.14 <= u <= 0.48 and 0.14 <= v <= 0.56:
        lx = int((u - 0.14) / 0.34 * 32)
        ly = int((v - 0.14) / 0.42 * 24)
        if lx in (0, 31) or ly in (0, 23):
            return (34, 34, 36)
        base = 52 + (hash2(lx, ly, 7) - 128) * 0.10
        # Faixas de LEDs verdes/azuis/vermelhos estilo tech-base 1993
        if 4 <= ly <= 6 and lx % 3 != 0 and 3 <= lx <= 16:
            return (34, 197, 94) if hash2(lx, ly, 9) > 90 else (18, 60, 36)
        if 10 <= ly <= 13 and 4 <= lx <= 14:
            return (37, 99, 235) if (lx + ly) % 2 == 0 else (30, 58, 138)
        if 16 <= ly <= 18 and 18 <= lx <= 27:
            return (220, 38, 38) if hash2(lx, ly, 12) > 130 else (70, 20, 20)
        if 4 <= ly <= 12 and 20 <= lx <= 28:
            return (195, 205, 195) if (ly % 2 == 0) else (78, 86, 80)
        return (int(base), int(base + 2), int(base + 4))

    # Rodapé metálico marrom/cinza
    if ty > 54 or ty < 6:
        r, g, b = 78 + n, 68 + n, 58 + n
        if ty in (6, 54) or tx % 16 == 0:
            r -= 24; g -= 24; b -= 22
        return (int(r), int(g), int(b))

    # Costelas metálicas verticais
    if tx % 32 in (0, 1, 31):
        base = 64 + n
        return (int(base + 4), int(base), int(base - 4))

    # Tijolos cinza-bege com musgo/raízes marrons (mistura das refs 1 e 2)
    row = ty // 8
    off = 8 if row % 2 else 0
    bx = (tx + off) % 16
    by = ty % 8
    mortar = (bx == 0 or by == 0)
    moss_patch = hash2(tx // 3, ty // 3, 99)
    vine = hash2(tx // 2, ty // 4, 151)

    if mortar:
        return (int(34 + n * 0.4), int(36 + n * 0.4), int(30 + n * 0.4))
    if moss_patch > 175 and ty > 22:
        return (int(56 + n), int(84 + n), int(42 + n))
    if vine > 192:
        return (int(94 + n), int(64 + n), int(40 + n))

    cell = (hash2((tx + off) // 16, row, 71) - 128) * 0.16
    r = 122 + n + cell
    g = 110 + n + cell
    b = 96 + n + cell
    return (int(r), int(g), int(b))


def render_corridor_bg() -> str:
    """Renderiza corredor 320x152 em perspectiva real (ray/plane projection estilo 1993)."""
    w, h = 320, 152
    buf = bytearray(w * h * 4)
    horizon = 72.0
    cx = w / 2.0
    room_half_w = 1.65
    room_half_h = 1.05
    max_z = 8.4  # parede de fundo com porta

    for y in range(h):
        dy = y - horizon
        for x in range(w):
            dx = x - cx
            # Profundidade para piso/teto e paredes laterais
            z_floor = (room_half_h * 118.0 / abs(dy)) if abs(dy) > 0.5 else 999.0
            z_wall = (room_half_w * 150.0 / abs(dx)) if abs(dx) > 0.5 else 999.0

            z = min(z_floor, z_wall, max_z)

            if z == z_wall and z_wall < max_z:
                # Parede lateral esquerda ou direita
                u_world = z * 0.42
                v_world = 0.5 + (dy * z / (room_half_h * 118.0)) * 0.5
                r, g, b = tex_wall_brick_moss(u_world % 1.0, clamp(v_world, 0.0, 0.999), dx < 0)
            elif z == z_floor and z_floor < max_z:
                wx = dx * z / 150.0
                if dy > 0:
                    # Piso cobblestone
                    r, g, b = tex_cobble(wx * 0.48, z * 0.48)
                else:
                    # Teto com luminárias quadradas embutidas (igual ref 2)
                    gz = z % 3.0
                    if abs(wx) < 0.36 and 1.2 < gz < 1.9:
                        lx = int((wx + 0.36) / 0.72 * 10)
                        if lx in (0, 9):
                            r, g, b = (78, 66, 48)
                        elif lx % 2 == 0:
                            r, g, b = (242, 240, 210)
                        else:
                            r, g, b = (110, 108, 92)
                    else:
                        r, g, b = tex_ceiling(wx * 0.5, z * 0.5)
            else:
                # Parede do fundo com porta blindada metálica
                wx = dx * max_z / 150.0
                wy = dy * max_z / (room_half_h * 118.0)
                if -0.58 <= wx <= 0.58 and -0.45 <= wy <= 1.05:
                    # Porta metálica 1993
                    pu = int((wx + 0.58) / 1.16 * 40)
                    pv = int((wy + 0.45) / 1.50 * 44)
                    n = (hash2(pu, pv, 88) - 128) * 0.18
                    if pu in (0, 39) or pv in (0, 43) or pu == 20:
                        r, g, b = (28, 26, 26)
                    elif 6 <= pv <= 12 and (5 <= pu <= 16 or 23 <= pu <= 34):
                        r, g, b = (158, 128, 56) if (pu + pv) % 4 < 2 else (38, 34, 28)
                    elif pu % 8 == 0 or pv % 11 == 0:
                        r, g, b = (42, 38, 34)
                    else:
                        r, g, b = (82 + n, 76 + n, 70 + n)
                else:
                    r, g, b = tex_wall_brick_moss((wx * 0.35 + 0.5) % 1.0, clamp(wy * 0.5 + 0.5, 0.0, 0.999), False)

            # Escurecimento por distância autêntico de 1993 (light diminishing + leve dithering)
            dither = ((hash2(x, y, 5) / 255.0) - 0.5) * 0.045
            shade = clamp(1.18 - (z / 9.2) + dither, 0.16, 1.08)
            # Leve luz perto das luminárias do teto
            if dy < 0 and z < 3.6 and abs(dx) < 60:
                shade = clamp(shade + 0.12, 0.16, 1.15)
            # Leve vinheta lateral de profundidade
            r = int(r * shade)
            g = int(g * shade)
            b = int(b * shade)
            set_px(buf, w, h, x, y, r, g, b, 255)

    # Pequenas luzes de aviso vermelhas nos pilares laterais
    for lx in (18, 298):
        for py in range(42, 62):
            for px in range(lx, lx + 4):
                col = (240, 52, 42) if 45 <= py <= 58 and lx + 1 <= px <= lx + 2 else (95, 22, 22)
                set_px(buf, w, h, px, py, col[0], col[1], col[2], 255)

    # Molduras escuras verticais sutis nas bordas (como ref 1)
    for y in range(h):
        for x in list(range(0, 6)) + list(range(w - 6, w)):
            n = (hash2(x, y, 121) - 128) * 0.25
            base = int(42 + n)
            set_px(buf, w, h, x, y, base, base, base + 2, 255)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Arma pixel-art clássica (inspirada em shotgun/blaster 1993) + muzzle flash
# ---------------------------------------------------------------------------
def render_gun(firing: bool) -> str:
    w, h = 112, 78
    buf = bytearray(w * h * 4)

    # Muzzle flash flamejante em pixel-art (atrás/acima do cano, estilo ref 2 e 3)
    if firing:
        cx, cy = 56, 30
        for y in range(0, 48):
            for x in range(18, 94):
                dx = (x - cx) / 1.15
                dy = (y - cy) * 1.12
                ang = math.atan2(dy, dx)
                dist = math.sqrt(dx * dx + dy * dy)
                # Silhueta irregular em chamas
                spikes = 16.0 + 9.0 * math.sin(ang * 5.0 + 0.6) + 6.0 * math.cos(ang * 9.0)
                noise = (hash2(x, y, 301) / 255.0) * 6.5
                if dist < spikes + noise and y < 44:
                    ratio = dist / max(1.0, spikes + noise)
                    if ratio < 0.34:
                        set_px(buf, w, h, x, y, 255, 255, 232, 255)
                    elif ratio < 0.62:
                        set_px(buf, w, h, x, y, 255, 214, 48, 255)
                    elif ratio < 0.82:
                        set_px(buf, w, h, x, y, 240, 96, 18, 255)
                    else:
                        set_px(buf, w, h, x, y, 185, 28, 28, 255)

    # Cano metálico duplo/grosso chanfrado com shading cilíndrico real
    for y in range(28, 60):
        half = 11 + int((y - 28) * 0.28)
        for x in range(56 - half, 56 + half):
            nx = (x - 56) / max(1.0, half)
            n = (hash2(x, y, 405) - 128) * 0.14
            # Reflexo cilíndrico em 2 canos
            rib = math.cos(nx * math.pi * 2.0) * 0.5 + 0.5
            spec = 200 if abs(nx) < 0.16 else (152 if rib > 0.65 else 82)
            if abs(nx) > 0.88:
                spec = 26
            if abs(nx) < 0.05 and y < 50:
                spec = 18  # sulco central
            if firing:
                spec = min(255, spec + 36)
            r = int(spec + n + (28 if firing and y < 38 else 0))
            g = int(spec + n + (10 if firing and y < 38 else 0))
            b = int(spec + n - (18 if firing and y < 38 else 0))
            set_px(buf, w, h, x, y, r, g, b, 255)

    # Massa de mira metálica no topo
    for y in range(24, 30):
        for x in range(54, 58):
            set_px(buf, w, h, x, y, 36, 36, 40, 255)
    set_px(buf, w, h, 55, 24, 239, 68, 68, 255)
    set_px(buf, w, h, 56, 24, 239, 68, 68, 255)

    # Base/coronha e braços cinza-escuro/marrom pixel-art
    for y in range(54, 78):
        half = 24 + int((y - 54) * 0.72)
        for x in range(56 - half, 56 + half):
            n = (hash2(x, y, 509) - 128) * 0.18
            nx = abs(x - 56) / max(1.0, half)
            if y < 64 and nx < 0.78:
                # Bloco de madeira ranhurada
                groove = -20 if (y % 3 == 0) else 0
                set_px(buf, w, h, x, y, int(112 + n + groove), int(76 + n + groove), int(48 + n + groove), 255)
            elif nx > 0.74:
                # Contorno / luva escura
                set_px(buf, w, h, x, y, int(52 + n), int(50 + n), int(52 + n), 255)
            else:
                set_px(buf, w, h, x, y, int(74 + n), int(72 + n), int(76 + n), 255)
        set_px(buf, w, h, 56 - half, y, 18, 16, 16, 255)
        set_px(buf, w, h, 56 + half - 1, y, 18, 16, 16, 255)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# HUD clássico 320x44 em pedra cinza chanfrada (STBAR) + fonte bitmap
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
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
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
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(
    buf: bytearray,
    w: int,
    h: int,
    text: str,
    x: int,
    y: int,
    scale: int,
    color_top: Tuple[int, int, int],
    color_bot: Tuple[int, int, int],
    shadow: Tuple[int, int, int] = (20, 12, 12),
) -> None:
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            t = ry / 6.0
            cr = int(color_top[0] * (1 - t) + color_bot[0] * t)
            cg = int(color_top[1] * (1 - t) + color_bot[1] * t)
            cb = int(color_top[2] * (1 - t) + color_bot[2] * t)
            for rx, bit in enumerate(row):
                if bit == "1":
                    # Sombra preta 1px deslocada para baixo/direita
                    for sy in range(scale):
                        for sx in range(scale):
                            set_px(buf, w, h, cx + rx * scale + sx + 1, y + ry * scale + sy + 1, shadow[0], shadow[1], shadow[2], 255)
        for ry, row in enumerate(glyph):
            t = ry / 6.0
            cr = int(color_top[0] * (1 - t) + color_bot[0] * t)
            cg = int(color_top[1] * (1 - t) + color_bot[1] * t)
            cb = int(color_top[2] * (1 - t) + color_bot[2] * t)
            for rx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            set_px(buf, w, h, cx + rx * scale + sx, y + ry * scale + sy, cr, cg, cb, 255)
        cx += 6 * scale


def bevel_box(buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, inset: bool = False) -> None:
    tl = (36, 36, 38) if inset else (170, 170, 172)
    br = (165, 165, 168) if inset else (42, 42, 44)
    for x in range(x0, x1 + 1):
        set_px(buf, w, h, x, y0, *tl)
        set_px(buf, w, h, x, y1, *br)
    for y in range(y0, y1 + 1):
        set_px(buf, w, h, x0, y, *tl)
        set_px(buf, w, h, x1, y, *br)


def render_hud_base(top4: List[Tuple[str, float]]) -> str:
    w, h = 320, 44
    buf = bytearray(w * h * 4)

    # Pedra cinza mosqueada estilo STBAR 1993
    for y in range(h):
        for x in range(w):
            n = (hash2(x, y, 701) - 128) * 0.24
            grain = (hash2(x // 2, y // 2, 709) - 128) * 0.14
            base = 122 + n + grain
            set_px(buf, w, h, x, y, int(base), int(base - 1), int(base - 3), 255)

    # Painéis chanfrados idênticos ao layout clássico
    panels = [(0, 49), (50, 108), (109, 146), (147, 178), (179, 236), (237, 252), (253, 319)]
    for px0, px1 in panels:
        bevel_box(buf, w, h, px0, 0, px1, h - 1, inset=False)

    # Fundo escuro do mugshot (147..178)
    for y in range(4, h - 4):
        for x in range(149, 177):
            set_px(buf, w, h, x, y, 42, 42, 44, 255)
    bevel_box(buf, w, h, 149, 4, 177, h - 4, inset=True)

    # Textos inferiores brancos/cinza chanfrados
    draw_text(buf, w, h, "AMMO", 12, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "HEALTH", 61, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMS", 116, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMOR", 193, 33, 1, (226, 226, 228), (156, 156, 160))

    # HEALTH e ARMOR 100% em vermelho 3D clássico
    draw_text(buf, w, h, "100%", 55, 8, 2, (255, 66, 52), (145, 10, 10))
    draw_text(buf, w, h, "100%", 183, 8, 2, (255, 66, 52), (145, 10, 10))

    # Mini keycards (azul, amarela, vermelha) entre ARMOR e lista direita
    key_colors = [((56, 130, 246), (22, 68, 170)), ((250, 204, 21), (180, 120, 10)), ((239, 68, 68), (153, 27, 27))]
    for ki, (c1, c2) in enumerate(key_colors):
        ky = 7 + ki * 12
        bevel_box(buf, w, h, 240, ky, 249, ky + 7, inset=True)
        for y in range(ky + 1, ky + 7):
            for x in range(241, 249):
                set_px(buf, w, h, x, y, *(c1 if y < ky + 4 else c2))

    # Lista direita estilo BULL/SHEL/RCKT/CELL com as TOP 4 linguagens reais!
    for ri, (lang, pct) in enumerate(top4[:4]):
        code = SHORT_CODES.get(lang, lang[:4]).ljust(4)[:4]
        val = f"{int(round(pct)):>2}%"
        ry = 5 + ri * 9
        draw_text(buf, w, h, code, 256, ry, 1, (220, 220, 222), (156, 156, 160))
        draw_text(buf, w, h, val, 294, ry, 1, (255, 224, 96), (210, 148, 20))

    # Caixinhas ARMS 2x3 (números 1..6 em amarelo/cinza)
    for idx in range(6):
        col = idx % 3
        row = idx // 3
        ax = 112 + col * 11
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


def render_hero_face(mode: str) -> str:
    """Rosto original em pixel-art 26x32 sombreado estilo 1993 (idle, left, right, fire)."""
    w, h = 26, 32
    buf = bytearray(w * h * 4)

    for y in range(h):
        for x in range(w):
            # Fundo escuro do mugshot
            n = (hash2(x, y, 801) - 128) * 0.1
            set_px(buf, w, h, x, y, int(40 + n), int(40 + n), int(42 + n), 255)

            # Cabeça / maxilar sombreado
            dx = abs(x - 12.5)
            in_head = (4 <= y <= 27 and dx <= 7.5) or (27 < y <= 29 and dx <= 5.5)
            if in_head:
                # Shading 3D clássico da esquerda/direita para o centro
                sh = 1.0 - (dx / 11.0) * 0.38
                if y < 9:
                    # Cabelo castanho texturizado
                    hn = (hash2(x, y, 811) - 128) * 0.25
                    set_px(buf, w, h, x, y, int((112 + hn) * sh), int((76 + hn) * sh), int((46 + hn) * sh), 255)
                elif y == 9 and dx > 5:
                    set_px(buf, w, h, x, y, int(92 * sh), int(62 * sh), int(38 * sh), 255)
                else:
                    sn = (hash2(x, y, 821) - 128) * 0.08
                    r = int((218 + sn) * sh)
                    g = int((166 + sn) * sh)
                    b = int((122 + sn) * sh)
                    # Nariz sombreado no centro
                    if 16 <= y <= 21 and 11 <= x <= 14:
                        r, g, b = r - 18, g - 20, b - 18
                    if y == 21 and 11 <= x <= 14:
                        r, g, b = r - 28, g - 28, b - 24
                    set_px(buf, w, h, x, y, r, g, b, 255)

            # Gola verde-cinza na base
            if y >= 29 and dx <= 9.5:
                set_px(buf, w, h, x, y, 68, 76, 62, 255)

    # Sobrancelhas franzidas (atitude clássica)
    for x in range(7, 11):
        set_px(buf, w, h, x, 13 if x < 10 else 14, 72, 48, 30, 255)
    for x in range(15, 19):
        set_px(buf, w, h, x, 13 if x > 15 else 14, 72, 48, 30, 255)

    # Olhos (esquerdo, direito, centro ou brilhando no disparo)
    eye_shift = -1 if mode == "left" else (1 if mode == "right" else 0)
    for ex in (8, 15):
        for py in (15, 16):
            for px in range(ex, ex + 3):
                set_px(buf, w, h, px, py, 232, 230, 224, 255)
        pupil_col = (255, 220, 48) if mode == "fire" else (28, 32, 40)
        set_px(buf, w, h, ex + 1 + eye_shift, 15, *pupil_col)
        set_px(buf, w, h, ex + 1 + eye_shift, 16, *pupil_col)

    # Boca (séria ou dentes cerrados no disparo)
    if mode == "fire":
        for x in range(8, 18):
            set_px(buf, w, h, x, 23, 120, 24, 24, 255)
            set_px(buf, w, h, x, 24, 242, 240, 234, 255)
            set_px(buf, w, h, x, 25, 242, 240, 234, 255)
            set_px(buf, w, h, x, 26, 120, 24, 24, 255)
        for x in (10, 12, 14, 16):
            set_px(buf, w, h, x, 24, 140, 132, 124, 255)
    else:
        for x in range(9, 17):
            set_px(buf, w, h, x, 24, 112, 58, 44, 255)
        for x in range(10, 16):
            set_px(buf, w, h, x, 25, 172, 118, 92, 255)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Logos vetoriais nítidos dos alvos (64x64)
# ---------------------------------------------------------------------------
def target_logo_svg(lang: str, color: str) -> str:
    if lang == "Dart":
        return (
            '<rect width="64" height="64" rx="4" fill="#01243D" stroke="#40C4FF" stroke-width="3"/>'
            '<polygon points="12,32 32,12 52,19 52,46 32,53" fill="#0175C2"/>'
            '<polygon points="32,12 52,19 32.5,39 12,32" fill="#40C4FF"/>'
        )
    if lang == "Java":
        return (
            '<rect width="64" height="64" rx="4" fill="#FFF3E0" stroke="#E76F00" stroke-width="3"/>'
            '<path d="M17 31h25v11a10.5 10.5 0 0 1-10.5 10.5h-4A10.5 10.5 0 0 1 17 42V31z" fill="#E76F00"/>'
            '<path d="M42 34h4.5a5 5 0 0 1 0 10H42" fill="none" stroke="#E76F00" stroke-width="4"/>'
            '<path d="M24 25c-2-4 3-6 1-10M33 25c-2-4 3-6 1-10" fill="none" stroke="#2563EB" stroke-width="3.5" stroke-linecap="round"/>'
        )
    if lang == "C#":
        return (
            '<rect width="64" height="64" rx="4" fill="#68217A" stroke="#D8B4FE" stroke-width="3"/>'
            '<text x="32" y="42" text-anchor="middle" font-family="Courier New,monospace" '
            'font-size="30" font-weight="900" fill="#FFFFFF">C#</text>'
        )
    if lang == "Python":
        return (
            '<rect width="64" height="64" rx="4" fill="#0F172A" stroke="#FFD43B" stroke-width="3"/>'
            '<path d="M32 10c-10.4 0-9.6 4.4-9.6 4.4V20h10v2.4H18.4S10.4 22 10.4 32s6.8 9.6 6.8 9.6h4v-5.2s-.4-6.8 6.8-6.8h10.4s6.4 0 6.4-6v-6.8S46 10 32 10zm-4.8 4a2 2 0 1 1 0 4 2 2 0 0 1 0-4z" fill="#3776AB"/>'
            '<path d="M32 54c10.4 0 9.6-4.4 9.6-4.4V44h-10v-2.4h14s8 .4 8-9.6-6.8-9.6-6.8-9.6h-4v5.2s.4 6.8-6.8 6.8H25.6s-6.4 0-6.4 6v6.8S18 54 32 54zm4.8-4a2 2 0 1 1 0-4 2 2 0 0 1 0 4z" fill="#FFD43B"/>'
        )
    if lang == "TypeScript":
        return (
            '<rect width="64" height="64" rx="4" fill="#3178C6" stroke="#93C5FD" stroke-width="3"/>'
            '<text x="34" y="47" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="30" font-weight="900" fill="#FFFFFF">TS</text>'
        )
    if lang == "JavaScript":
        return (
            '<rect width="64" height="64" rx="4" fill="#F0DB4F" stroke="#FEF08A" stroke-width="3"/>'
            '<text x="41" y="49" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="31" font-weight="900" fill="#18181B">JS</text>'
        )
    letter = lang[0].upper()
    return (
        f'<rect width="64" height="64" rx="4" fill="{color}" stroke="#FFFFFF" stroke-width="3"/>'
        f'<text x="32" y="43" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="30" font-weight="900" fill="#FFFFFF">{letter}</text>'
    )


def build_doom_svg(items: List[Tuple[str, float]]) -> str:
    # Escala 2.625x de 320x196 -> 840x514? Não, mantemos altura enxuta pro README: 840x360
    # Viewport pixel-art 320x152 + HUD 320x44 = 320x196, exibido como 840x515?
    # Melhor: crop/largura proporcional 640x392 centralizado ou viewBox 320x196 com width=800!
    # Vamos usar viewBox="0 0 320 196" em width="760" height="465" -> proporção 100% FIEL ao 320x200!
    bg_uri = render_corridor_bg()
    gun_idle_uri = render_gun(False)
    gun_fire_uri = render_gun(True)
    hud_uri = render_hud_base(items[:4])
    face_idle_uri = render_hero_face("idle")
    face_left_uri = render_hero_face("left")
    face_right_uri = render_hero_face("right")
    face_fire_uri = render_hero_face("fire")

    n = max(1, len(items))
    slot = 2.0
    total = n * slot
    step_pct = 100.0 / n

    css_parts: List[str] = []
    targets_svg: List[str] = []
    ammo_svg: List[str] = []
    arms_active_svg: List[str] = []

    for i, (lang, pct) in enumerate(items):
        s = i * step_pct
        enter = s + step_pct * 0.03
        aim = s + step_pct * 0.42
        hit = s + step_pct * 0.46
        gone = s + step_pct * 0.70
        e = (i + 1) * step_pct
        color = LANGUAGE_COLORS.get(lang, "#EF4444")
        off_x = [-42, 0, 42, -26, 28, 0][i % 6]

        css_parts.append(f"""
        @keyframes tgt-{i} {{
          0%, {max(0.0, s - 0.01):.2f}% {{ opacity: 0; transform: translate({160 + off_x}px, 68px) scale(0.24); }}
          {enter:.2f}% {{ opacity: 1; transform: translate({160 + off_x}px, 69px) scale(0.32); }}
          {aim:.2f}% {{ opacity: 1; transform: translate({160 + off_x * 0.12:.1f}px, 66px) scale(0.84); filter: brightness(1); }}
          {hit:.2f}% {{ opacity: 1; transform: translate({160 + off_x * 0.12:.1f}px, 66px) scale(0.92); filter: brightness(2.8); }}
          {s + step_pct * 0.56:.2f}% {{ opacity: 0; transform: translate({160 + off_x * 0.12:.1f}px, 76px) scale(0.18); filter: brightness(1); }}
          {e:.2f}%, 100% {{ opacity: 0; transform: translate(160px, 68px) scale(0.2); }}
        }}
        .tgt-{i} {{
          animation: tgt-{i} {total:.1f}s linear infinite;
          transform-box: view-box;
        }}
        @keyframes boom-{i} {{
          0%, {hit - 0.01:.2f}% {{ opacity: 0; transform: translate(160px, 66px) scale(0.35); }}
          {hit:.2f}% {{ opacity: 1; transform: translate(160px, 66px) scale(0.95); }}
          {s + step_pct * 0.59:.2f}% {{ opacity: 0.9; transform: translate(160px, 64px) scale(1.45); }}
          {gone:.2f}%, 100% {{ opacity: 0; transform: translate(160px, 60px) scale(1.8); }}
        }}
        .boom-{i} {{
          animation: boom-{i} {total:.1f}s linear infinite;
        }}
        @keyframes hud-vis-{i} {{
          0%, {max(0.0, s - 0.01):.2f}% {{ opacity: 0; }}
          {s + 0.01:.2f}%, {e - 0.01:.2f}% {{ opacity: 1; }}
          {e:.2f}%, 100% {{ opacity: 0; }}
        }}
        .hud-vis-{i} {{
          animation: hud-vis-{i} {total:.1f}s step-end infinite;
        }}
        """)

        logo = target_logo_svg(lang, color)
        safe_lang = lang.replace("&", "&amp;")
        targets_svg.append(f'''
        <g class="tgt-{i}">
          <g transform="translate(-32, -34)">
            <rect x="0" y="-8" width="64" height="5" fill="#09090B" stroke="#71717A" stroke-width="1"/>
            <rect x="1.5" y="-6.5" width="61" height="2" fill="#EF4444"/>
            <g>{logo}</g>
            <rect x="4" y="66" width="56" height="11" fill="#09090B" fill-opacity="0.88" stroke="{color}" stroke-width="1"/>
            <text x="32" y="74" text-anchor="middle" font-family="Courier New,monospace" font-size="7.5" font-weight="900" fill="#F8FAFC">{safe_lang}</text>
          </g>
        </g>
        <g class="boom-{i}">
          <rect x="-18" y="-18" width="9" height="9" fill="#FEF08A"/>
          <rect x="9" y="-14" width="8" height="8" fill="#F97316"/>
          <rect x="-14" y="6" width="10" height="10" fill="#EF4444"/>
          <rect x="6" y="8" width="9" height="9" fill="#FEF08A"/>
          <rect x="-6" y="-7" width="13" height="13" fill="#FFFFFF"/>
          <rect x="-26" y="-3" width="6" height="6" fill="{color}"/>
          <rect x="20" y="-4" width="6" height="6" fill="{color}"/>
          <rect x="-3" y="-26" width="6" height="6" fill="#F97316"/>
          <rect x="-4" y="20" width="6" height="6" fill="#DC2626"/>
        </g>
        ''')

        # AMMO vermelho pixelado (94 -> 89, estilo imagem 1/3!)
        ammo_uri = render_red_number_png(str(94 - i))
        ammo_svg.append(
            f'<image class="hud-vis-{i}" href="{ammo_uri}" x="3" y="158" width="44" height="18" style="image-rendering:pixelated"/>'
        )

        # Highlight amarelo no slot ARMS ativo (1..6)
        col = i % 3
        row = i // 3
        ax = 112 + col * 11
        ay = 158 + row * 12
        arms_active_svg.append(
            f'<g class="hud-vis-{i}">'
            f'<rect x="{ax}" y="{ay}" width="10" height="10" fill="#7F1D1D" fill-opacity="0.72" stroke="#FDE047" stroke-width="0.9"/>'
            f'<text x="{ax + 5}" y="{ay + 7.6}" text-anchor="middle" font-family="Courier New,monospace" font-size="6.8" font-weight="900" fill="#FDE047">{i + 1}</text>'
            f'</g>'
        )

    common_css = f"""
      image {{ image-rendering: pixelated; image-rendering: crisp-edges; }}
      @keyframes gun-bob {{
        0%   {{ transform: translate(0px, 0px); }}
        20%  {{ transform: translate(-3px, 3px); }}
        42%  {{ transform: translate(0px, 0px); }}
        46%  {{ transform: translate(0px, 10px); }}
        55%  {{ transform: translate(0px, 4px); }}
        72%  {{ transform: translate(2px, 1px); }}
        86%  {{ transform: translate(-2px, 3px); }}
        100% {{ transform: translate(0px, 0px); }}
      }}
      .gun-wrap {{
        animation: gun-bob {slot:.1f}s ease-in-out infinite;
      }}
      @keyframes show-fire {{
        0%, 44% {{ opacity: 0; }}
        46%, 54% {{ opacity: 1; }}
        56%, 100% {{ opacity: 0; }}
      }}
      .gun-fire {{ animation: show-fire {slot:.1f}s step-end infinite; }}
      @keyframes show-idle {{
        0%, 44% {{ opacity: 1; }}
        46%, 54% {{ opacity: 0; }}
        56%, 100% {{ opacity: 1; }}
      }}
      .gun-idle {{ animation: show-idle {slot:.1f}s step-end infinite; }}
      @keyframes flash-bg {{
        0%, 44% {{ opacity: 0; }}
        46% {{ opacity: 0.20; }}
        54%, 100% {{ opacity: 0; }}
      }}
      .flash-bg {{ animation: flash-bg {slot:.1f}s linear infinite; }}
      @keyframes face-left {{
        0%, 16% {{ opacity: 1; }}
        17%, 100% {{ opacity: 0; }}
      }}
      @keyframes face-right {{
        0%, 72% {{ opacity: 0; }}
        73%, 88% {{ opacity: 1; }}
        89%, 100% {{ opacity: 0; }}
      }}
      @keyframes face-fire-st {{
        0%, 44% {{ opacity: 0; }}
        46%, 64% {{ opacity: 1; }}
        65%, 100% {{ opacity: 0; }}
      }}
      .face-left {{ animation: face-left {slot * 2:.1f}s step-end infinite; }}
      .face-right {{ animation: face-right {slot * 2:.1f}s step-end infinite; }}
      .face-fire {{ animation: face-fire-st {slot:.1f}s step-end infinite; }}
    """

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="466" viewBox="0 0 320 196" role="img" aria-label="Animação estilo Doom 1993 atirando nas linguagens de programação de Eduardo Moraes Trevisan">
  <style>
    {common_css}
    {''.join(css_parts)}
  </style>
  <defs>
    <clipPath id="vpClip">
      <rect x="0" y="0" width="320" height="152"/>
    </clipPath>
    <clipPath id="cardClip">
      <rect x="0" y="0" width="320" height="196" rx="4"/>
    </clipPath>
  </defs>

  <g clip-path="url(#cardClip)">
    <g clip-path="url(#vpClip)">
      <!-- Corredor 320x152 texturizado em perspectiva -->
      <image href="{bg_uri}" x="0" y="0" width="320" height="152"/>

      <!-- Alvos e explosões -->
      {''.join(targets_svg)}

      <!-- Flash quente do disparo -->
      <rect class="flash-bg" x="0" y="0" width="320" height="152" fill="#FDE047"/>

      <!-- Arma pixel-art central (idle e firing) -->
      <g class="gun-wrap">
        <image class="gun-idle" href="{gun_idle_uri}" x="104" y="76" width="112" height="78"/>
        <image class="gun-fire" href="{gun_fire_uri}" x="104" y="76" width="112" height="78"/>
      </g>
    </g>

    <!-- HUD inferior 320x44 em pedra cinza chanfrada (STBAR) -->
    <image href="{hud_uri}" x="0" y="152" width="320" height="44"/>
    {''.join(ammo_svg)}
    {''.join(arms_active_svg)}

    <!-- Rosto pixel-art reativo no centro do HUD -->
    <image href="{face_idle_uri}" x="150" y="157" width="26" height="32"/>
    <image class="face-left" href="{face_left_uri}" x="150" y="157" width="26" height="32"/>
    <image class="face-right" href="{face_right_uri}" x="150" y="157" width="26" height="32"/>
    <image class="face-fire" href="{face_fire_uri}" x="150" y="157" width="26" height="32"/>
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

    out_path = out_dir / "doom-languages.svg"
    out_path.write_text(build_doom_svg(items), encoding="utf-8")
    print(f"Gerado {out_path} ({out_path.stat().st_size} bytes) com {len(items)} linguagens: {[k for k, _ in items]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
