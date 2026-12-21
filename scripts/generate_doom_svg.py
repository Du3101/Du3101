#!/usr/bin/env python3
"""
LANG-DOOM v2 — Raycaster 2D real estilo Doom E1M1 (1993) em SVG puro (zero JS).

Recursos:
- Raycaster DDA 2D percorrendo 4 salas inspiradas no E1M1 (Hangar com janelão e
  montanhas/céu, Sala de Computadores, Passarela sobre piscina radioativa verde
  *nukage* e Corredor Blindado/Saída), com curvas reais, head-bob e escurecimento
  por distância.
- Escopeta clássica pump-action detalhada em pixel-art com 4 quadros (idle,
  disparo com flash flamejante, tilt de pump e ejeção de cartucho) + arco em U
  (figure-8) característico ao caminhar.
- Gato de capacete militar em pixel-art olhando pros lados e com sorriso maníaco
  de orelha a orelha ao atirar.
- RNG diário real (seed por data UTC YYYY-MM-DD, ou --seed customizado): embaralha
  a ordem das salas, o trajeto/direção, a ordem dos alvos e os lados de spawn.
- Alvos com os logos reais das 6 principais linguagens (via assets/.languages.sig)
  e barra HUD STBAR com as 4 maiores linguagens reais no canto direito.

100% procedural em Python 3 stdlib (zero pip install, zero assets protegidos).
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
# Encoders PNG puros (RGB 8-bit compacto / RGBA 8-bit para sprites)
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


# ---------------------------------------------------------------------------
# Texturas 16x16 / 24x24 pré-computadas para o Raycaster DDA (super rápido!)
# ---------------------------------------------------------------------------
TEX_SIZE = 32


def build_textures() -> Dict[int, List[Tuple[int, int, int]]]:
    """
    IDs de parede:
      1: Tijolo cinza-aço (Hangar E1M1)
      2: Painel de computador com LEDs piscando (Computer Room)
      3: Pedra/musgo cinza-marrom (Corredor clássico)
      4: Janelão com céu montanhoso cinza-azulado (Hangar!)
      5: Parede industrial de saída (metal escuro + faixa amarela/preta)
      6: Pilar metálico rebiteado
    """
    tex: Dict[int, List[Tuple[int, int, int]]] = {}
    for tid in (1, 2, 3, 4, 5, 6):
        arr: List[Tuple[int, int, int]] = []
        for y in range(TEX_SIZE):
            for x in range(TEX_SIZE):
                n = (hash2(x, y, tid * 31) - 128) * 0.14
                if tid == 1:
                    # Hangar cinza-aço + rodapé marrom
                    seam = (x in (0, 15, 31) or y in (0, 6, 25, 31))
                    if y >= 26:
                        r, g, b = 88 + n, 72 + n, 58 + n
                    elif seam:
                        r, g, b = 52 + n, 56 + n, 60 + n
                    else:
                        riv = -18 if (x in (2, 13, 17, 29) and y in (8, 23)) else 0
                        r, g, b = 122 + n + riv, 126 + n + riv, 130 + n + riv
                elif tid == 2:
                    # Tech-console / computador E1M1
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
                    # Tijolo marrom-cinza com musgo/raízes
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
                    # Janelão do Hangar com moldura metálica e céu montanhoso!
                    if y < 5 or y > 26 or x < 3 or x > 28 or x in (15, 16):
                        r, g, b = 82 + n, 84 + n, 88 + n
                        if y in (5, 26) or x in (3, 28):
                            r, g, b = 46, 48, 52
                    else:
                        # Montanha cinza-marrom com céu claro
                        ridge = 15 + int(4 * math.sin(x * 0.42) + 2 * math.cos(x * 0.9))
                        if y < ridge:
                            t = y / max(1, ridge)
                            r, g, b = 148 + t * 54, 164 + t * 44, 182 + t * 28
                        else:
                            r, g, b = 72 + n, 64 + n, 58 + n
                elif tid == 5:
                    # Saída / Exit industrial com faixa zebra amarela/preta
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
                    # Pilar metálico com rebites
                    if x in (0, 31) or y in (0, 31):
                        r, g, b = 28, 28, 30
                    elif x in (3, 28) and y % 8 == 3:
                        r, g, b = 165, 165, 170
                    elif 12 <= y <= 18 and 13 <= x <= 18:
                        r, g, b = 235, 58, 42  # luz de aviso no pilar
                    else:
                        r, g, b = 96 + n, 92 + n, 88 + n
                arr.append((int(clamp(r / 255.0) * 255), int(clamp(g / 255.0) * 255), int(clamp(b / 255.0) * 255)))
        tex[tid] = arr
    return tex


# ---------------------------------------------------------------------------
# Mapa 2D conectado (4 salas E1M1: Hangar -> Computadores -> Nukage -> Saída)
# ---------------------------------------------------------------------------
# 16 x 16 grid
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

# Tipo de piso por região: 0=Hangar carpete/metal, 1=Tech cinza, 2=Nukage verde borbulhando, 3=Saída metal escuro
def floor_type(wx: float, wy: float) -> int:
    mx, my = int(wx), int(wy)
    if mx < 6 and my < 6:
        return 0  # Hangar
    if mx < 7 and my >= 6:
        return 1  # Computer room
    if 7 <= mx < 12 and 6 <= my < 11:
        # Passarela central seca, bordas com piscina verde radioativa nukage!
        if 8.2 <= my <= 9.6 or 8.4 <= mx <= 9.8:
            return 3
        return 2  # Nukage!
    if mx >= 12 and my >= 6:
        return 3  # Exit
    return 1


# Trajeto em loop fechado conectando todas as 4 salas com curvas reais!
# Cada nó: (x, y, nome_da_sala)
BASE_WAYPOINTS: List[Tuple[float, float]] = [
    (2.5, 2.2),   # Hangar (perto do janelão com céu!)
    (5.2, 2.8),   # Passagem -> Corredor Norte
    (8.6, 2.0),   # Corredor tijolo/musgo (contornando pilar)
    (11.6, 2.8),  # Sala nordeste
    (10.0, 5.2),  # Entrando na sala Nukage
    (9.5, 8.2),   # Cruzando a passarela sobre a piscina verde radioativa!
    (12.2, 8.6),  # Corredor da Saída (faixa zebra)
    (10.0, 10.2), # Voltando pelo nukage
    (5.8, 9.6),   # Entrando na Sala de Computadores
    (3.2, 8.2),   # Olhando os painéis de LED piscando
    (3.4, 5.2),   # Subindo de volta ao Hangar
]


def sample_closed_path(waypoints: List[Tuple[float, float]], num_frames: int) -> List[Tuple[float, float, float]]:
    """Interpola suavemente posição e ângulo (suavizando esquinas estilo Doom)."""
    m = len(waypoints)
    pts: List[Tuple[float, float]] = []
    for i in range(num_frames):
        u = (i / num_frames) * m
        seg = int(u) % m
        t = u - int(u)
        # Catmull-Rom simples para curvas orgânicas e fluidas
        p0 = waypoints[(seg - 1) % m]
        p1 = waypoints[seg]
        p2 = waypoints[(seg + 1) % m]
        p3 = waypoints[(seg + 2) % m]
        t2, t3 = t * t, t * t * t
        x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
        y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
        # Mantém fora das paredes caso spline encoste
        mx, my = int(x), int(y)
        if not (0 <= my < len(WORLD_MAP) and 0 <= mx < len(WORLD_MAP[0]) and WORLD_MAP[my][mx] == 0):
            x = p1[0] * (1 - t) + p2[0] * t
            y = p1[1] * (1 - t) + p2[1] * t
        pts.append((x, y))

    # Calcula ângulo olhando alguns frames à frente (suave como player virando no mouse/teclado)
    out: List[Tuple[float, float, float]] = []
    look = 3
    for i in range(num_frames):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + look) % num_frames]
        ang = math.atan2(y1 - y0, x1 - x0)
        out.append((x0, y0, ang))
    return out


# ---------------------------------------------------------------------------
# Renderizador Raycaster DDA (160x76 -> escalado crisp pixel-art para 320x152)
# ---------------------------------------------------------------------------
def render_raycast_frame(
    px: float,
    py: float,
    angle: float,
    frame_idx: int,
    bob_y: float,
    textures: Dict[int, List[Tuple[int, int, int]]],
) -> str:
    w, h = 160, 76
    buf = bytearray(w * h * 3)
    dir_x = math.cos(angle)
    dir_y = math.sin(angle)
    # FOV clássico ~66°
    plane_x = -dir_y * 0.66
    plane_y = dir_x * 0.66
    horizon = int(h / 2 + bob_y)
    map_h = len(WORLD_MAP)
    map_w = len(WORLD_MAP[0])

    # 1. Piso e teto texturizados em perspectiva (floorcasting clássico!)
    for y in range(h):
        is_floor = y >= horizon
        p = (y - horizon) if is_floor else (horizon - y)
        if p == 0:
            p = 1
        row_dist = (0.5 * h) / p
        shade = clamp(1.18 - (row_dist / 7.5), 0.14, 1.0)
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
                    # Piscina radioativa verde borbulhante (nukage!)
                    pulse = int(18 * math.sin((fx + fy) * 3.0 + frame_idx * 0.45))
                    r = 36 + n + pulse * 0.4
                    g = 178 + n + pulse
                    b = 42 + n * 0.5
                    s = clamp(shade + 0.25, 0.28, 1.1)
                elif ft == 0:
                    # Hangar: placa cinza + detalhe marrom
                    edge = -24 if (tx == 0 or ty == 0) else 0
                    r, g, b = 104 + n + edge, 94 + n + edge, 82 + n + edge
                    s = shade
                elif ft == 1:
                    # Sala de Computadores: grade hexagonal cinza-azulada
                    edge = -26 if (tx % 8 == 0 or ty % 8 == 0) else 0
                    r, g, b = 88 + n + edge, 92 + n + edge, 98 + n + edge
                    s = shade
                else:
                    # Passarela/Saída: metal/pedra escura com rebites
                    edge = -28 if (tx in (0, 15) or ty in (0, 15)) else 0
                    r, g, b = 94 + n + edge, 92 + n + edge, 90 + n + edge
                    s = shade
            else:
                # Teto com luminárias quadradas a cada 2 tiles
                tx = int(fx * 16) % 16
                ty = int(fy * 16) % 16
                if 5 <= tx <= 10 and 5 <= ty <= 10 and (int(fx) + int(fy)) % 2 == 0:
                    r, g, b = 232, 228, 198
                    s = clamp(shade + 0.35, 0.35, 1.05)
                else:
                    n = (hash2(tx, ty, 33) - 128) * 0.14
                    edge = -18 if (tx == 0 or ty == 0) else 0
                    r, g, b = 68 + n + edge, 66 + n + edge, 62 + n + edge
                    s = shade
            # Quantização em múltiplos de 8 reduz MUITO o peso do PNG mantendo o visual DOS 1993!
            bi = row_off + x * 3
            buf[bi] = (max(0, min(255, int(r * s))) // 8) * 8
            buf[bi + 1] = (max(0, min(255, int(g * s))) // 8) * 8
            buf[bi + 2] = (max(0, min(255, int(b * s))) // 8) * 8
            fx += step_x
            fy += step_y

    # 2. Paredes via DDA Raycasting (verdadeiro Wolfenstein/Doom!)
    for x in range(w):
        cam_x = 2.0 * x / w - 1.0
        ray_dx = dir_x + plane_x * cam_x
        ray_dy = dir_y + plane_y * cam_x
        map_x = int(px)
        map_y = int(py)
        delta_x = abs(1.0 / ray_dx) if abs(ray_dx) > 1e-6 else 1e9
        delta_y = abs(1.0 / ray_dy) if abs(ray_dy) > 1e-6 else 1e9

        if ray_dx < 0:
            step_x = -1
            side_dx = (px - map_x) * delta_x
        else:
            step_x = 1
            side_dx = (map_x + 1.0 - px) * delta_x
        if ray_dy < 0:
            step_y = -1
            side_dy = (py - map_y) * delta_y
        else:
            step_y = 1
            side_dy = (map_y + 1.0 - py) * delta_y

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
        perp = (side_dx - delta_x) if side == 0 else (side_dy - delta_y)
        perp = max(0.08, perp)
        line_h = int(h / perp)
        draw_start = max(0, horizon - line_h // 2)
        draw_end = min(h - 1, horizon + line_h // 2)

        wall_x = (py + perp * ray_dy) if side == 0 else (px + perp * ray_dx)
        wall_x -= math.floor(wall_x)
        tex_x = int(wall_x * TEX_SIZE) % TEX_SIZE
        t_arr = textures[hit]

        shade = clamp(1.18 - (perp / 7.8), 0.14, 1.0)
        if side == 1:
            shade *= 0.78  # contraste clássico Doom entre faces N/S e E/W
        if hit == 4:
            shade = max(shade, 0.78)  # janelão do céu sempre bem iluminado!

        step_t = TEX_SIZE / max(1, line_h)
        tex_pos = (draw_start - (horizon - line_h // 2)) * step_t
        for y in range(draw_start, draw_end + 1):
            tex_y = int(tex_pos) % TEX_SIZE
            tex_pos += step_t
            tr, tg, tb = t_arr[tex_y * TEX_SIZE + tex_x]
            bi = (y * w + x) * 3
            buf[bi] = (max(0, min(255, int(tr * shade))) // 8) * 8
            buf[bi + 1] = (max(0, min(255, int(tg * shade))) // 8) * 8
            buf[bi + 2] = (max(0, min(255, int(tb * shade))) // 8) * 8

    return encode_png_rgb(w, h, buf)


# ---------------------------------------------------------------------------
# Escopeta Pump-Action Clássica SUPER DETALHADA (128x88, 4 quadros!)
# Estados: idle, fire (flash enorme), pump1 (tilt + cartucho), pump2 (racking)
# ---------------------------------------------------------------------------
def render_shotgun(state: str) -> str:
    w, h = 128, 88
    buf = bytearray(w * h * 4)

    # Muzzle flash flamejante em camadas (igual ref 2/3)
    if state == "fire":
        cx, cy = 64, 24
        for y in range(0, 48):
            for x in range(18, 110):
                dx = (x - cx) / 1.25
                dy = (y - cy) * 1.1
                ang = math.atan2(dy, dx)
                dist = math.sqrt(dx * dx + dy * dy)
                spikes = 18.0 + 10.0 * math.sin(ang * 6.0 + 0.5) + 6.0 * math.cos(ang * 10.0)
                noise = (hash2(x, y, 301) / 255.0) * 6.0
                if dist < spikes + noise and y < 44:
                    ratio = dist / max(1.0, spikes + noise)
                    if ratio < 0.30:
                        set_rgba(buf, w, h, x, y, 255, 255, 238)
                    elif ratio < 0.58:
                        set_rgba(buf, w, h, x, y, 255, 214, 48)
                    elif ratio < 0.80:
                        set_rgba(buf, w, h, x, y, 240, 88, 16)
                    else:
                        set_rgba(buf, w, h, x, y, 178, 22, 22)

    # Offset/inclinação para o pump realista!
    tilt = 0.0
    y_shift = 0
    if state == "fire":
        y_shift = 6
    elif state == "pump1":
        tilt = 0.24
        y_shift = 3
    elif state == "pump2":
        tilt = 0.14
        y_shift = 5

    def tx(x: float, y: float) -> Tuple[int, int]:
        # Transforma do espaço reto da arma para tela (com inclinação do pump)
        rx = x - 64.0
        ry = y - 78.0
        nx = rx * math.cos(tilt) - ry * math.sin(tilt) + 64.0
        ny = rx * math.sin(tilt) + ry * math.cos(tilt) + 78.0 + y_shift
        return int(round(nx)), int(round(ny))

    def paint(x0: int, y0: int, r: int, g: int, b: int) -> None:
        sx, sy = tx(x0, y0)
        set_rgba(buf, w, h, sx, sy, r, g, b)
        if tilt != 0.0:
            set_rgba(buf, w, h, sx + 1, sy, r, g, b)

    # 1. Cano longo cilíndrico de aço azulado + tubo do magazine inferior + trilho ventilado
    for y in range(20, 62):
        # Cano principal afina para cima (perspectiva de 1ª pessoa!)
        half = 6 + int((y - 20) * 0.20)
        for x in range(64 - half, 64 + half + 1):
            nx = (x - 64.0) / max(1.0, half)
            n = (hash2(x, y, 401) - 128) * 0.10
            # Shading metálico cilíndrico super nítido
            spec = 222 if -0.25 < nx < 0.18 else (164 if -0.55 < nx < 0.48 else (92 if abs(nx) < 0.85 else 30))
            if state == "fire" and y < 38:
                spec = min(255, spec + 36)
                r, g, b = spec + 26 + n, spec + 6 + n, spec - 22 + n
            else:
                r, g, b = spec - 4 + n, spec + n, spec + 6 + n
            # Ventilação lateral sutil no topo do cano (detalhe realista!)
            if abs(nx) < 0.12 and 24 <= y <= 46 and (y % 4 == 0):
                r, g, b = 32, 32, 36
            paint(x, y, int(r), int(g), int(b))
        # Contorno escuro externo
        paint(64 - half - 1, y, 16, 16, 20)
        paint(64 + half + 1, y, 16, 16, 20)

    # Anel de boca do cano e massa de mira vermelha brilhante!
    for x in range(58, 71):
        paint(x, 20, 48, 48, 52)
    paint(63, 17, 239, 68, 68)
    paint(64, 17, 255, 110, 96)
    paint(65, 17, 239, 68, 68)
    paint(63, 18, 120, 24, 24)
    paint(64, 18, 220, 40, 40)
    paint(65, 18, 120, 24, 24)

    # 2. Tubo magazine / braçadeira metálica de aço escovado
    for x in range(53, 76):
        paint(x, 40, 62, 62, 68)
        paint(x, 41, 148, 148, 156)
        paint(x, 42, 42, 42, 46)

    # 3. Telha/pump de madeira escura ranhurada (desliza pra trás em pump1!)
    pump_y0 = 56 if state == "pump1" else (51 if state == "pump2" else 46)
    pump_y1 = pump_y0 + 18
    for y in range(pump_y0, pump_y1):
        half = 11 + int((y - pump_y0) * 0.25)
        for x in range(64 - half, 64 + half + 1):
            nx = abs(x - 64.0) / max(1.0, half)
            n = (hash2(x, y, 503) - 128) * 0.16
            groove = -28 if (y % 3 == 0) else 8
            sh = 1.0 - nx * 0.34
            r = (118 + groove + n) * sh
            g = (74 + groove * 0.7 + n) * sh
            b = (42 + groove * 0.5 + n) * sh
            paint(x, y, int(r), int(g), int(b))
        paint(64 - half - 1, y, 22, 16, 12)
        paint(64 + half + 1, y, 22, 16, 12)

    # 4. Receptor/coronha de aço pesado + alavanca inferior + janela de ejeção
    for y in range(62, 88):
        half = 14 + int((y - 62) * 0.52)
        for x in range(64 - half, 64 + half + 1):
            nx = (x - 64.0) / max(1.0, half)
            n = (hash2(x, y, 601) - 128) * 0.12
            if abs(nx) > 0.85:
                paint(x, y, 24, 24, 26)
            elif -0.35 < nx < 0.35 and y < 74:
                # Janela / trilho superior chanfrado
                paint(x, y, int(112 + n), int(114 + n), int(120 + n))
            else:
                sh = 1.0 - abs(nx) * 0.35
                paint(x, y, int((76 + n) * sh), int((74 + n) * sh), int((78 + n) * sh))

    # 5. Mão/luva esquerda abraçando a base esquerda da telha do pump
    for y in range(pump_y0 + 12, min(88, pump_y0 + 26)):
        half = 11 + int((y - pump_y0) * 0.25)
        for x in range(64 - half - 3, 64 - half + 6):
            n = (hash2(x, y, 619) - 128) * 0.14
            paint(x, y, int(92 + n), int(64 + n), int(46 + n))
        if y in (pump_y0 + 13, pump_y0 + 16, pump_y0 + 19):
            for fx in range(64 - half - 1, 64 - half + 5):
                paint(fx, y, 186, 140, 106)
                paint(fx, y + 1, 118, 82, 58)

    # 6. Braço/luva direita abraçando a base direita da arma
    for y in range(72, 88):
        half = 14 + int((y - 62) * 0.52)
        for x in range(64 + half - 10, 64 + half + 4):
            n = (hash2(x, y, 631) - 128) * 0.14
            paint(x, y, int(72 + n), int(60 + n), int(52 + n))

    # 7. Cartucho vermelho de doze voando para a direita durante o pump!
    if state == "pump1":
        for cy in range(38, 44):
            for cx in range(86, 95):
                if cx < 89:
                    set_rgba(buf, w, h, cx, cy, 224, 188, 62)  # base de latão
                else:
                    set_rgba(buf, w, h, cx, cy, 220, 38, 38)   # plástico vermelho
        set_rgba(buf, w, h, 88, 37, 255, 240, 140)
        set_rgba(buf, w, h, 93, 39, 255, 110, 96)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# Gato de Capacete Militar pixel-art (mantido da versão aprovada!)
# ---------------------------------------------------------------------------
def render_cat_helmet(mode: str) -> str:
    w, h = 28, 32
    buf = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            n = (hash2(x, y, 901) - 128) * 0.12
            set_rgba(buf, w, h, x, y, 36 + n, 36 + n, 38 + n)

    for y in range(2, 11):
        for x in range(w):
            if 3 <= x <= 3 + (y - 1) and x <= 8:
                set_rgba(buf, w, h, x, y, *(148, 108, 98) if (4 <= y <= 9 and 4 <= x <= 6 and x <= 3 + (y - 3)) else (72, 58, 48))
            if 24 - (y - 1) <= x <= 24 and x >= 19:
                set_rgba(buf, w, h, x, y, *(148, 108, 98) if (4 <= y <= 9 and 21 <= x <= 23 and x >= 24 - (y - 3)) else (72, 58, 48))

    for y in range(10, 32):
        for x in range(w):
            dx = abs(x - 13.5)
            in_face = dx <= (9.8 if y < 23 else 9.8 + (y - 23) * 0.38)
            if not in_face:
                continue
            sh = 1.0 - (dx / 13.5) * 0.32
            n = (hash2(x, y, 913) - 128) * 0.16
            r, g, b = 152 + n, 134 + n, 118 + n
            if dx <= 4.2 and 12 <= y <= 24:
                r += 28; g += 26; b += 24
            if dx > 5.0 and y in (15, 16, 19, 20, 23, 24, 27, 28, 30):
                r -= 54; g -= 50; b -= 46
            if y >= 25 and (dx in (3.5, 4.5) or (y in (28, 29) and dx < 2.2) or (y in (27, 30) and dx > 3.5)):
                r -= 48; g -= 44; b -= 40
            if 18 <= y <= 22 and dx <= 5.5:
                r += 24; g += 20; b += 16
            if 22 <= y <= 25 and 3 <= x <= 9:
                r += 26; g -= 16; b -= 16
            set_rgba(buf, w, h, x, y, r * sh, g * sh, b * sh)

    for y in range(2, 13):
        for x in range(w):
            dx = abs(x - 13.5)
            norm_y = (11.5 - y) / 9.5
            if norm_y < 0:
                continue
            half_w = math.sqrt(max(0.0, 1.0 - norm_y * norm_y)) * 10.6
            if y == 11:
                half_w = 11.4
            if y == 12:
                if dx > 11.8 or dx < 9.5:
                    continue
                half_w = 11.8
            if dx <= half_w:
                sh = 1.0 - (dx / 13.0) * 0.36
                n = (hash2(x, y, 929) - 128) * 0.16
                net = -16 if ((x + y) % 3 == 0 or (x - y) % 3 == 0) else 6
                r, g, b = (92 + n + net) * sh, (88 + n + net) * sh, (68 + n + net) * sh
                if y == 11:
                    r *= 0.65; g *= 0.65; b *= 0.65
                set_rgba(buf, w, h, x, y, r, g, b)

    for py in range(7, 10):
        set_rgba(buf, w, h, 12, py, 198, 196, 184)
        set_rgba(buf, w, h, 15, py, 198, 196, 184)

    for sx, sy in [(3, 12), (3, 13), (3, 14), (3, 15), (2, 16), (2, 17), (2, 18), (2, 19), (2, 20), (3, 21), (3, 22), (4, 23)]:
        set_rgba(buf, w, h, sx, sy, 58, 52, 42)
        set_rgba(buf, w, h, sx + 1, sy, 92, 84, 68)
    for sy in range(12, 20):
        set_rgba(buf, w, h, 24, sy, 58, 52, 42)

    eye_shift = -1 if mode == "left" else (1 if mode == "right" else 0)
    for ex_base in (7, 16):
        for py in range(13, 18):
            for px in range(ex_base, ex_base + 5):
                if (py == 13 or py == 17) and px in (ex_base, ex_base + 4):
                    continue
                set_rgba(buf, w, h, px, py, *(255, 242, 112) if mode == "fire" else (26, 18, 14))
        if mode == "fire":
            for py in (14, 15, 16):
                set_rgba(buf, w, h, ex_base + 2, py, 22, 12, 10)
            set_rgba(buf, w, h, ex_base + 1, 14, 255, 255, 255)
        else:
            p_x = ex_base + 2 + eye_shift
            set_rgba(buf, w, h, p_x, 14, 10, 8, 8)
            set_rgba(buf, w, h, p_x, 15, 10, 8, 8)
            set_rgba(buf, w, h, ex_base + 1 + eye_shift, 14, 240, 240, 236)
            set_rgba(buf, w, h, ex_base + 4, 14, 52, 42, 34)
            set_rgba(buf, w, h, ex_base, 14, 52, 42, 34)

    for px in range(11, 17):
        set_rgba(buf, w, h, px, 18, 198, 48, 82)
    for px in range(12, 16):
        set_rgba(buf, w, h, px, 19, 220, 62, 98)
    for px in range(13, 15):
        set_rgba(buf, w, h, px, 20, 142, 22, 48)
    set_rgba(buf, w, h, 12, 18, 248, 150, 175)

    for wx, wy in [(8, 20), (10, 21), (8, 22), (17, 21), (19, 20), (19, 22)]:
        set_rgba(buf, w, h, wx, wy, 56, 44, 38)

    if mode == "fire":
        for x in range(7, 21):
            curve = 0 if 9 <= x <= 18 else -1
            set_rgba(buf, w, h, x, 22 + curve, 120, 16, 20)
            set_rgba(buf, w, h, x, 23 + curve, 250, 248, 244)
            if 8 <= x <= 19:
                set_rgba(buf, w, h, x, 24 + curve, 168, 24, 30)
                set_rgba(buf, w, h, x, 25 + curve, 244, 240, 234)
                set_rgba(buf, w, h, x, 26 + curve, 96, 14, 18)
        set_rgba(buf, w, h, 9, 24, 255, 255, 255)
        set_rgba(buf, w, h, 18, 24, 255, 255, 255)
        for x in (11, 13, 15, 17):
            set_rgba(buf, w, h, x, 23, 110, 96, 92)
    else:
        set_rgba(buf, w, h, 13, 21, 56, 38, 32)
        set_rgba(buf, w, h, 14, 21, 56, 38, 32)
        for x in range(10, 18):
            set_rgba(buf, w, h, x, 22, 62, 42, 36)
        set_rgba(buf, w, h, 9, 21, 88, 62, 54)
        set_rgba(buf, w, h, 18, 21, 88, 62, 54)

    return encode_png_rgba(w, h, buf)


# ---------------------------------------------------------------------------
# HUD clássico STBAR 320x44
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

    for px0, px1 in [(0, 49), (50, 108), (109, 145), (146, 179), (180, 236), (237, 252), (253, 319)]:
        bevel_box(buf, w, h, px0, 0, px1, h - 1, inset=False)
    for y in range(4, h - 4):
        for x in range(148, 177):
            set_rgba(buf, w, h, x, y, 36, 36, 38)
    bevel_box(buf, w, h, 148, 4, 177, h - 4, inset=True)

    draw_text(buf, w, h, "AMMO", 12, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "HEALTH", 61, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMS", 115, 33, 1, (226, 226, 228), (156, 156, 160))
    draw_text(buf, w, h, "ARMOR", 193, 33, 1, (226, 226, 228), (156, 156, 160))

    draw_text(buf, w, h, "100%", 55, 8, 2, (255, 66, 52), (145, 10, 10))
    draw_text(buf, w, h, "100%", 183, 8, 2, (255, 66, 52), (145, 10, 10))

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


def build_doom_svg(top_hud: List[Tuple[str, float]], targets_ranked: List[Tuple[str, float]], rng_seed: str) -> str:
    rng = random.Random(rng_seed)

    # RNG diário: direção e ponto inicial aleatório nas 4 salas!
    shift = rng.randrange(len(BASE_WAYPOINTS))
    waypoints = BASE_WAYPOINTS[shift:] + BASE_WAYPOINTS[:shift]
    if rng.random() < 0.5:
        waypoints = list(reversed(waypoints))

    # RNG diário: ordem de aparição dos inimigos/linguagens (mantendo top_hud real ordenado no STBAR!)
    encounter = list(targets_ranked)
    rng.shuffle(encounter)

    # 96 frames em 14.4s (~6.7 FPS suave, percurso completo nas 4 salas E1M1!)
    num_frames = 96
    total = 14.4
    slot = total / max(1, len(encounter))
    textures = build_textures()
    path_samples = sample_closed_path(waypoints, num_frames)

    world_imgs: List[str] = []
    world_css: List[str] = []
    f_step = 100.0 / num_frames

    for fi, (px, py, ang) in enumerate(path_samples):
        bob = math.sin(fi * 0.65) * 1.8
        uri = render_raycast_frame(px, py, ang, fi, bob, textures)
        ws = fi * f_step
        we = (fi + 1) * f_step
        world_imgs.append(f'<image class="wf-{fi}" href="{uri}" x="0" y="0" width="320" height="152" preserveAspectRatio="none"/>')
        world_css.append(
            f'@keyframes wf-{fi}{{0%,{max(0.0, ws - 0.01):.2f}%{{opacity:0;}}{ws:.2f}%,{we:.2f}%{{opacity:1;}}{min(100.0, we + 0.01):.2f}%,100%{{opacity:0;}}}}'
            f'.wf-{fi}{{animation:wf-{fi} {total:.2f}s step-end infinite;}}'
        )

    gun_idle = render_shotgun("idle")
    gun_fire = render_shotgun("fire")
    gun_p1 = render_shotgun("pump1")
    gun_p2 = render_shotgun("pump2")

    hud_uri = render_hud_base(top_hud[:4])
    cat_idle = render_cat_helmet("idle")
    cat_left = render_cat_helmet("left")
    cat_right = render_cat_helmet("right")
    cat_fire = render_cat_helmet("fire")

    n = max(1, len(encounter))
    step_pct = 100.0 / n
    css_parts: List[str] = []
    targets_svg: List[str] = []
    ammo_svg: List[str] = []
    arms_svg: List[str] = []
    ammo_start = rng.randint(52, 96)

    for i, (lang, pct) in enumerate(encounter):
        s = i * step_pct
        enter = s + step_pct * 0.03
        aim = s + step_pct * 0.40
        hit = s + step_pct * 0.44
        gone = s + step_pct * 0.66
        e = (i + 1) * step_pct
        color = LANGUAGE_COLORS.get(lang, "#EF4444")
        # RNG no lado de spawn de cada alvo!
        off_x = rng.choice([-56, -34, 0, 34, 56])

        css_parts.append(f"""
        @keyframes tgt-{i}{{
          0%,{max(0.0, s - 0.01):.2f}%{{opacity:0;transform:translate({160 + off_x}px,58px) scale(0.20);}}
          {enter:.2f}%{{opacity:1;transform:translate({160 + off_x}px,59px) scale(0.30);}}
          {aim:.2f}%{{opacity:1;transform:translate({160 + off_x * 0.08:.1f}px,55px) scale(0.80);filter:brightness(1);}}
          {hit:.2f}%{{opacity:1;transform:translate({160 + off_x * 0.08:.1f}px,55px) scale(0.90);filter:brightness(2.8);}}
          {s + step_pct * 0.52:.2f}%{{opacity:0;transform:translate({160 + off_x * 0.08:.1f}px,66px) scale(0.18);filter:brightness(1);}}
          {e:.2f}%,100%{{opacity:0;transform:translate(160px,58px) scale(0.2);}}
        }}
        .tgt-{i}{{animation:tgt-{i} {total:.2f}s linear infinite;transform-box:view-box;}}
        @keyframes boom-{i}{{
          0%,{hit - 0.01:.2f}%{{opacity:0;transform:translate(160px,55px) scale(0.35);}}
          {hit:.2f}%{{opacity:1;transform:translate(160px,55px) scale(0.98);}}
          {s + step_pct * 0.56:.2f}%{{opacity:0.9;transform:translate(160px,53px) scale(1.48);}}
          {gone:.2f}%,100%{{opacity:0;transform:translate(160px,49px) scale(1.85);}}
        }}
        .boom-{i}{{animation:boom-{i} {total:.2f}s linear infinite;}}
        @keyframes hv-{i}{{
          0%,{max(0.0, s - 0.01):.2f}%{{opacity:0;}}
          {s + 0.01:.2f}%,{e - 0.01:.2f}%{{opacity:1;}}
          {e:.2f}%,100%{{opacity:0;}}
        }}
        .hv-{i}{{animation:hv-{i} {total:.2f}s step-end infinite;}}
        """)

        logo = target_logo_svg(lang, color)
        safe_lang = lang.replace("&", "&amp;")
        targets_svg.append(
            f'<g class="tgt-{i}"><g transform="translate(-32,-34)">'
            f'<rect x="0" y="-8" width="64" height="5" fill="#09090B" stroke="#71717A" stroke-width="1"/>'
            f'<rect x="1.5" y="-6.5" width="61" height="2" fill="#EF4444"/>'
            f'<g>{logo}</g>'
            f'<rect x="4" y="66" width="56" height="11" fill="#09090B" fill-opacity="0.88" stroke="{color}" stroke-width="1"/>'
            f'<text x="32" y="74" text-anchor="middle" font-family="Courier New,monospace" font-size="7.5" font-weight="900" fill="#F8FAFC">{safe_lang}</text>'
            f'</g></g>'
            f'<g class="boom-{i}">'
            f'<rect x="-18" y="-18" width="9" height="9" fill="#FEF08A"/>'
            f'<rect x="9" y="-14" width="8" height="8" fill="#F97316"/>'
            f'<rect x="-14" y="6" width="10" height="10" fill="#EF4444"/>'
            f'<rect x="6" y="8" width="9" height="9" fill="#FEF08A"/>'
            f'<rect x="-6" y="-7" width="13" height="13" fill="#FFFFFF"/>'
            f'<rect x="-26" y="-3" width="6" height="6" fill="{color}"/>'
            f'<rect x="20" y="-4" width="6" height="6" fill="{color}"/>'
            f'<rect x="-3" y="-26" width="6" height="6" fill="#F97316"/>'
            f'<rect x="-4" y="20" width="6" height="6" fill="#DC2626"/>'
            f'</g>'
        )

        ammo_uri = render_red_number_png(str(ammo_start - i))
        ammo_svg.append(f'<image class="hv-{i}" href="{ammo_uri}" x="3" y="158" width="44" height="18"/>')

        col = i % 3
        row = i // 3
        ax = 111 + col * 11
        ay = 158 + row * 12
        arms_svg.append(
            f'<g class="hv-{i}">'
            f'<rect x="{ax}" y="{ay}" width="10" height="10" fill="#7F1D1D" fill-opacity="0.72" stroke="#FDE047" stroke-width="0.9"/>'
            f'<text x="{ax + 5}" y="{ay + 7.6}" text-anchor="middle" font-family="Courier New,monospace" font-size="6.8" font-weight="900" fill="#FDE047">{i + 1}</text>'
            f'</g>'
        )

    # Ciclo completo da escopeta pump-action sincronizado com cada disparo!
    # Arco em U clássico (figure-8) do E1M1 durante a corrida + recuo + pump + cartucho!
    gun_css = f"""
      image{{image-rendering:pixelated;image-rendering:crisp-edges}}
      @keyframes gun-u-bob{{
        0%  {{transform:translate(0px,0px)}}
        12% {{transform:translate(-8px,4px)}}
        24% {{transform:translate(0px,8px)}}
        36% {{transform:translate(8px,4px)}}
        42% {{transform:translate(0px,1px)}}
        45% {{transform:translate(0px,11px)}}
        54% {{transform:translate(2px,6px)}}
        66% {{transform:translate(-3px,4px)}}
        78% {{transform:translate(-8px,5px)}}
        90% {{transform:translate(7px,4px)}}
        100%{{transform:translate(0px,0px)}}
      }}
      .gun-wrap{{animation:gun-u-bob {slot:.2f}s ease-in-out infinite;}}
      @keyframes g-idle{{0%,43%{{opacity:1;}}44%,72%{{opacity:0;}}73%,100%{{opacity:1;}}}}
      @keyframes g-fire{{0%,43%{{opacity:0;}}44%,52%{{opacity:1;}}53%,100%{{opacity:0;}}}}
      @keyframes g-p1  {{0%,52%{{opacity:0;}}53%,64%{{opacity:1;}}65%,100%{{opacity:0;}}}}
      @keyframes g-p2  {{0%,64%{{opacity:0;}}65%,72%{{opacity:1;}}73%,100%{{opacity:0;}}}}
      .g-idle{{animation:g-idle {slot:.2f}s step-end infinite;}}
      .g-fire{{animation:g-fire {slot:.2f}s step-end infinite;}}
      .g-p1  {{animation:g-p1   {slot:.2f}s step-end infinite;}}
      .g-p2  {{animation:g-p2   {slot:.2f}s step-end infinite;}}
      @keyframes flash-bg{{0%,43%{{opacity:0;}}45%{{opacity:0.20;}}52%,100%{{opacity:0;}}}}
      .flash-bg{{animation:flash-bg {slot:.2f}s linear infinite;}}
      @keyframes c-left {{0%,18%{{opacity:1;}}19%,100%{{opacity:0;}}}}
      @keyframes c-right{{0%,72%{{opacity:0;}}73%,88%{{opacity:1;}}89%,100%{{opacity:0;}}}}
      @keyframes c-fire {{0%,43%{{opacity:0;}}44%,66%{{opacity:1;}}67%,100%{{opacity:0;}}}}
      .c-left {{animation:c-left  {slot * 2:.2f}s step-end infinite;}}
      .c-right{{animation:c-right {slot * 2:.2f}s step-end infinite;}}
      .c-fire {{animation:c-fire  {slot:.2f}s step-end infinite;}}
    """

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="466" viewBox="0 0 320 196" role="img" aria-label="LANG-DOOM E1M1 — gato de capacete percorrendo 4 salas e atirando nas linguagens de programação">
  <!-- run-seed: {rng_seed} -->
  <style>
    {gun_css}
    {''.join(world_css)}
    {''.join(css_parts)}
  </style>
  <defs>
    <clipPath id="vpClip"><rect x="0" y="0" width="320" height="152"/></clipPath>
    <clipPath id="cardClip"><rect x="0" y="0" width="320" height="196" rx="4"/></clipPath>
  </defs>

  <g clip-path="url(#cardClip)">
    <g clip-path="url(#vpClip)">
      {''.join(world_imgs)}
      {''.join(targets_svg)}
      <rect class="flash-bg" x="0" y="0" width="320" height="152" fill="#FDE047"/>
      <g class="gun-wrap">
        <image class="g-idle" href="{gun_idle}" x="96" y="66" width="128" height="88"/>
        <image class="g-fire" href="{gun_fire}" x="96" y="66" width="128" height="88"/>
        <image class="g-p1"   href="{gun_p1}"   x="96" y="66" width="128" height="88"/>
        <image class="g-p2"   href="{gun_p2}"   x="96" y="66" width="128" height="88"/>
      </g>
    </g>

    <image href="{hud_uri}" x="0" y="152" width="320" height="44"/>
    {''.join(ammo_svg)}
    {''.join(arms_svg)}

    <image href="{cat_idle}" x="149" y="157" width="27" height="32"/>
    <image class="c-left"  href="{cat_left}"  x="149" y="157" width="27" height="32"/>
    <image class="c-right" href="{cat_right}" x="149" y="157" width="27" height="32"/>
    <image class="c-fire"  href="{cat_fire}"  x="149" y="157" width="27" height="32"/>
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
