#!/usr/bin/env python3
"""
Gera gráficos de rosca (donut) em SVG (temas claro e escuro) com ícones vetoriais
das linguagens mais utilizadas nos repositórios próprios e colaborativos públicos.

Variáveis de ambiente:
  - GITHUB_LOGIN: login do GitHub (padrão: Du3101)
  - PORTFOLIO_READ_TOKEN: (opcional) PAT fine-grained read-only para incluir
    repositórios privados PRÓPRIOS (type=owner). Nunca é gravado nem exibido em logs.
  - EXTRA_PUBLIC_REPOS: lista separada por vírgulas de repositórios públicos
    colaborativos (padrão: Edudu720/Memora,Edudu720/cosmic-atlas).
  - OUTPUT_DIR: pasta de saída dos SVGs (padrão: assets).
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

# Linguagens auxiliares/scripts/config excluídas para manter o gráfico focado em código de aplicação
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

# Cores oficiais reconhecíveis
LANGUAGE_COLORS: Dict[str, str] = {
    "Dart": "#0175C2",
    "Java": "#E76F00",
    "C#": "#68217A",
    "Python": "#3776AB",
    "TypeScript": "#3178C6",
    "JavaScript": "#F0DB4F",
    "HTML": "#E34F26",
    "CSS": "#2965F1",
    "C++": "#00599C",
    "C": "#555555",
    "Kotlin": "#7F52FF",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "PHP": "#777BB4",
    "Ruby": "#CC342D",
    "Swift": "#F05138",
    "SQL": "#336791",
    "Outras": "#64748B",
}

# Pequenos ícones vetoriais em caixa 16x16 (100% self-contained, zero dependências externas)
def get_logo_svg(lang: str, color: str, dark: bool) -> str:
    fg = "#FFFFFF"
    if lang == "JavaScript":
        return (
            '<rect width="16" height="16" rx="3" fill="#F0DB4F"/>'
            '<text x="11.2" y="12.7" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="8.2" font-weight="800" fill="#1F2937">JS</text>'
        )
    if lang == "TypeScript":
        return (
            '<rect width="16" height="16" rx="3" fill="#3178C6"/>'
            '<text x="8.3" y="12.2" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="8" font-weight="800" fill="#FFFFFF">TS</text>'
        )
    if lang == "C#":
        return (
            '<rect width="16" height="16" rx="3" fill="#68217A"/>'
            '<text x="8" y="11.8" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="8.1" font-weight="800" fill="#FFFFFF">C#</text>'
        )
    if lang == "Dart":
        return (
            '<rect width="16" height="16" rx="3" fill="#01243D"/>'
            '<polygon points="3.5,8 8,3.5 13,5 13,11 8,13" fill="#0175C2"/>'
            '<polygon points="8,3.5 13,5 8.2,9.8 3.5,8" fill="#40C4FF"/>'
        )
    if lang == "Java":
        return (
            '<rect width="16" height="16" rx="3" fill="#FFF3E0" stroke="#E76F00" stroke-width="0.6"/>'
            '<path d="M4.2 8.2h6.1v2.6a2.6 2.6 0 0 1-2.6 2.6H6.8a2.6 2.6 0 0 1-2.6-2.6V8.2z" fill="#E76F00"/>'
            '<path d="M10.3 8.8h1a1.3 1.3 0 0 1 0 2.6h-1" fill="none" stroke="#E76F00" stroke-width="1"/>'
            '<path d="M6.2 6.8c-.4-.9.6-1.4.2-2.4M8.4 6.8c-.4-.9.6-1.4.2-2.4" fill="none" stroke="#2563EB" stroke-width="1" stroke-linecap="round"/>'
        )
    if lang == "Python":
        return (
            '<rect width="16" height="16" rx="3" fill="#0F172A"/>'
            '<path d="M8 2.6c-2.6 0-2.4 1.1-2.4 1.1v1.4h2.5v.6H4.6S2.6 5.5 2.6 8s1.7 2.4 1.7 2.4h1V9.1s-.1-1.7 1.7-1.7h2.6s1.6 0 1.6-1.5V4.2S11.5 2.6 8 2.6zm-1.2 1a.5.5 0 1 1 0 1 .5.5 0 0 1 0-1z" fill="#3776AB"/>'
            '<path d="M8 13.4c2.6 0 2.4-1.1 2.4-1.1v-1.4H7.9v-.6h3.5s2 .2 2-2.3-1.7-2.4-1.7-2.4h-1v1.3s.1 1.7-1.7 1.7H6.4s-1.6 0-1.6 1.5v1.7S4.5 13.4 8 13.4zm1.2-1a.5.5 0 1 1 0-1 .5.5 0 0 1 0 1z" fill="#FFD43B"/>'
        )
    if lang == "HTML":
        return (
            '<polygon points="2.5,2 13.5,2 12.5,12.8 8,14.2 3.5,12.8" fill="#E34F26"/>'
            '<text x="8" y="10.8" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="7.2" font-weight="800" fill="#FFFFFF">H</text>'
        )
    if lang == "CSS":
        return (
            '<polygon points="2.5,2 13.5,2 12.5,12.8 8,14.2 3.5,12.8" fill="#2965F1"/>'
            '<text x="8" y="10.8" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
            'font-size="7.2" font-weight="800" fill="#FFFFFF">C</text>'
        )
    # Ícone genérico limpo para demais linguagens
    letter = lang[0].upper()
    return (
        f'<rect width="16" height="16" rx="3" fill="{color}"/>'
        f'<text x="8" y="11.7" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="8.6" font-weight="700" fill="{fg}">{letter}</text>'
    )


def gh_get(url: str, token: str | None) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Du3101-Portfolio-Languages-SVG",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def collect_languages(
    login: str, token: str | None, extra_public_repos: List[str]
) -> Tuple[Dict[str, int], bool]:
    totals: Dict[str, int] = {}
    used_private_token = False

    repo_names: List[str] = []
    if token:
        try:
            page = 1
            while True:
                data = gh_get(
                    f"https://api.github.com/user/repos?type=owner&per_page=100&page={page}",
                    token,
                )
                if not data:
                    break
                for r in data:
                    full = r["full_name"]
                    if r.get("fork") or r.get("archived"):
                        continue
                    if full.lower() == f"{login}/{login}".lower():
                        continue
                    repo_names.append(full)
                if len(data) < 100:
                    break
                page += 1
            used_private_token = True
        except urllib.error.HTTPError as exc:
            print(f"Aviso: falha ao consultar /user/repos ({exc.code}); usando apenas repositórios públicos.", file=sys.stderr)
            repo_names = []

    if not repo_names:
        data = gh_get(
            f"https://api.github.com/users/{login}/repos?per_page=100", None
        )
        for r in data:
            full = r["full_name"]
            if r.get("fork") or r.get("archived"):
                continue
            if full.lower() == f"{login}/{login}".lower():
                continue
            repo_names.append(full)

    # Adiciona repositórios colaborativos públicos explicitamente listados
    seen = {n.lower() for n in repo_names}
    for extra in extra_public_repos:
        extra = extra.strip()
        if extra and extra.lower() not in seen:
            repo_names.append(extra)
            seen.add(extra.lower())

    print(f"Agregando linguagens de {len(repo_names)} repositório(s) (token privado ativo: {used_private_token}).")

    for full in repo_names:
        try:
            # Para repos públicos externos, não precisa enviar token se não for do próprio owner
            req_token = token if full.lower().startswith(f"{login.lower()}/") else None
            langs = gh_get(f"https://api.github.com/repos/{full}/languages", req_token)
            for lang, size in langs.items():
                if lang in EXCLUDED_LANGUAGES:
                    continue
                totals[lang] = totals.get(lang, 0) + int(size)
        except urllib.error.HTTPError as exc:
            # Nunca imprime nome de repositório privado em caso de erro
            label = full if (not used_private_token or not full.lower().startswith(f"{login.lower()}/")) else "repositório próprio"
            print(f"Aviso: ignorando {label} (HTTP {exc.code}).", file=sys.stderr)

    return totals, used_private_token


def aggregate_top(totals: Dict[str, int], max_slices: int = 8) -> List[Tuple[str, int, float]]:
    grand = sum(totals.values())
    if grand <= 0:
        return []
    ordered = sorted(totals.items(), key=lambda x: x[1], reverse=True)
    main = ordered[:max_slices]
    rest = sum(v for _, v in ordered[max_slices:])
    items: List[Tuple[str, int, float]] = [(k, v, (v / grand) * 100.0) for k, v in main]
    if rest > 0:
        items.append(("Outras", rest, (rest / grand) * 100.0))
    return items


def donut_arc(cx: float, cy: float, r_out: float, r_in: float, start_deg: float, end_deg: float) -> str:
    # Evita arco degenerado de 360 graus exatos
    if end_deg - start_deg >= 359.99:
        end_deg = start_deg + 359.95
    rad = math.pi / 180.0
    a1, a2 = (start_deg - 90.0) * rad, (end_deg - 90.0) * rad
    x1_o, y1_o = cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)
    x2_o, y2_o = cx + r_out * math.cos(a2), cy + r_out * math.sin(a2)
    x1_i, y1_i = cx + r_in * math.cos(a2), cy + r_in * math.sin(a2)
    x2_i, y2_i = cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)
    large = 1 if (end_deg - start_deg) > 180.0 else 0
    return (
        f"M {x1_o:.2f} {y1_o:.2f} "
        f"A {r_out:.2f} {r_out:.2f} 0 {large} 1 {x2_o:.2f} {y2_o:.2f} "
        f"L {x1_i:.2f} {y1_i:.2f} "
        f"A {r_in:.2f} {r_in:.2f} 0 {large} 0 {x2_i:.2f} {y2_i:.2f} Z"
    )


def render_svg(items: List[Tuple[str, int, float]], dark: bool, scope_note: str, date_str: str) -> str:
    bg = "#0D1117" if dark else "#FFFFFF"
    card_border = "#30363D" if dark else "#D0D7DE"
    title_col = "#60A5FA" if dark else "#2563EB"
    text_col = "#F0F6FC" if dark else "#0F172A"
    sub_col = "#8B949E" if dark else "#57606A"
    bar_bg = "#21262D" if dark else "#E2E8F0"
    sep = bg

    width, height = 840, 326
    cx, cy = 148, 174
    r_out, r_in = 96, 56

    paths: List[str] = []
    angle = 0.0
    for lang, _, pct in items:
        sweep = (pct / 100.0) * 360.0
        color = LANGUAGE_COLORS.get(lang, "#64748B")
        d = donut_arc(cx, cy, r_out, r_in, angle, angle + sweep)
        paths.append(
            f'<path d="{d}" fill="{color}" stroke="{sep}" stroke-width="2">'
            f'<title>{lang}: {pct:.1f}%</title></path>'
        )
        angle += sweep

    # Legenda em 2 colunas organizadas à direita (até 8–9 itens)
    legend_parts: List[str] = []
    col_x = [292, 564]
    start_y = 76
    row_h = 44
    per_col = math.ceil(len(items) / 2) if len(items) > 5 else len(items)

    for idx, (lang, _, pct) in enumerate(items):
        col = idx // per_col if len(items) > 5 else 0
        row = idx % per_col if len(items) > 5 else idx
        x = col_x[col]
        y = start_y + row * row_h
        color = LANGUAGE_COLORS.get(lang, "#64748B")
        bar_w = 224 if len(items) > 5 else 440
        fill_w = max(4.0, (pct / 100.0) * bar_w)
        logo = get_logo_svg(lang, color, dark)
        safe_lang = lang.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        pct_str = f"{pct:.1f}%".replace(".", ",")

        legend_parts.append(
            f'<g transform="translate({x}, {y})">'
            f'<g transform="translate(0, 0)">{logo}</g>'
            f'<text x="24" y="12.5" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="600" fill="{text_col}">{safe_lang}</text>'
            f'<text x="{bar_w}" y="12.5" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="12.5" font-weight="600" fill="{sub_col}">{pct_str}</text>'
            f'<rect x="0" y="21" width="{bar_w}" height="6" rx="3" fill="{bar_bg}"/>'
            f'<rect x="0" y="21" width="{fill_w:.1f}" height="6" rx="3" fill="{color}"/>'
            f'</g>'
        )

    top_lang = items[0][0] if items else "—"
    top_pct = f"{items[0][2]:.1f}%".replace(".", ",") if items else "0%"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Tecnologias mais utilizadas — Eduardo Moraes Trevisan">
  <rect width="{width}" height="{height}" rx="12" fill="{bg}" stroke="{card_border}" stroke-width="1.5"/>
  <text x="32" y="38" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" fill="{title_col}">Tecnologias Mais Utilizadas</text>
  <text x="{width - 32}" y="38" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="{sub_col}">Atualizado em {date_str}</text>
  <line x1="32" y1="50" x2="{width - 32}" y2="50" stroke="{card_border}" stroke-width="1"/>

  <g>{''.join(paths)}</g>
  <text x="{cx}" y="{cy - 4}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" fill="{text_col}">{top_lang}</text>
  <text x="{cx}" y="{cy + 16}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="600" fill="{sub_col}">{top_pct}</text>

  {''.join(legend_parts)}

  <line x1="32" y1="{height - 34}" x2="{width - 32}" y2="{height - 34}" stroke="{card_border}" stroke-width="1" stroke-opacity="0.6"/>
  <text x="32" y="{height - 14}" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="{sub_col}">{scope_note}</text>
</svg>
'''


def main() -> int:
    login = os.environ.get("GITHUB_LOGIN", "Du3101").strip()
    token = os.environ.get("PORTFOLIO_READ_TOKEN", "").strip() or None
    extra_raw = os.environ.get("EXTRA_PUBLIC_REPOS", "Edudu720/Memora,Edudu720/cosmic-atlas")
    extra_repos = [r.strip() for r in extra_raw.split(",") if r.strip()]
    out_dir = Path(os.environ.get("OUTPUT_DIR", "assets"))
    out_dir.mkdir(parents=True, exist_ok=True)

    # Permite gerar preview offline via JSON local (--from-json <arquivo>)
    if "--from-json" in sys.argv:
        idx = sys.argv.index("--from-json")
        payload = json.loads(Path(sys.argv[idx + 1]).read_text(encoding="utf-8"))
        totals = {k: int(v) for k, v in payload["totals"].items() if k not in EXCLUDED_LANGUAGES}
        used_private = bool(payload.get("used_private", False))
    else:
        totals, used_private = collect_languages(login, token, extra_repos)

    items = aggregate_top(totals, max_slices=8)
    if not items:
        print("Nenhuma linguagem encontrada; SVGs não alterados.", file=sys.stderr)
        return 1

    scope_note = (
        "Distribuição por volume de código nos repositórios próprios e colaborativos públicos (scripts auxiliares omitidos)."
        if used_private
        else "Distribuição por volume de código nos repositórios públicos próprios e colaborativos (scripts auxiliares omitidos)."
    )
    date_str = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y")

    # Evita commits diários desnecessários caso os percentuais não tenham mudado
    sig_file = out_dir / ".languages.sig"
    signature = json.dumps([(k, round(p, 2)) for k, _, p in items], ensure_ascii=False)
    if "--force" not in sys.argv and sig_file.exists() and sig_file.read_text(encoding="utf-8").strip() == signature:
        print("Distribuição inalterada — mantendo SVGs atuais.")
        return 0

    (out_dir / "languages-light.svg").write_text(render_svg(items, False, scope_note, date_str), encoding="utf-8")
    (out_dir / "languages-dark.svg").write_text(render_svg(items, True, scope_note, date_str), encoding="utf-8")
    sig_file.write_text(signature, encoding="utf-8")

    print("Gerados assets/languages-light.svg e assets/languages-dark.svg:")
    for lang, _, pct in items:
        print(f"  - {lang}: {pct:.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
