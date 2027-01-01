#!/usr/bin/env python3
"""
Gera cards de estatísticas do GitHub em SVG (temas claro e escuro),
coerentes com o visual de languages-light.svg / languages-dark.svg.

Variáveis de ambiente:
  - GITHUB_LOGIN: login do GitHub (padrão: Du3101)
  - GITHUB_TOKEN: token prioritário (no Actions, secrets.GITHUB_TOKEN)
  - PORTFOLIO_READ_TOKEN: fallback caso GITHUB_TOKEN falhe ou esteja ausente
  - OUTPUT_DIR: pasta de saída dos SVGs (padrão: assets)

Flags:
  - --from-json <arquivo>: lê métricas agregadas de um JSON local (modo offline)
  - --force: ignora o cache assets/.stats.sig e regenera os SVGs
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple


GRAPHQL_URL = "https://api.github.com/graphql"

OVERVIEW_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionYears
      contributionCalendar { totalContributions }
    }
    repositoriesContributedTo(
      includeUserRepositories: true
      privacy: PUBLIC
      contributionTypes: [COMMIT, PULL_REQUEST, PULL_REQUEST_REVIEW]
      first: 100
    ) {
      totalCount
    }
  }
}
"""


def fmt_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def gh_graphql(query: str, variables: Dict[str, object], token: str) -> Dict[str, object]:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "Du3101-Portfolio-Stats-SVG",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("errors"):
        msg = "; ".join(str(err.get("message", err)) for err in body["errors"])
        raise RuntimeError(f"Erro GraphQL: {msg}")
    data = body.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("Resposta GraphQL inválida (campo 'data' ausente).")
    return data


def _fetch_metrics_with_token(login: str, token: str) -> Dict[str, int]:
    overview = gh_graphql(OVERVIEW_QUERY, {"login": login}, token)
    user = overview.get("user")
    if not isinstance(user, dict):
        raise RuntimeError(f"Usuário '{login}' não encontrado na GraphQL API.")

    cc = user["contributionsCollection"]
    years: List[int] = sorted({int(y) for y in cc["contributionYears"]})
    contributions_12m = int(cc["contributionCalendar"]["totalContributions"])
    public_repos_contributed = int(user["repositoriesContributedTo"]["totalCount"])

    total_contributions = 0
    public_commits = 0
    public_prs = 0
    public_reviews = 0

    if years:
        aliases: List[str] = []
        var_defs: List[str] = ["$login: String!"]
        variables: Dict[str, object] = {"login": login}
        for year in years:
            f_var = f"f{year}"
            t_var = f"t{year}"
            var_defs.append(f"${f_var}: DateTime!")
            var_defs.append(f"${t_var}: DateTime!")
            variables[f_var] = f"{year}-01-01T00:00:00Z"
            variables[t_var] = f"{year}-12-31T23:59:59Z"
            aliases.append(
                f"y{year}: contributionsCollection(from: ${f_var}, to: ${t_var}) {{"
                " totalCommitContributions"
                " restrictedContributionsCount"
                " totalPullRequestContributions"
                " totalPullRequestReviewContributions"
                " contributionCalendar { totalContributions }"
                " }"
            )
        yearly_query = f"query({', '.join(var_defs)}) {{ user(login: $login) {{ {' '.join(aliases)} }} }}"
        yearly_data = gh_graphql(yearly_query, variables, token)["user"]
        for year in years:
            entry = yearly_data[f"y{year}"]
            total_contributions += int(entry["contributionCalendar"]["totalContributions"])
            public_commits += int(entry["totalCommitContributions"])
            public_prs += int(entry["totalPullRequestContributions"])
            public_reviews += int(entry["totalPullRequestReviewContributions"])

    return {
        "total_contributions": total_contributions,
        "contributions_12m": contributions_12m,
        "public_commits": public_commits,
        "public_prs": public_prs,
        "public_reviews": public_reviews,
        "public_repos_contributed": public_repos_contributed,
    }


