#!/usr/bin/env python3
"""
Gera uma animação SVG pura (CSS @keyframes, zero JS — compatível com GitHub README)
inspirada na estética clássica de corredor FPS retro de 1993 (Doom), onde a arma
central mira e "elimina" os logos das linguagens de programação mais utilizadas.

100% original/procedural (não utiliza sprites nem assets protegidos de terceiros).
"""

from __future__ import annotations

import json
import os
import sys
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

SHORT_LABELS: Dict[str, str] = {
    "TypeScript": "TS",
    "JavaScript": "JS",
}


def target_logo_svg(lang: str, color: str) -> str:
    """Logo vetorial grande (caixa 64x64) para servir como alvo nítido no corredor."""
    if lang == "Dart":
        return (
            '<rect width="64" height="64" rx="10" fill="#01243D" stroke="#40C4FF" stroke-width="2.5"/>'
            '<polygon points="12,32 32,12 52,19 52,46 32,53" fill="#0175C2"/>'
            '<polygon points="32,12 52,19 32.5,39 12,32" fill="#40C4FF"/>'
        )
    if lang == "Java":
        return (
            '<rect width="64" height="64" rx="10" fill="#FFF3E0" stroke="#E76F00" stroke-width="2.5"/>'
            '<path d="M17 31h25v11a10.5 10.5 0 0 1-10.5 10.5h-4A10.5 10.5 0 0 1 17 42V31z" fill="#E76F00"/>'
            '<path d="M42 34h4.5a5 5 0 0 1 0 10H42" fill="none" stroke="#E76F00" stroke-width="4"/>'
            '<path d="M24 25c-2-4 3-6 1-10M33 25c-2-4 3-6 1-10" fill="none" stroke="#2563EB" stroke-width="3.5" stroke-linecap="round"/>'
        )
    if lang == "C#":
        return (
            '<rect width="64" height="64" rx="10" fill="#68217A" stroke="#D8B4FE" stroke-width="2.5"/>'
            '<text x="32" y="42" text-anchor="middle" font-family="Courier New,monospace" '
            'font-size="30" font-weight="900" fill="#FFFFFF">C#</text>'
        )
    if lang == "Python":
        return (
            '<rect width="64" height="64" rx="10" fill="#0F172A" stroke="#FFD43B" stroke-width="2.5"/>'
            '<path d="M32 10c-10.4 0-9.6 4.4-9.6 4.4V20h10v2.4H18.4S10.4 22 10.4 32s6.8 9.6 6.8 9.6h4v-5.2s-.4-6.8 6.8-6.8h10.4s6.4 0 6.4-6v-6.8S46 10 32 10zm-4.8 4a2 2 0 1 1 0 4 2 2 0 0 1 0-4z" fill="#3776AB"/>'
            '<path d="M32 54c10.4 0 9.6-4.4 9.6-4.4V44h-10v-2.4h14s8 .4 8-9.6-6.8-9.6-6.8-9.6h-4v5.2s.4 6.8-6.8 6.8H25.6s-6.4 0-6.4 6v6.8S18 54 32 54zm4.8-4a2 2 0 1 1 0-4 2 2 0 0 1 0 4z" fill="#FFD43B"/>'
        )
    if lang == "TypeScript":
        return (
            '<rect width="64" height="64" rx="10" fill="#3178C6" stroke="#93C5FD" stroke-width="2.5"/>'
            '<text x="34" y="47" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="30" font-weight="900" fill="#FFFFFF">TS</text>'
        )
    if lang == "JavaScript":
        return (
            '<rect width="64" height="64" rx="10" fill="#F0DB4F" stroke="#FEF08A" stroke-width="2.5"/>'
            '<text x="41" y="49" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="31" font-weight="900" fill="#18181B">JS</text>'
        )
    if lang == "HTML":
        return (
            '<polygon points="10,8 54,8 50,51 32,57 14,51" fill="#E34F26" stroke="#FDBA74" stroke-width="2"/>'
            '<text x="32" y="41" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="25" font-weight="900" fill="#FFFFFF">H5</text>'
        )
    if lang == "CSS":
        return (
            '<polygon points="10,8 54,8 50,51 32,57 14,51" fill="#2965F1" stroke="#93C5FD" stroke-width="2"/>'
            '<text x="32" y="41" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="25" font-weight="900" fill="#FFFFFF">C3</text>'
        )
    letter = lang[0].upper()
    return (
        f'<rect width="64" height="64" rx="10" fill="{color}" stroke="#FFFFFF" stroke-width="2"/>'
        f'<text x="32" y="43" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="30" font-weight="900" fill="#FFFFFF">{letter}</text>'
    )


