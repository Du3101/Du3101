#!/usr/bin/env python3
"""
Gera animação SVG pura (CSS @keyframes, zero JS — compatível com GitHub README)
inspirada na estética de FPS pixel-art de 1993:
- Corredor infinito em movimento contínuo (câmera avançando com head-bob + 8 frames
  em perspectiva com texturas procedurais de pedra/musgo/tech-panel e luzes no teto)
- Arma metálica pixelada com muzzle flash flamejante e recuo
- Logos reais das 6 principais linguagens sendo alvejados e destruídos
- Barra HUD inferior em pedra chanfrada (STBAR) com fonte bitmap 3D e
  gato de capacete militar em pixel-art olhando pros lados e com sorriso maníaco ao atirar!

100% procedural (zero dependências além da biblioteca padrão do Python 3).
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
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def set_px(buf: bytearray, w: int, h: int, x: int, y: int, r: int, g: int, b: int, a: int = 255) -> None:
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


# ---------------------------------------------------------------------------
# Texturas procedurais 1993 (repetição periódica perfeita para loop contínuo)
# ---------------------------------------------------------------------------
def tex_cobble(u: float, v: float) -> Tuple[int, int, int]:
    tx = int(u * 24) % 24
    ty = int(v * 24) % 24
    row = ty // 6
    off = 6 if (row % 2 == 1) else 0
    bx = (tx + off) % 12
    by = ty % 6
    n = (hash2(tx, ty, 11) - 128) * 0.16
    cell_var = (hash2((tx + off) // 12, row, 23) - 128) * 0.12
    base = 104 + n + cell_var
    if bx == 0 or by == 0:
        base -= 44
    elif bx == 1 or by == 1:
        base += 14
    return (int(base), int(base - 2), int(base - 5))


def tex_ceiling(u: float, v: float) -> Tuple[int, int, int]:
    tx = int(u * 24) % 24
    ty = int(v * 24) % 24
    n = (hash2(tx, ty, 31) - 128) * 0.18
    base = 64 + n
    if tx % 12 == 0 or ty % 12 == 0:
        base -= 22
    return (int(base + 4), int(base), int(base - 6))


def tex_wall_brick_moss(u: float, v: float, is_left: bool) -> Tuple[int, int, int]:
    tx = int(u * 48) % 48
    ty = int(v * 48) % 48
    n = (hash2(tx, ty, 47) - 128) * 0.18

    # Painel de computador repetido a cada segmento na parede esquerda
    if is_left and 14 <= tx <= 30 and 10 <= ty <= 28:
        lx = tx - 14
        ly = ty - 10
        if lx in (0, 16) or ly in (0, 18):
            return (30, 30, 32)
        base = 50 + (hash2(lx, ly, 7) - 128) * 0.10
        if 3 <= ly <= 4 and lx % 2 == 0 and 2 <= lx <= 9:
            return (34, 197, 94) if hash2(lx, ly, 9) > 85 else (18, 60, 36)
        if 7 <= ly <= 9 and 2 <= lx <= 8:
            return (37, 99, 235) if (lx + ly) % 2 == 0 else (30, 58, 138)
        if 13 <= ly <= 15 and 9 <= lx <= 14:
            return (220, 38, 38) if hash2(lx, ly, 12) > 120 else (70, 20, 20)
        if 3 <= ly <= 9 and 11 <= lx <= 14:
            return (195, 205, 195) if (ly % 2 == 0) else (78, 86, 80)
        return (int(base), int(base + 2), int(base + 4))

    # Rodapé metálico e topo
    if ty > 40 or ty < 5:
        r, g, b = 78 + n, 68 + n, 58 + n
        if ty in (5, 40) or tx % 12 == 0:
            r -= 24; g -= 24; b -= 22
        return (int(r), int(g), int(b))

    # Costelas metálicas verticais com farol vermelho no topo da costela
    if tx in (0, 1, 47):
        if 14 <= ty <= 24 and tx == 1:
            return (235, 52, 42)
        base = 62 + n
        return (int(base + 4), int(base), int(base - 4))

    # Tijolos cinza-bege com musgo verde e raízes marrons
    row = ty // 6
    off = 6 if row % 2 else 0
    bx = (tx + off) % 12
    by = ty % 6
    if bx == 0 or by == 0:
        return (int(34 + n * 0.4), int(36 + n * 0.4), int(30 + n * 0.4))
    moss_patch = hash2(tx // 2, ty // 2, 99)
    vine = hash2(tx // 2, ty // 3, 151)
    if moss_patch > 175 and ty > 16:
        return (int(56 + n), int(86 + n), int(42 + n))
    if vine > 195:
        return (int(94 + n), int(64 + n), int(40 + n))

    cell = (hash2((tx + off) // 12, row, 71) - 128) * 0.14
    return (int(122 + n + cell), int(110 + n + cell), int(96 + n + cell))


def render_corridor_frame(cam_z: float, bob_y: float) -> str:
    """
    Renderiza 1 quadro 224x106 (escalado crisp com image-rendering: pixelated)
    do corredor infinito em perspectiva, avançando em Z = cam_z.
    O período de repetição ao longo de Z é exactamente 3.0 unidades!
    """
    w, h = 224, 106
    buf = bytearray(w * h * 4)
    horizon = 50.0 + bob_y
    cx = w / 2.0
    room_half_w = 1.65
    room_half_h = 1.05
    max_z = 9.0

    for y in range(h):
        dy = y - horizon
        for x in range(w):
            dx = x - cx
            z_floor = (room_half_h * 84.0 / abs(dy)) if abs(dy) > 0.45 else 999.0
            z_wall = (room_half_w * 105.0 / abs(dx)) if abs(dx) > 0.45 else 999.0
            z = min(z_floor, z_wall, max_z)

            if z >= max_z:
                # Fundo escuro infinito no fim do corredor
                r, g, b = 12, 11, 10
            elif z == z_wall:
                z_w = (z + cam_z) % 3.0
                u_world = (z_w / 3.0) % 1.0
                v_world = clamp(0.5 + (dy * z / (room_half_h * 84.0)) * 0.5, 0.0, 0.999)
                r, g, b = tex_wall_brick_moss(u_world, v_world, dx < 0)
            else:
                z_w = (z + cam_z)
                wx = dx * z / 105.0
                if dy > 0:
                    r, g, b = tex_cobble(wx * 0.5, (z_w / 3.0))
                else:
                    gz = z_w % 3.0
                    if abs(wx) < 0.36 and 1.15 < gz < 1.85:
                        lx = int((wx + 0.36) / 0.72 * 9)
                        if lx in (0, 8):
                            r, g, b = (78, 66, 48)
                        elif lx % 2 == 0:
                            r, g, b = (242, 240, 208)
                        else:
                            r, g, b = (112, 108, 92)
                    else:
                        r, g, b = tex_ceiling(wx * 0.5, (z_w / 3.0))

            # Escurecimento por distância estilo 1993 + quantização leve para ótimo compressão PNG
            shade = clamp(1.16 - (z / 8.8), 0.12, 1.06)
            if dy < 0 and z < 3.4 and abs(dx) < 42:
                shade = clamp(shade + 0.12, 0.12, 1.12)
            # Quantização sutil em múltiplos de 4 reduz drasticamente tamanho do PNG mantendo pixel-art crocante
            r = (int(r * shade) // 4) * 4
            g = (int(g * shade) // 4) * 4
            b = (int(b * shade) // 4) * 4
            set_px(buf, w, h, x, y, r, g, b, 255)

    # Molduras verticais escuras sutis nas laterais (como imagem 1)
    for y in range(h):
        for x in (0, 1, 2, 3, w - 4, w - 3, w - 2, w - 1):
            n = (hash2(x, y, 121) - 128) * 0.2
            base = (int(42 + n) // 4) * 4
            set_px(buf, w, h, x, y, base, base, base + 2, 255)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Arma pixel-art clássica + muzzle flash flamejante
# ---------------------------------------------------------------------------
def render_gun(firing: bool) -> str:
    w, h = 112, 78
    buf = bytearray(w * h * 4)

    if firing:
        cx, cy = 56, 28
        for y in range(0, 48):
            for x in range(18, 94):
                dx = (x - cx) / 1.15
                dy = (y - cy) * 1.12
                ang = math.atan2(dy, dx)
                dist = math.sqrt(dx * dx + dy * dy)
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

    for y in range(28, 60):
        half = 11 + int((y - 28) * 0.28)
        for x in range(56 - half, 56 + half):
            nx = (x - 56) / max(1.0, half)
            n = (hash2(x, y, 405) - 128) * 0.14
            rib = math.cos(nx * math.pi * 2.0) * 0.5 + 0.5
            spec = 200 if abs(nx) < 0.16 else (152 if rib > 0.65 else 82)
            if abs(nx) > 0.88:
                spec = 26
            if abs(nx) < 0.05 and y < 50:
                spec = 18
            if firing:
                spec = min(255, spec + 36)
            set_px(
                buf, w, h, x, y,
                spec + n + (28 if firing and y < 38 else 0),
                spec + n + (10 if firing and y < 38 else 0),
                spec + n - (18 if firing and y < 38 else 0),
                255,
            )

    for y in range(24, 30):
        for x in range(54, 58):
            set_px(buf, w, h, x, y, 36, 36, 40, 255)
    set_px(buf, w, h, 55, 24, 239, 68, 68, 255)
    set_px(buf, w, h, 56, 24, 239, 68, 68, 255)

    for y in range(54, 78):
        half = 24 + int((y - 54) * 0.72)
        for x in range(56 - half, 56 + half):
            n = (hash2(x, y, 509) - 128) * 0.18
            nx = abs(x - 56) / max(1.0, half)
            if y < 64 and nx < 0.78:
                groove = -20 if (y % 3 == 0) else 0
                set_px(buf, w, h, x, y, 112 + n + groove, 76 + n + groove, 48 + n + groove, 255)
            elif nx > 0.74:
                set_px(buf, w, h, x, y, 52 + n, 50 + n, 52 + n, 255)
            else:
                set_px(buf, w, h, x, y, 74 + n, 72 + n, 76 + n, 255)
        set_px(buf, w, h, 56 - half, y, 18, 16, 16, 255)
        set_px(buf, w, h, 56 + half - 1, y, 18, 16, 16, 255)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Gato de Capacete Militar em pixel-art 28x32 (fiel à referência!)
# Estados: idle, left, right, fire (sorriso maníaco com dentes + olhos acesos)
# ---------------------------------------------------------------------------
def render_cat_helmet(mode: str) -> str:
    w, h = 28, 32
    buf = bytearray(w * h * 4)

    # Fundo escuro do mugshot (igual STBAR)
    for y in range(h):
        for x in range(w):
            n = (hash2(x, y, 901) - 128) * 0.12
            set_px(buf, w, h, x, y, 36 + n, 36 + n, 38 + n, 255)

    # 1. Orelhas pontudas saindo acima/ao lado do capacete
    def draw_ear(pts_fn):
        for y in range(1, 12):
            for x in range(w):
                kind = pts_fn(x, y)
                if kind == "outer":
                    set_px(buf, w, h, x, y, 72, 58, 48, 255)
                elif kind == "inner":
                    set_px(buf, w, h, x, y, 148, 108, 98, 255)

    def left_ear(x: int, y: int) -> str:
        # Triângulo apontando em (4, 2)
        if 2 <= y <= 10 and (3 <= x <= 3 + (y - 1) and x <= 8):
            if 4 <= y <= 9 and 4 <= x <= 6 and x <= 3 + (y - 3):
                return "inner"
            return "outer"
        return ""

    def right_ear(x: int, y: int) -> str:
        if 2 <= y <= 10 and (24 - (y - 1) <= x <= 24 and x >= 19):
            if 4 <= y <= 9 and 21 <= x <= 23 and x >= 24 - (y - 3):
                return "inner"
            return "outer"
        return ""

    draw_ear(left_ear)
    draw_ear(right_ear)

    # 2. Pelagem tabby cinza-marrom da cabeça e peito fofo
    for y in range(10, 32):
        for x in range(w):
            dx = abs(x - 13.5)
            # Forma da cara arredondada + pescoço/peito largo na base
            if y < 23:
                in_face = dx <= 9.8
            else:
                in_face = dx <= (9.8 + (y - 23) * 0.38)
            if not in_face:
                continue

            sh = 1.0 - (dx / 13.5) * 0.32
            n = (hash2(x, y, 913) - 128) * 0.16
            # Base marrom-acinzentada tabby
            r, g, b = 152 + n, 134 + n, 118 + n

            # Centro da testa e focinho mais claros (creme/cinza)
            if dx <= 4.2 and 12 <= y <= 24:
                r += 28; g += 26; b += 24
            # Listras escuras tabby nas bochechas e pescoço (igual foto!)
            if dx > 5.0 and y in (15, 16, 19, 20, 23, 24, 27, 28, 30):
                r -= 54; g -= 50; b -= 46
            # Listra vertical central no peito e manchas escuras sob o queixo
            if y >= 25 and (dx in (3.5, 4.5) or (y in (28, 29) and dx < 2.2) or (y in (27, 30) and dx > 3.5)):
                r -= 48; g -= 44; b -= 40
            # Bochechas/almofadas do focinho mais clarinhas
            if 18 <= y <= 22 and dx <= 5.5:
                r += 24; g += 20; b += 16
            # Contorno levemente rosado/sombreado na base da bochecha (como na foto)
            if 22 <= y <= 25 and 3 <= x <= 9:
                r += 26; g -= 16; b -= 16

            set_px(buf, w, h, x, y, r * sh, g * sh, b * sh, 255)

    # 3. Capacete militar oliva com textura telada e 2 barras brancas "||"
    for y in range(2, 13):
        for x in range(w):
            dx = abs(x - 13.5)
            # Cúpula arredondada do capacete M1
            norm_y = (11.5 - y) / 9.5
            if norm_y < 0:
                continue
            half_w = math.sqrt(max(0.0, 1.0 - norm_y * norm_y)) * 10.6
            if y == 11:
                half_w = 11.4  # aba frontal larga
            if y == 12:
                half_w = 11.8
                if dx > 11.8:
                    continue
                if dx < 9.5:
                    continue  # só as pontas da aba curva descem
            if dx <= half_w:
                sh = 1.0 - (dx / 13.0) * 0.36
                n = (hash2(x, y, 929) - 128) * 0.16
                # Malha / telinha cruzada no capacete
                net = -16 if ((x + y) % 3 == 0 or (x - y) % 3 == 0) else 6
                r = (92 + n + net) * sh
                g = (88 + n + net) * sh
                b = (68 + n + net) * sh
                # Sombra da aba inferior
                if y == 11:
                    r *= 0.65; g *= 0.65; b *= 0.65
                set_px(buf, w, h, x, y, r, g, b, 255)

    # Duas barras verticais de capitão "||" na testa do capacete (detalhe icônico da foto!)
    for py in range(7, 10):
        set_px(buf, w, h, 12, py, 198, 196, 184, 255)
        set_px(buf, w, h, 15, py, 198, 196, 184, 255)

    # Alça solta balançando na esquerda e presa na direita (igual à foto!)
    strap_left = [(3, 12), (3, 13), (3, 14), (3, 15), (2, 16), (2, 17), (2, 18), (2, 19), (2, 20), (3, 21), (3, 22), (4, 23)]
    for sx, sy in strap_left:
        set_px(buf, w, h, sx, sy, 58, 52, 42, 255)
        set_px(buf, w, h, sx + 1, sy, 92, 84, 68, 255)
    for sy in range(12, 20):
        set_px(buf, w, h, 24, sy, 58, 52, 42, 255)

    # 4. Olhos grandes e expressivos (deslocamento left/right ou olhar maníaco no disparo!)
    eye_shift = -1 if mode == "left" else (1 if mode == "right" else 0)
    # Contorno escuro dos olhos de gato (amêndoa)
    for ex_base in (7, 16):
        for py in range(13, 18):
            for px in range(ex_base, ex_base + 5):
                # Arredonda cantinhos
                if (py == 13 or py == 17) and px in (ex_base, ex_base + 4):
                    continue
                if mode == "fire":
                    # Olhos arregalados amarelos brilhantes de louco!
                    set_px(buf, w, h, px, py, 255, 242, 112, 255)
                else:
                    # Íris escura brilhante igual à foto
                    set_px(buf, w, h, px, py, 26, 18, 14, 255)
        if mode == "fire":
            # Pupila bem pequena/louca e assimétrica
            px_p = ex_base + 2
            for py in (14, 15, 16):
                set_px(buf, w, h, px_p, py, 22, 12, 10, 255)
            set_px(buf, w, h, ex_base + 1, 14, 255, 255, 255, 255)
        else:
            # Pupila/íris deslocando pro lado + reflexo branco fofo
            p_x = ex_base + 2 + eye_shift
            set_px(buf, w, h, p_x, 14, 10, 8, 8, 255)
            set_px(buf, w, h, p_x, 15, 10, 8, 8, 255)
            # Pequeno brilho branco no olho (dá vida ao olhar)
            set_px(buf, w, h, ex_base + 1 + eye_shift, 14, 240, 240, 236, 255)
            # Delineado sutil das bordas
            set_px(buf, w, h, ex_base + 4, 14, 52, 42, 34, 255)
            set_px(buf, w, h, ex_base, 14, 52, 42, 34, 255)

    # 5. Narizinho rosa triangular (icônico da foto!)
    for px in range(11, 17):
        set_px(buf, w, h, px, 18, 198, 48, 82, 255)
    for px in range(12, 16):
        set_px(buf, w, h, px, 19, 220, 62, 98, 255)
    for px in range(13, 15):
        set_px(buf, w, h, px, 20, 142, 22, 48, 255)
    set_px(buf, w, h, 12, 18, 248, 150, 175, 255)  # brilho fofo no nariz

    # Pontinhos dos bigodes
    for wx, wy in [(8, 20), (10, 21), (8, 22), (17, 21), (19, 20), (19, 22)]:
        set_px(buf, w, h, wx, wy, 56, 44, 38, 255)

    # 6. Boca: neutra fofa/séria OU SORRISO MANÍACO com dentes e presas ao atirar!
    if mode == "fire":
        # Sorriso largo e insano indo de bochecha a bochecha
        for x in range(7, 21):
            curve = 0 if 9 <= x <= 18 else -1
            set_px(buf, w, h, x, 22 + curve, 120, 16, 20, 255)
            set_px(buf, w, h, x, 23 + curve, 250, 248, 244, 255)  # dentes superiores
            if 8 <= x <= 19:
                set_px(buf, w, h, x, 24 + curve, 168, 24, 30, 255)  # interior da boca vermelha
                set_px(buf, w, h, x, 25 + curve, 244, 240, 234, 255)  # dentes inferiores
                set_px(buf, w, h, x, 26 + curve, 96, 14, 18, 255)
        # Presas afiadas nas pontas do sorriso maníaco!
        set_px(buf, w, h, 9, 24, 255, 255, 255, 255)
        set_px(buf, w, h, 18, 24, 255, 255, 255, 255)
        # Linhas entre os dentes
        for x in (11, 13, 15, 17):
            set_px(buf, w, h, x, 23, 110, 96, 92, 255)
    else:
        # Expressão séria/fofa clássica do gato da foto
        set_px(buf, w, h, 13, 21, 56, 38, 32, 255)
        set_px(buf, w, h, 14, 21, 56, 38, 32, 255)
        for x in range(10, 18):
            set_px(buf, w, h, x, 22, 62, 42, 36, 255)
        set_px(buf, w, h, 9, 21, 88, 62, 54, 255)
        set_px(buf, w, h, 18, 21, 88, 62, 54, 255)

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
                            set_px(buf, w, h, cx + rx * scale + sx + 1, y + ry * scale + sy + 1, *shadow)
        for ry, row in enumerate(glyph):
            t = ry / 6.0
            cr = int(c_top[0] * (1 - t) + c_bot[0] * t)
            cg = int(c_top[1] * (1 - t) + c_bot[1] * t)
            cb = int(c_top[2] * (1 - t) + c_bot[2] * t)
            for rx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            set_px(buf, w, h, cx + rx * scale + sx, y + ry * scale + sy, cr, cg, cb)
        cx += 6 * scale


def bevel_box(buf, w, h, x0, y0, x1, y1, inset=False) -> None:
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
    for y in range(h):
        for x in range(w):
            n = (hash2(x, y, 701) - 128) * 0.24
            grain = (hash2(x // 2, y // 2, 709) - 128) * 0.14
            base = 122 + n + grain
            set_px(buf, w, h, x, y, base, base - 1, base - 3, 255)

    panels = [(0, 49), (50, 108), (109, 145), (146, 179), (180, 236), (237, 252), (253, 319)]
    for px0, px1 in panels:
        bevel_box(buf, w, h, px0, 0, px1, h - 1, inset=False)

    # Poço escuro para o gato (148..177)
    for y in range(4, h - 4):
        for x in range(148, 177):
            set_px(buf, w, h, x, y, 36, 36, 38, 255)
    bevel_box(buf, w, h, 148, 4, 177, h - 4, inset=True)

    draw_text(buf, w, h, "AMMO", 12, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "HEALTH", 61, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMS", 115, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMOR", 193, 33, 1, (226, 226, 228), (156, 156, 160))

    draw_text(buf, w, h, "100%", 55, 8, 2, (255, 66, 52), (145, 10, 10))
    draw_text(buf, w, h, "100%", 183, 8, 2, (255, 66, 52), (145, 10, 10))

    key_colors = [((56, 130, 246), (22, 68, 170)), ((250, 204, 21), (180, 120, 10)), ((239, 68, 68), (153, 27, 27))]
    for ki, (c1, c2) in enumerate(key_colors):
        ky = 7 + ki * 12
        bevel_box(buf, w, h, 240, ky, 249, ky + 7, inset=True)
        for y in range(ky + 1, ky + 7):
            for x in range(241, 249):
                set_px(buf, w, h, x, y, *(c1 if y < ky + 4 else c2))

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
    # 8 frames do corredor avançando continuamente ao longo de Z (período = 3.0)
    num_walk = 8
    walk_period = 0.80  # segundos para percorrer 1 segmento de corredor
    walk_images: List[str] = []
    walk_css: List[str] = []
    w_step = 100.0 / num_walk

    for fi in range(num_walk):
        cam_z = (fi / num_walk) * 3.0
        bob_y = math.sin((fi / num_walk) * math.pi * 2.0) * 1.4
        uri = render_corridor_frame(cam_z, bob_y)
        ws = fi * w_step
        we = (fi + 1) * w_step
        walk_images.append(
            f'<image class="walk-{fi}" href="{uri}" x="0" y="0" width="320" height="152" preserveAspectRatio="none"/>'
        )
        walk_css.append(f"""
        @keyframes walk-{fi} {{
          0%, {max(0.0, ws - 0.01):.2f}% {{ opacity: 0; }}
          {ws:.2f}%, {we:.2f}% {{ opacity: 1; }}
          {we + 0.01:.2f}%, 100% {{ opacity: 0; }}
        }}
        .walk-{fi} {{ animation: walk-{fi} {walk_period:.2f}s step-end infinite; }}
        """)

    gun_idle_uri = render_gun(False)
    gun_fire_uri = render_gun(True)
    hud_uri = render_hud_base(items[:4])
    cat_idle_uri = render_cat_helmet("idle")
    cat_left_uri = render_cat_helmet("left")
    cat_right_uri = render_cat_helmet("right")
    cat_fire_uri = render_cat_helmet("fire")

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
        .tgt-{i} {{ animation: tgt-{i} {total:.1f}s linear infinite; transform-box: view-box; }}
        @keyframes boom-{i} {{
          0%, {hit - 0.01:.2f}% {{ opacity: 0; transform: translate(160px, 66px) scale(0.35); }}
          {hit:.2f}% {{ opacity: 1; transform: translate(160px, 66px) scale(0.95); }}
          {s + step_pct * 0.59:.2f}% {{ opacity: 0.9; transform: translate(160px, 64px) scale(1.45); }}
          {gone:.2f}%, 100% {{ opacity: 0; transform: translate(160px, 60px) scale(1.8); }}
        }}
        .boom-{i} {{ animation: boom-{i} {total:.1f}s linear infinite; }}
        @keyframes hud-vis-{i} {{
          0%, {max(0.0, s - 0.01):.2f}% {{ opacity: 0; }}
          {s + 0.01:.2f}%, {e - 0.01:.2f}% {{ opacity: 1; }}
          {e:.2f}%, 100% {{ opacity: 0; }}
        }}
        .hud-vis-{i} {{ animation: hud-vis-{i} {total:.1f}s step-end infinite; }}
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

        ammo_uri = render_red_number_png(str(94 - i))
        ammo_svg.append(
            f'<image class="hud-vis-{i}" href="{ammo_uri}" x="3" y="158" width="44" height="18"/>'
        )

        col = i % 3
        row = i // 3
        ax = 111 + col * 11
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
        18%  {{ transform: translate(-4px, 4px); }}
        36%  {{ transform: translate(4px, 3px); }}
        42%  {{ transform: translate(0px, 0px); }}
        46%  {{ transform: translate(0px, 11px); }}
        55%  {{ transform: translate(0px, 4px); }}
        72%  {{ transform: translate(-3px, 4px); }}
        88%  {{ transform: translate(3px, 3px); }}
        100% {{ transform: translate(0px, 0px); }}
      }}
      .gun-wrap {{ animation: gun-bob {slot:.1f}s ease-in-out infinite; }}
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
        46% {{ opacity: 0.18; }}
        54%, 100% {{ opacity: 0; }}
      }}
      .flash-bg {{ animation: flash-bg {slot:.1f}s linear infinite; }}
      @keyframes cat-left {{
        0%, 18% {{ opacity: 1; }}
        19%, 100% {{ opacity: 0; }}
      }}
      @keyframes cat-right {{
        0%, 70% {{ opacity: 0; }}
        71%, 88% {{ opacity: 1; }}
        89%, 100% {{ opacity: 0; }}
      }}
      @keyframes cat-fire-st {{
        0%, 44% {{ opacity: 0; }}
        46%, 68% {{ opacity: 1; }}
        69%, 100% {{ opacity: 0; }}
      }}
      .cat-left {{ animation: cat-left {slot * 2:.1f}s step-end infinite; }}
      .cat-right {{ animation: cat-right {slot * 2:.1f}s step-end infinite; }}
      .cat-fire {{ animation: cat-fire-st {slot:.1f}s step-end infinite; }}
    """

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="466" viewBox="0 0 320 196" role="img" aria-label="Animação estilo Doom 1993 com gato de capacete andando pelo corredor e atirando nas linguagens de programação">
  <style>
    {common_css}
    {''.join(walk_css)}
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
      <!-- Corredor infinito avançando em 8 quadros com head-bob -->
      {''.join(walk_images)}

      <!-- Alvos e explosões -->
      {''.join(targets_svg)}

      <!-- Flash quente do disparo -->
      <rect class="flash-bg" x="0" y="0" width="320" height="152" fill="#FDE047"/>

      <!-- Arma pixel-art central -->
      <g class="gun-wrap">
        <image class="gun-idle" href="{gun_idle_uri}" x="104" y="76" width="112" height="78"/>
        <image class="gun-fire" href="{gun_fire_uri}" x="104" y="76" width="112" height="78"/>
      </g>
    </g>

    <!-- HUD inferior 320x44 em pedra cinza chanfrada (STBAR) -->
    <image href="{hud_uri}" x="0" y="152" width="320" height="44"/>
    {''.join(ammo_svg)}
    {''.join(arms_active_svg)}

    <!-- Gato de capacete militar em pixel-art olhando pros lados e com sorriso maníaco ao atirar -->
    <image href="{cat_idle_uri}" x="149" y="157" width="27" height="32"/>
    <image class="cat-left" href="{cat_left_uri}" x="149" y="157" width="27" height="32"/>
    <image class="cat-right" href="{cat_right_uri}" x="149" y="157" width="27" height="32"/>
    <image class="cat-fire" href="{cat_fire_uri}" x="149" y="157" width="27" height="32"/>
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