def collect_metrics(login: str, tokens: List[Tuple[str, Optional[str]]]) -> Dict[str, int]:
    last_err: Optional[Exception] = None
    tried = False
    for label, token in tokens:
        if not token:
            continue
        tried = True
        try:
            metrics = _fetch_metrics_with_token(login, token)
            print(f"Estatísticas coletadas via GraphQL usando {label}.")
            return metrics
        except (urllib.error.HTTPError, urllib.error.URLError, RuntimeError, KeyError) as exc:
            print(f"Aviso: falha ao consultar GraphQL com {label} ({exc}).", file=sys.stderr)
            last_err = exc
    if not tried:
        raise RuntimeError("Nenhum token configurado (GITHUB_TOKEN ou PORTFOLIO_READ_TOKEN).")
    raise RuntimeError(f"Não foi possível coletar estatísticas via GraphQL: {last_err}")


def icon_activity(color: str) -> str:
    return (
        f'<rect x="1.5" y="2.5" width="13" height="12" rx="2" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<line x1="1.5" y1="6.2" x2="14.5" y2="6.2" stroke="{color}" stroke-width="1.4"/>'
        f'<line x1="5" y1="1.2" x2="5" y2="4" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
        f'<line x1="11" y1="1.2" x2="11" y2="4" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
        f'<rect x="4.5" y="8.6" width="2.2" height="2.2" rx="0.5" fill="{color}"/>'
        f'<rect x="9.3" y="8.6" width="2.2" height="2.2" rx="0.5" fill="{color}"/>'
    )


def icon_commit(color: str) -> str:
    return (
        f'<line x1="1" y1="8" x2="4.8" y2="8" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>'
        f'<line x1="11.2" y1="8" x2="15" y2="8" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>'
        f'<circle cx="8" cy="8" r="3.1" fill="none" stroke="{color}" stroke-width="1.6"/>'
    )