def build_doom_svg(items: List[Tuple[str, float]]) -> str:
    n = max(1, len(items))
    slot = 2.0  # segundos por linguagem
    total = n * slot  #ex.: 6 * 2.0 = 12.0s

    # Gera CSS @keyframes dinamicamente para cada alvo, explosão, HUD e recuo
    css_parts: List[str] = []
    targets_svg: List[str] = []
    hud_targets_svg: List[str] = []
    hud_kills_svg: List[str] = []
    hud_ammo_svg: List[str] = []
    hud_slots_svg: List[str] = []

    # Percentuais exatos dentro de um ciclo completo (12s)
    # Em cada janela [i*slot .. (i+1)*slot], tiro acontece em 0.90s local
    step_pct = 100.0 / n
    for i, (lang, pct) in enumerate(items):
        s = i * step_pct
        enter = s + step_pct * 0.04
        aim = s + step_pct * 0.42
        hit = s + step_pct * 0.46
        gone = s + step_pct * 0.72
        e = (i + 1) * step_pct
        color = LANGUAGE_COLORS.get(lang, "#EF4444")
        safe_lang = lang.replace("&", "&amp;")
        short = SHORT_LABELS.get(lang, lang).upper()
        pct_str = f"{pct:.1f}%".replace(".", ",")

        # Alterna leve deslocamento lateral esquerdo/centro/direito (visual mais dinâmico)
        offset_x = [-72, 0, 72, -40, 48, 0][i % 6]

        # Keyframe do alvo: surge distante, avança, toma hit (flash branco), some
        css_parts.append(f"""
        @keyframes tgt-{i} {{
          0%, {max(0.0, s - 0.01):.2f}% {{ opacity: 0; transform: translate({420 + offset_x}px, 102px) scale(0.32); }}
          {enter:.2f}% {{ opacity: 1; transform: translate({420 + offset_x}px, 104px) scale(0.42); }}
          {aim:.2f}% {{ opacity: 1; transform: translate({420 + offset_x * 0.15:.1f}px, 104px) scale(1.12); filter: brightness(1); }}
          {hit:.2f}% {{ opacity: 1; transform: translate({420 + offset_x * 0.15:.1f}px, 104px) scale(1.24); filter: brightness(2.6); }}
          {s + step_pct * 0.56:.2f}% {{ opacity: 0; transform: translate({420 + offset_x * 0.15:.1f}px, 114px) scale(0.2); filter: brightness(1); }}
          {e:.2f}%, 100% {{ opacity: 0; transform: translate(420px, 102px) scale(0.2); }}
        }}
        .tgt-{i} {{
          animation: tgt-{i} {total:.1f}s linear infinite;
          transform-box: fill-box;
          transform-origin: center;
        }}
        @keyframes boom-{i} {{
          0%, {hit - 0.01:.2f}% {{ opacity: 0; transform: translate(420px, 104px) scale(0.3); }}
          {hit:.2f}% {{ opacity: 1; transform: translate(420px, 104px) scale(1.0); }}
          {s + step_pct * 0.60:.2f}% {{ opacity: 0.9; transform: translate(420px, 100px) scale(1.75); }}
          {gone:.2f}%, 100% {{ opacity: 0; transform: translate(420px, 96px) scale(2.2); }}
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

        # Alvo com moldura pixel-retro e barra de vida em cima
        logo = target_logo_svg(lang, color)
        targets_svg.append(f'''
        <g class="tgt-{i}">
          <g transform="translate(-38, -44)">
            <!-- Barra de vida estilo retro acima do logo -->
            <rect x="8" y="-12" width="60" height="7" fill="#18181B" stroke="#71717A" stroke-width="1"/>
            <rect x="10" y="-10" width="56" height="3" fill="#EF4444"/>
            <!-- Moldura sutil do alvo -->
            <rect x="2" y="-1" width="72" height="72" rx="12" fill="{color}" fill-opacity="0.22" stroke="{color}" stroke-width="1.5" stroke-dasharray="6 4"/>
            <g transform="translate(6, 3)">{logo}</g>
            <!-- Etiqueta compacta abaixo -->
            <rect x="10" y="75" width="56" height="14" rx="2" fill="#09090B" fill-opacity="0.85" stroke="{color}" stroke-width="1"/>
            <text x="38" y="85" text-anchor="middle" font-family="Courier New,monospace" font-size="9.5" font-weight="700" fill="#F8FAFC">{safe_lang}</text>
          </g>
        </g>
        <g class="boom-{i}">
          <!-- Explosão pixelada estilo retro -->
          <rect x="-26" y="-26" width="14" height="14" fill="#FEF08A"/>
          <rect x="14" y="-22" width="12" height="12" fill="#F97316"/>
          <rect x="-18" y="10" width="16" height="16" fill="#EF4444"/>
          <rect x="10" y="12" width="14" height="14" fill="#FEF08A"/>
          <rect x="-8" y="-10" width="20" height="20" fill="#FFFFFF"/>
          <rect x="-38" y="-4" width="10" height="10" fill="{color}"/>
          <rect x="30" y="-6" width="10" height="10" fill="{color}"/>
          <rect x="-4" y="-38" width="10" height="10" fill="#F97316"/>
          <rect x="-6" y="30" width="10" height="10" fill="#EF4444"/>
          <text x="0" y="-42" text-anchor="middle" font-family="Courier New,monospace" font-size="13" font-weight="900" fill="#FDE047">+100</text>
        </g>
        ''')

        # HUD target name/pct
        hud_targets_svg.append(
            f'<g class="hud-vis-{i}">'
            f'<text x="312" y="305" text-anchor="middle" font-family="Courier New,monospace" font-size="18" font-weight="900" fill="#F8FAFC">{short}</text>'
            f'<text x="312" y="324" text-anchor="middle" font-family="Courier New,monospace" font-size="13" font-weight="700" fill="{color}">{pct_str}</text>'
            f'</g>'
        )

        # HUD Kills (1..N)
        hud_kills_svg.append(
            f'<text class="hud-vis-{i}" x="556" y="311" text-anchor="middle" '
            f'font-family="Courier New,monospace" font-size="25" font-weight="900" fill="#DC2626">{i + 1}/{n}</text>'
        )

        # HUD Ammo contando para baixo (ex.: 48 -> 43)
        ammo_val = 50 - i
        hud_ammo_svg.append(
            f'<text class="hud-vis-{i}" x="76" y="311" text-anchor="middle" '
            f'font-family="Courier New,monospace" font-size="25" font-weight="900" fill="#DC2626">{ammo_val}</text>'
        )

        # Slot indicator (1..6) aceso em amarelo
        sx = 720 + (i % 3) * 34
        sy = 286 + (i // 3) * 24
        hud_slots_svg.append(
            f'<g>'
            f'<rect x="{sx}" y="{sy}" width="26" height="19" fill="#27272A" stroke="#52525B" stroke-width="1"/>'
            f'<rect class="hud-vis-{i}" x="{sx}" y="{sy}" width="26" height="19" fill="#7F1D1D" stroke="#FDE047" stroke-width="1.5"/>'
            f'<text x="{sx + 13}" y="{sy + 13.5}" text-anchor="middle" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#E4E4E7">{i + 1}</text>'
            f'</g>'
        )

    # Animação da arma (recoil sincronizado a cada 2.0s) + muzzle flash + luz no corredor + rosto reativo
    common_css = f"""
      @keyframes weapon-bob-fire {{
        0%   {{ transform: translate(0px, 0px); }}
        20%  {{ transform: translate(-4px, 5px); }}
        42%  {{ transform: translate(0px, 0px); }}
        46%  {{ transform: translate(0px, 19px) scale(1.03); }}
        54%  {{ transform: translate(0px, 12px); }}
        66%  {{ transform: translate(2px, -2px); }}
        82%  {{ transform: translate(-3px, 4px); }}
        100% {{ transform: translate(0px, 0px); }}
      }}
      .weapon {{
        animation: weapon-bob-fire {slot:.1f}s ease-in-out infinite;
        transform-origin: 420px 274px;
      }}
      @keyframes muzzle {{
        0%, 43% {{ opacity: 0; transform: scale(0.4); }}
        46% {{ opacity: 1; transform: scale(1.15); }}
        51% {{ opacity: 0.85; transform: scale(0.95); }}
        55%, 100% {{ opacity: 0; transform: scale(0.2); }}
      }}
      .muzzle {{
        animation: muzzle {slot:.1f}s linear infinite;
        transform-box: fill-box;
        transform-origin: center bottom;
      }}
      @keyframes screen-flash {{
        0%, 44% {{ opacity: 0; }}
        46% {{ opacity: 0.16; }}
        53%, 100% {{ opacity: 0; }}
      }}
      .screen-flash {{
        animation: screen-flash {slot:.1f}s linear infinite;
      }}
      @keyframes light-flicker {{
        0%, 100% {{ opacity: 0.92; }}
        48% {{ opacity: 0.55; }}
        52% {{ opacity: 0.95; }}
        77% {{ opacity: 0.72; }}
        80% {{ opacity: 0.98; }}
      }}
      .ceiling-light {{
        animation: light-flicker 3.1s linear infinite;
      }}
      @keyframes face-fire {{
        0%, 44% {{ opacity: 0; }}
        46%, 60% {{ opacity: 1; }}
        62%, 100% {{ opacity: 0; }}
      }}
      .face-fire {{
        animation: face-fire {slot:.1f}s step-end infinite;
      }}
      @keyframes crosshair-pulse {{
        0%, 43%, 58%, 100% {{ stroke: #FDE047; opacity: 0.85; }}
        46%, 52% {{ stroke: #EF4444; opacity: 1; }}
      }}
      .crosshair {{
        animation: crosshair-pulse {slot:.1f}s linear infinite;
      }}
    """

    # Geometria clássica de corredor 1993 (perspectiva central)
    corridor = '''
      <defs>
        <linearGradient id="ceilGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#1E1B18"/>
          <stop offset="100%" stop-color="#0D0B0A"/>
        </linearGradient>
        <linearGradient id="floorGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#171411"/>
          <stop offset="100%" stop-color="#3B3530"/>
        </linearGradient>
        <linearGradient id="wallL" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#574E45"/>
          <stop offset="60%" stop-color="#332D28"/>
          <stop offset="100%" stop-color="#14110F"/>
        </linearGradient>
        <linearGradient id="wallR" x1="100%" y1="0%" x2="0%" y2="0%">
          <stop offset="0%" stop-color="#574E45"/>
          <stop offset="60%" stop-color="#332D28"/>
          <stop offset="100%" stop-color="#14110F"/>
        </linearGradient>
        <linearGradient id="hudMetal" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#6B6B70"/>
          <stop offset="12%" stop-color="#525256"/>
          <stop offset="88%" stop-color="#3A3A3E"/>
          <stop offset="100%" stop-color="#27272A"/>
        </linearGradient>
        <linearGradient id="barrelMetal" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#27272A"/>
          <stop offset="30%" stop-color="#71717A"/>
          <stop offset="50%" stop-color="#D4D4D8"/>
          <stop offset="70%" stop-color="#52525B"/>
          <stop offset="100%" stop-color="#18181B"/>
        </linearGradient>
        <clipPath id="viewportClip">
          <rect x="0" y="0" width="840" height="274" rx="10"/>
        </clipPath>
      </defs>

      <g clip-path="url(#viewportClip)">
        <!-- Teto e chão -->
        <rect x="0" y="0" width="840" height="136" fill="url(#ceilGrad)"/>
        <rect x="0" y="136" width="840" height="138" fill="url(#floorGrad)"/>

        <!-- Paredes laterais em perspectiva -->
        <polygon points="0,0 326,88 326,182 0,274" fill="url(#wallL)"/>
        <polygon points="840,0 514,88 514,182 840,274" fill="url(#wallR)"/>

        <!-- Fundo do corredor (porta metálica retro) -->
        <rect x="326" y="88" width="188" height="94" fill="#1C1917" stroke="#0C0A09" stroke-width="2"/>
        <rect x="358" y="96" width="124" height="86" fill="#292524" stroke="#44403C" stroke-width="2"/>
        <line x1="420" y1="96" x2="420" y2="182" stroke="#0C0A09" stroke-width="3"/>
        <rect x="368" y="106" width="42" height="18" fill="#1C1917" stroke="#57534E" stroke-width="1"/>
        <rect x="430" y="106" width="42" height="18" fill="#1C1917" stroke="#57534E" stroke-width="1"/>

        <!-- Pilares / costelas metálicas dando sensação clássica 1993 -->
        <g stroke="#1C1917" stroke-width="2">
          <polygon points="74,0 104,0 104,274 74,274" fill="#3F3A35" opacity="0.65"/>
          <polygon points="736,0 766,0 766,274 736,274" fill="#3F3A35" opacity="0.65"/>
          <polygon points="186,0 206,0 206,274 186,274" fill="#292524" opacity="0.7"/>
          <polygon points="634,0 654,0 654,274 634,274" fill="#292524" opacity="0.7"/>
        </g>

        <!-- Linhas de tijolos/painéis nas paredes -->
        <g stroke="#1C1917" stroke-width="1.4" opacity="0.65">
          <line x1="0" y1="68" x2="326" y2="112"/>
          <line x1="0" y1="138" x2="326" y2="136"/>
          <line x1="0" y1="208" x2="326" y2="160"/>
          <line x1="840" y1="68" x2="514" y2="112"/>
          <line x1="840" y1="138" x2="514" y2="136"/>
          <line x1="840" y1="208" x2="514" y2="160"/>
        </g>

        <!-- Faixas de piso em perspectiva -->
        <g stroke="#1C1917" stroke-width="1.5" opacity="0.6">
          <line x1="160" y1="274" x2="365" y2="182"/>
          <line x1="300" y1="274" x2="395" y2="182"/>
          <line x1="420" y1="274" x2="420" y2="182"/>
          <line x1="540" y1="274" x2="445" y2="182"/>
          <line x1="680" y1="274" x2="475" y2="182"/>
          <line x1="60" y1="252" x2="780" y2="252"/>
          <line x1="145" y1="226" x2="695" y2="226"/>
          <line x1="230" y1="202" x2="610" y2="202"/>
        </g>

        <!-- Luzes de teto cintilantes -->
        <g class="ceiling-light">
          <polygon points="366,14 474,14 456,34 384,34" fill="#FEF08A" opacity="0.9"/>
          <polygon points="392,52 448,52 440,66 400,66" fill="#FDE047" opacity="0.65"/>
          <rect x="78" y="96" width="8" height="32" rx="2" fill="#EF4444" opacity="0.85"/>
          <rect x="754" y="96" width="8" height="32" rx="2" fill="#EF4444" opacity="0.85"/>
        </g>

        <!-- Alerta sutil no canto superior esquerdo (estilo título retro) -->
        <rect x="14" y="12" width="166" height="22" rx="3" fill="#09090B" fill-opacity="0.72" stroke="#52525B" stroke-width="1"/>
        <text x="24" y="27" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#FDE047">LANG-DOOM · DU3101</text>

        <!-- Mira clássica no centro -->
        <g class="crosshair" stroke-width="2" fill="none">
          <line x1="406" y1="134" x2="415" y2="134"/>
          <line x1="425" y1="134" x2="434" y2="134"/>
          <line x1="420" y1="120" x2="420" y2="129"/>
          <line x1="420" y1="139" x2="420" y2="148"/>
          <circle cx="420" cy="134" r="2" fill="#EF4444" stroke="none"/>
        </g>
    '''

    # Arma central clássica inspirada em FPS 1993 + muzzle flash
    weapon = '''
        <!-- Flash de luz do disparo no corredor -->
        <rect class="screen-flash" x="0" y="0" width="840" height="274" fill="#FDE047"/>

        <!-- Arma central em primeira pessoa -->
        <g class="weapon">
          <!-- Muzzle flash starburst (wrapper posiciona; classe .muzzle anima escala sem sobrescrever translate) -->
          <g transform="translate(420, 174)">
            <g class="muzzle">
              <polygon points="0,-58 11,-20 46,-36 19,-6 52,12 14,14 0,28 -14,14 -52,12 -19,-6 -46,-36 -11,-20" fill="#F97316"/>
              <polygon points="0,-40 7,-14 30,-24 12,-4 32,8 8,8 0,18 -8,8 -32,8 -12,-4 -30,-24 -7,-14" fill="#FEF08A"/>
              <circle cx="0" cy="-2" r="12" fill="#FFFFFF"/>
            </g>
          </g>

          <!-- Corpo da arma (estilo escopeta/blaster central simétrico) -->
          <rect x="394" y="180" width="52" height="106" rx="4" fill="#18181B"/>
          <!-- Cano duplo / trilha metálica -->
          <rect x="401" y="176" width="17" height="72" rx="2" fill="url(#barrelMetal)" stroke="#09090B" stroke-width="1.5"/>
          <rect x="422" y="176" width="17" height="72" rx="2" fill="url(#barrelMetal)" stroke="#09090B" stroke-width="1.5"/>
          <!-- Massa de mira -->
          <polygon points="417,170 423,170 421,178 419,178" fill="#EF4444"/>
          <!-- Telha/coronha de madeira escura -->
          <rect x="386" y="226" width="68" height="40" rx="5" fill="#5C3A21" stroke="#2D1B0E" stroke-width="2"/>
          <line x1="392" y1="234" x2="448" y2="234" stroke="#3E2513" stroke-width="2"/>
          <line x1="392" y1="244" x2="448" y2="244" stroke="#3E2513" stroke-width="2"/>
          <line x1="392" y1="254" x2="448" y2="254" stroke="#3E2513" stroke-width="2"/>
          <!-- Luva/mão estilo retro na base -->
          <rect x="372" y="256" width="96" height="32" rx="8" fill="#3F3F46" stroke="#18181B" stroke-width="2"/>
          <rect x="388" y="258" width="64" height="14" rx="4" fill="#71717A" opacity="0.5"/>
        </g>
      </g>
    '''

    # HUD inferior clássico (beveled steel bar)
    hud = f'''
      <!-- Barra HUD inferior estilo Doom (1993) -->
      <rect x="0" y="274" width="840" height="66" rx="0" fill="url(#hudMetal)"/>
      <line x1="0" y1="274" x2="840" y2="274" stroke="#A1A1AA" stroke-width="2"/>
      <line x1="0" y1="276" x2="840" y2="276" stroke="#18181B" stroke-width="2"/>

      <!-- Separadores verticais chanfrados -->
      <line x1="150" y1="276" x2="150" y2="340" stroke="#18181B" stroke-width="2"/>
      <line x1="252" y1="276" x2="252" y2="340" stroke="#18181B" stroke-width="2"/>
      <line x1="372" y1="276" x2="372" y2="340" stroke="#18181B" stroke-width="2"/>
      <line x1="468" y1="276" x2="468" y2="340" stroke="#18181B" stroke-width="2"/>
      <line x1="606" y1="276" x2="606" y2="340" stroke="#18181B" stroke-width="2"/>
      <line x1="708" y1="276" x2="708" y2="340" stroke="#18181B" stroke-width="2"/>

      <!-- AMMO -->
      {''.join(hud_ammo_svg)}
      <text x="76" y="330" text-anchor="middle" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#D4D4D8">AMMO</text>

      <!-- HEALTH -->
      <text x="201" y="311" text-anchor="middle" font-family="Courier New,monospace" font-size="23" font-weight="900" fill="#DC2626">100%</text>
      <text x="201" y="330" text-anchor="middle" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#D4D4D8">HEALTH</text>

      <!-- TARGET / LANGUAGE -->
      <rect x="264" y="284" width="96" height="46" rx="2" fill="#18181B" stroke="#3F3F46" stroke-width="1"/>
      {''.join(hud_targets_svg)}

      <!-- Rosto pixel-art original (dev de capacete) -->
      <g transform="translate(394, 281)">
        <rect x="0" y="0" width="52" height="52" fill="#18181B" stroke="#71717A" stroke-width="1.5"/>
        <!-- Capacete/cabelo -->
        <rect x="10" y="6" width="32" height="10" fill="#475569"/>
        <rect x="8" y="10" width="36" height="6" fill="#334155"/>
        <!-- Rosto -->
        <rect x="12" y="16" width="28" height="28" fill="#F1C27D"/>
        <!-- Olhos normal -->
        <rect x="17" y="24" width="5" height="5" fill="#1E293B"/>
        <rect x="30" y="24" width="5" height="5" fill="#1E293B"/>
        <!-- Boca normal (sorriso confiante) -->
        <rect x="20" y="35" width="12" height="3" fill="#78350F"/>
        <!-- Expressão no disparo (olhos amarelos / grito) -->
        <g class="face-fire">
          <rect x="16" y="23" width="7" height="7" fill="#FDE047"/>
          <rect x="29" y="23" width="7" height="7" fill="#FDE047"/>
          <rect x="18" y="33" width="16" height="7" fill="#FFFFFF" stroke="#7F1D1D" stroke-width="1"/>
        </g>
        <!-- Óculos/visor discreto -->
        <rect x="12" y="14" width="28" height="4" fill="#2563EB"/>
      </g>

      <!-- KILLS -->
      {''.join(hud_kills_svg)}
      <text x="556" y="330" text-anchor="middle" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#D4D4D8">STACK</text>

      <!-- ARMOR -->
      <text x="657" y="311" text-anchor="middle" font-family="Courier New,monospace" font-size="23" font-weight="900" fill="#DC2626">100%</text>
      <text x="657" y="330" text-anchor="middle" font-family="Courier New,monospace" font-size="11" font-weight="900" fill="#D4D4D8">ARMOR</text>

      <!-- Mini slots das linguagens (1..6) -->
      {''.join(hud_slots_svg)}
    '''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="340" viewBox="0 0 840 340" role="img" aria-label="Animação estilo Doom atirando nas linguagens de programação de Eduardo Moraes Trevisan">
  <style>
    {common_css}
    {''.join(css_parts)}
  </style>
  <defs>
    <clipPath id="outerCardClip">
      <rect width="840" height="340" rx="10"/>
    </clipPath>
  </defs>
  <g clip-path="url(#outerCardClip)">
    {corridor}
    {''.join(targets_svg)}
    {weapon}
    {hud}
  </g>
  <rect x="0.75" y="0.75" width="838.5" height="338.5" rx="10" fill="none" stroke="#30363D" stroke-width="1.5"/>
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
    print(f"Gerado {out_path} com {len(items)} linguagens: {[k for k, _ in items]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