def icon_pr(color: str) -> str:
    return (
        f'<circle cx="4.2" cy="3.8" r="1.9" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<circle cx="4.2" cy="12.2" r="1.9" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<circle cx="11.8" cy="12.2" r="1.9" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<line x1="4.2" y1="5.7" x2="4.2" y2="10.3" stroke="{color}" stroke-width="1.5"/>'
        f'<path d="M11.8 10.3V6.3a2.5 2.5 0 0 0-2.5-2.5H7.6" fill="none" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
        f'<polyline points="9,2.2 7.2,3.8 9,5.4" fill="none" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def icon_review(color: str) -> str:
    return (
        f'<circle cx="8" cy="8" r="6.2" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<polyline points="5.2,8.2 7.1,10.2 10.9,6.0" fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def render_svg(metrics: Dict[str, int], dark: bool, date_str: str) -> str:
    bg = "#0D1117" if dark else "#FFFFFF"
    card_border = "#30363D" if dark else "#D0D7DE"
    tile_bg = "#161B22" if dark else "#F6F8FA"
    tile_border = "#21262D" if dark else "#D8DEE4"
    title_col = "#60A5FA" if dark else "#2563EB"
    text_col = "#F0F6FC" if dark else "#0F172A"
    sub_col = "#8B949E" if dark else "#57606A"

    c_activity = "#60A5FA" if dark else "#2563EB"
    c_commit = "#34D399" if dark else "#059669"
    c_pr = "#A78BFA" if dark else "#7C3AED"
    c_review = "#FBBF24" if dark else "#D97706"

    repos = int(metrics["public_repos_contributed"])
    repo_label = f"em {fmt_int(repos)} repositório" if repos == 1 else f"em {fmt_int(repos)} repositórios"
    contrib_12m_label = f"{fmt_int(metrics['contributions_12m'])} nos últimos 12 meses"

    cards = [
        ("Contribuições Totais", fmt_int(metrics["total_contributions"]), contrib_12m_label, icon_activity(c_activity)),
        ("Commits Públicos", fmt_int(metrics["public_commits"]), repo_label, icon_commit(c_commit)),
        ("Pull Requests", fmt_int(metrics["public_prs"]), "repositórios públicos", icon_pr(c_pr)),
        ("Code Reviews", fmt_int(metrics["public_reviews"]), "revisões de PR", icon_review(c_review)),
    ]

    width, height = 840, 188
    tile_w, tile_h = 182, 80
    xs = [32, 230, 428, 626]

    tile_parts: List[str] = []
    for x, (label, value, subtitle, icon) in zip(xs, cards):
        tile_parts.append(
            f'<g transform="translate({x}, 62)">'
            f'<rect width="{tile_w}" height="{tile_h}" rx="8" fill="{tile_bg}" stroke="{tile_border}" stroke-width="1"/>'
            f'<g transform="translate(14, 13)">{icon}</g>'
            f'<text x="36" y="25" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="600" fill="{sub_col}">{label}</text>'
            f'<text x="14" y="53" font-family="Segoe UI, Arial, sans-serif" font-size="24" font-weight="700" fill="{text_col}">{value}</text>'
            f'<text x="14" y="70" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="500" fill="{sub_col}">{subtitle}</text>'
            f'</g>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Estatísticas do GitHub — Eduardo Moraes Trevisan">
  <rect width="{width}" height="{height}" rx="12" fill="{bg}" stroke="{card_border}" stroke-width="1.5"/>
  <text x="32" y="36" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" fill="{title_col}">Estatísticas do GitHub</text>
  <text x="{width - 32}" y="36" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="11.5" fill="{sub_col}">Atualizado em {date_str}</text>
  <line x1="32" y1="48" x2="{width - 32}" y2="48" stroke="{card_border}" stroke-width="1"/>

  {''.join(tile_parts)}

  <line x1="32" y1="156" x2="{width - 32}" y2="156" stroke="{card_border}" stroke-width="1" stroke-opacity="0.6"/>
  <text x="32" y="174" font-family="Segoe UI, Arial, sans-serif" font-size="11" fill="{sub_col}">Métricas agregadas via GitHub GraphQL API (inclui contribuições privadas sem expor repositórios).</text>
</svg>
'''


def main() -> int:
    login = os.environ.get("GITHUB_LOGIN", "Du3101").strip()
    out_dir = Path(os.environ.get("OUTPUT_DIR", "assets"))
    out_dir.mkdir(parents=True, exist_ok=True)

    if "--from-json" in sys.argv:
        idx = sys.argv.index("--from-json")
        raw = json.loads(Path(sys.argv[idx + 1]).read_text(encoding="utf-8"))
        metrics = {
            "total_contributions": int(raw["total_contributions"]),
            "contributions_12m": int(raw["contributions_12m"]),
            "public_commits": int(raw["public_commits"]),
            "public_prs": int(raw["public_prs"]),
            "public_reviews": int(raw["public_reviews"]),
            "public_repos_contributed": int(raw["public_repos_contributed"]),
        }
    else:
        tokens: List[Tuple[str, Optional[str]]] = [
            ("GITHUB_TOKEN", os.environ.get("GITHUB_TOKEN", "").strip() or None),
            ("PORTFOLIO_READ_TOKEN", os.environ.get("PORTFOLIO_READ_TOKEN", "").strip() or None),
        ]
        metrics = collect_metrics(login, tokens)

    light_path = out_dir / "stats-light.svg"
    dark_path = out_dir / "stats-dark.svg"
    sig_path = out_dir / ".stats.sig"

    ordered_keys = [
        "total_contributions",
        "contributions_12m",
        "public_commits",
        "public_prs",
        "public_reviews",
        "public_repos_contributed",
    ]
    signature = json.dumps({k: metrics[k] for k in ordered_keys}, ensure_ascii=False)

    if (
        "--force" not in sys.argv
        and sig_path.exists()
        and light_path.exists()
        and dark_path.exists()
        and sig_path.read_text(encoding="utf-8").strip() == signature
    ):
        print("Estatísticas inalteradas — mantendo SVGs atuais.")
        return 0

    date_str = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y")
    light_path.write_text(render_svg(metrics, False, date_str), encoding="utf-8")
    dark_path.write_text(render_svg(metrics, True, date_str), encoding="utf-8")
    sig_path.write_text(signature, encoding="utf-8")

    print("Gerados stats-light.svg e stats-dark.svg:")
    for key in ordered_keys:
        print(f"  - {key}: {metrics[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
