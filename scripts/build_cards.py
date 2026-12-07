"""Build the animated, glass-style SVG cards used by the profile README.

Reads aggregate numbers from the GitHub GraphQL API (private repositories
included, when the token can see them) and writes:

    assets/hero.svg        header card
    assets/tech.svg        tech stack with logos (scripts/icons.json, simple-icons, CC0)
    assets/projects.svg    selected-project cards
    assets/stats.svg       commits / repositories / languages
    assets/languages.svg   language breakdown

Only totals are published: no repository names, paths or descriptions.

Usage:  GH_TOKEN=<token> python scripts/build_cards.py
        python scripts/build_cards.py --static-only   (no API calls; skips stats cards)
Standard library only.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Generated output (test reports, notebooks with rendered output) skews the
# language mix, so it is left out of the language card.
EXCLUDED_LANGUAGES = {"HTML", "Jupyter Notebook"}

FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', -apple-system, sans-serif"
MONO = "'Cascadia Code', 'Fira Code', Consolas, monospace"

# ---------------------------------------------------------------- data


def graphql(query: str, variables: dict | None = None) -> dict:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GH_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.load(resp)
    if body.get("errors"):
        sys.exit(f"GraphQL error: {body['errors']}")
    return body["data"]


def collect() -> dict:
    year_start = f"{dt.date.today().year}-01-01T00:00:00Z"
    data = graphql(
        """
        query($since: GitTimestamp!) {
          viewer {
            id
            repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
              totalCount
              nodes {
                languages(first: 30, orderBy: {field: SIZE, direction: DESC}) {
                  edges { size node { name color } }
                }
                defaultBranchRef { target { ... on Commit {
                  all: history { totalCount }
                  year: history(since: $since) { totalCount }
                } } }
              }
            }
          }
        }
        """,
        {"since": year_start},
    )["viewer"]
    repos = data["repositories"]
    langs: dict[str, list] = {}
    commits = commits_year = 0
    for repo in repos["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            entry = langs.setdefault(name, [0, edge["node"]["color"] or "#94A3B8"])
            entry[0] += edge["size"]
        target = (repo["defaultBranchRef"] or {}).get("target") or {}
        commits += target.get("all", {}).get("totalCount", 0)
        commits_year += target.get("year", {}).get("totalCount", 0)
    return {
        "repos": repos["totalCount"],
        "commits": commits,
        "commits_year": commits_year,
        "languages": langs,
    }


# ---------------------------------------------------------------- shared SVG pieces

def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def defs_common(uid: str) -> str:
    """Gradients, blur filter and animations shared by all cards."""
    return f"""
  <defs>
    <linearGradient id="{uid}-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0B1023"/>
      <stop offset="1" stop-color="#111a33"/>
    </linearGradient>
    <linearGradient id="{uid}-edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity=".45"/>
      <stop offset=".5" stop-color="#ffffff" stop-opacity=".08"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity=".25"/>
    </linearGradient>
    <linearGradient id="{uid}-text" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#A5B4FC"/>
      <stop offset=".5" stop-color="#67E8F9"/>
      <stop offset="1" stop-color="#F0ABFC"/>
    </linearGradient>
    <linearGradient id="{uid}-shine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/>
      <stop offset=".5" stop-color="#fff" stop-opacity=".09"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <filter id="{uid}-blur" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="38"/>
    </filter>
  </defs>
  <style>
    .blob {{ animation: float 14s ease-in-out infinite alternate; transform-box: fill-box; transform-origin: center; }}
    .b2 {{ animation-duration: 18s; animation-delay: -6s; }}
    .b3 {{ animation-duration: 22s; animation-delay: -11s; }}
    .shine {{ animation: shine 7s ease-in-out infinite; }}
    .rise {{ animation: rise .8s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes float {{
      0%   {{ transform: translate(0,0) scale(1); }}
      50%  {{ transform: translate(40px,-25px) scale(1.15); }}
      100% {{ transform: translate(-30px,20px) scale(.92); }}
    }}
    @keyframes shine {{ 0%,55% {{ transform: translateX(-120%); }} 100% {{ transform: translateX(220%); }} }}
    @keyframes rise  {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>"""


def backdrop(uid: str, w: int, h: int, blobs: list[tuple[int, int, int, str]]) -> str:
    circles = "\n".join(
        f'    <circle class="blob b{i % 3 + 1}" cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity=".55"/>'
        for i, (x, y, r, c) in enumerate(blobs)
    )
    return f"""
  <clipPath id="{uid}-clip"><rect width="{w}" height="{h}" rx="22"/></clipPath>
  <g clip-path="url(#{uid}-clip)">
    <rect width="{w}" height="{h}" fill="url(#{uid}-bg)"/>
    <g filter="url(#{uid}-blur)">
{circles}
    </g>
  </g>"""


def glass(uid: str, x: float, y: float, w: float, h: float, rx: int = 18, shine: bool = True) -> str:
    sid = f"{uid}-g{int(x)}{int(y)}"
    sweep = (
        f'<clipPath id="{sid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>'
        f'<g clip-path="url(#{sid})"><rect class="shine" x="{x}" y="{y}" width="{w * 0.45}" height="{h}" '
        f'fill="url(#{uid}-shine)" transform="skewX(-18)"/></g>'
        if shine else ""
    )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="#ffffff" fill-opacity=".06" '
        f'stroke="url(#{uid}-edge)" stroke-width="1.2"/>{sweep}'
    )


def svg(w: int, h: int, title: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>{body}\n</svg>\n'
    )


# ---------------------------------------------------------------- stats

ICONS = {
    # 24x24 stroke icons (Lucide-style, MIT)
    "commit": '<circle cx="12" cy="12" r="3.2"/><path d="M3 12h5.8M15.2 12H21"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "repo": '<path d="M5 4.5A1.5 1.5 0 0 1 6.5 3H19v15H6.5A1.5 1.5 0 0 0 5 19.5z"/><path d="M5 19.5A1.5 1.5 0 0 0 6.5 21H19v-3"/>',
    "code": '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M13.5 4l-3 16"/>',
}


def stats(d: dict) -> str:
    uid, w, h = "stats", 495, 215
    year = dt.date.today().year
    shown = [k for k in d["languages"] if k not in EXCLUDED_LANGUAGES]
    tiles = [
        ("commit", f"{d['commits']:,}", "Total commits"),
        ("calendar", f"{d['commits_year']:,}", f"Commits in {year}"),
        ("repo", str(d["repos"]), "Repositories"),
        ("code", str(len(shown)), "Languages"),
    ]
    tw, th, gap, x0, y0 = 207, 62, 13, 27, 70
    parts = []
    for i, (icon, value, label) in enumerate(tiles):
        tx = x0 + (i % 2) * (tw + gap)
        ty = y0 + (i // 2) * (th + gap)
        parts.append(
            f'<g class="rise" style="animation-delay:{0.2 + i * 0.12:.2f}s">'
            + glass(uid, tx, ty, tw, th, rx=14, shine=False)
            + f'<g transform="translate({tx + 16},{ty + 19})" fill="none" stroke="#67E8F9" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>'
            f'<text x="{tx + 54}" y="{ty + 30}" font-family="{FONT}" font-size="22" font-weight="800" '
            f'fill="url(#{uid}-text)">{esc(value)}</text>'
            f'<text x="{tx + 54}" y="{ty + 48}" font-family="{FONT}" font-size="12" fill="#94A3B8">{esc(label)}</text></g>'
        )
    body = defs_common(uid) + backdrop(uid, w, h, [(60, 30, 90, "#4F46E5"), (450, 190, 100, "#0891B2"),
                                                    (300, 0, 70, "#C026D3")]) + f"""
  {glass(uid, 1, 1, w - 2, h - 2, rx=22)}
  <text class="rise" x="28" y="45" font-family="{FONT}" font-size="17" font-weight="700" fill="#F1F5F9">GitHub stats</text>
  <text class="rise" x="{w - 28}" y="45" text-anchor="end" font-family="{FONT}" font-size="11" fill="#64748B">all repositories, incl. private</text>
  {''.join(parts)}"""
    return svg(w, h, "GitHub stats", body)


def languages(d: dict) -> str:
    uid, w, h = "langs", 495, 215
    items = sorted(((k, v) for k, v in d["languages"].items() if k not in EXCLUDED_LANGUAGES),
                   key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in items) or 1
    top = items[:8]
    other = total - sum(v[0] for _, v in top)

    bar_x, bar_y, bar_w = 28, 66, w - 56
    segs, cx = [], bar_x
    rows = [(k, v[0] / total, v[1]) for k, v in top]
    if other > 0:
        rows.append(("Other", other / total, "#475569"))
    for i, (name, share, color) in enumerate(rows):
        sw = bar_w * share
        segs.append(f'<rect class="grow" x="{cx:.1f}" y="{bar_y}" width="{sw:.1f}" height="12" fill="{color}" '
                    f'style="animation-delay:{0.15 + i * 0.07:.2f}s"/>')
        cx += sw

    legend = []
    for i, (name, share, color) in enumerate(rows[:10]):
        col, row = i % 2, i // 2
        lx, ly = 30 + col * 222, 112 + row * 22
        legend.append(
            f'<g class="rise" style="animation-delay:{0.5 + i * 0.06:.2f}s">'
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" font-family="{FONT}" font-size="13" fill="#E2E8F0">{esc(name)}</text>'
            f'<text x="{lx + 200}" y="{ly}" text-anchor="end" font-family="{MONO}" font-size="12" '
            f'fill="#94A3B8">{share * 100:.1f}%</text></g>'
        )
    body = defs_common(uid) + f"""
  <style>
    .grow {{ transform-box: view-box; transform-origin: {bar_x}px 0;
            animation: grow 1.2s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes grow {{ from {{ transform: scaleX(0); }} }}
  </style>""" + backdrop(uid, w, h, [(440, 20, 90, "#C026D3"), (40, 200, 100, "#0891B2"),
                                    (260, 230, 70, "#4F46E5")]) + f"""
  {glass(uid, 1, 1, w - 2, h - 2, rx=22)}
  <text class="rise" x="28" y="45" font-family="{FONT}" font-size="17" font-weight="700" fill="#F1F5F9">Most used languages</text>
  <clipPath id="{uid}-bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="12" rx="6"/></clipPath>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="12" rx="6" fill="#fff" fill-opacity=".08"/>
  <g clip-path="url(#{uid}-bar)">{''.join(segs)}</g>
  {''.join(legend)}"""
    return svg(w, h, "Most used languages", body)


# ---------------------------------------------------------------- hero

def hero() -> str:
    uid, w, h = "hero", 1000, 250

    # integration flow on the right: REST -> Kafka -> Camel -> Snowflake
    nodes = [("REST", 680, 62), ("Kafka", 880, 98), ("Camel", 690, 160), ("Snowflake", 875, 196)]
    paths = []
    for n, (a, b) in enumerate([(0, 1), (1, 2), (2, 3)]):
        (_, x1, y1), (_, x2, y2) = nodes[a], nodes[b]
        d = f"M{x1},{y1} C{(x1 + x2) / 2},{y1} {(x1 + x2) / 2},{y2} {x2},{y2}"
        paths.append(
            f'<path d="{d}" fill="none" stroke="#67E8F9" stroke-opacity=".18" stroke-width="2"/>'
            f'<path class="flow" d="{d}" fill="none" stroke="url(#{uid}-text)" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-dasharray="6 14" style="animation-delay:{-n * 0.6}s"/>'
            f'<circle r="4.5" fill="#F0ABFC" filter="url(#{uid}-glow)"><animateMotion dur="3s" begin="-{n * 0.9}s" '
            f'repeatCount="indefinite" path="{d}"/></circle>'
        )
    node_svg = []
    for i, (label, nx, ny) in enumerate(nodes):
        nw = 28 + len(label) * 8
        node_svg.append(
            f'<g class="rise" style="animation-delay:{0.4 + i * 0.15:.2f}s">'
            f'<circle class="pulse" cx="{nx}" cy="{ny}" r="18" fill="none" stroke="#67E8F9" stroke-opacity=".5" '
            f'style="animation-delay:{-i * 0.7:.1f}s"/>'
            f'<rect x="{nx - nw / 2:.0f}" y="{ny - 15}" width="{nw:.0f}" height="30" rx="10" fill="#0F172A" '
            f'fill-opacity=".8" stroke="url(#{uid}-edge)"/>'
            f'<text x="{nx}" y="{ny + 5}" text-anchor="middle" font-family="{MONO}" font-size="13" '
            f'fill="#E0F2FE">{esc(label)}</text></g>'
        )

    body = defs_common(uid) + f"""
  <defs>
    <linearGradient id="{uid}-shimmer" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="420" y2="0" spreadMethod="reflect">
      <stop offset="0" stop-color="#A5B4FC"/>
      <stop offset=".35" stop-color="#67E8F9"/>
      <stop offset=".55" stop-color="#ffffff"/>
      <stop offset=".75" stop-color="#F0ABFC"/>
      <stop offset="1" stop-color="#A5B4FC"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="840 0" dur="7s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="{uid}-border" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#818CF8"><animate attributeName="stop-color" values="#818CF8;#22D3EE;#E879F9;#818CF8" dur="8s" repeatCount="indefinite"/></stop>
      <stop offset=".5" stop-color="#ffffff" stop-opacity=".06"/>
      <stop offset="1" stop-color="#22D3EE"><animate attributeName="stop-color" values="#22D3EE;#E879F9;#818CF8;#22D3EE" dur="8s" repeatCount="indefinite"/></stop>
    </linearGradient>
    <pattern id="{uid}-dots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="#ffffff" fill-opacity=".07"/>
      <animateTransform attributeName="patternTransform" type="translate" from="0 0" to="22 22" dur="6s" repeatCount="indefinite"/>
    </pattern>
    <filter id="{uid}-glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="2.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .flow {{ animation: dash 1.6s linear infinite; }}
    .pulse {{ animation: pulse 2.8s ease-out infinite; transform-box: fill-box; transform-origin: center; }}
    .ring {{ animation: pulse 2s ease-out infinite; transform-box: fill-box; transform-origin: center; }}
    @keyframes dash  {{ to {{ stroke-dashoffset: -40; }} }}
    @keyframes pulse {{ 0% {{ transform: scale(.7); opacity: .9; }} 100% {{ transform: scale(2.2); opacity: 0; }} }}
  </style>""" + backdrop(uid, w, h, [(120, 30, 130, "#4F46E5"), (560, 270, 150, "#0891B2"),
                                    (940, 20, 120, "#C026D3"), (340, 150, 90, "#2563EB")]) + f"""
  <rect x="0" y="0" width="{w}" height="{h}" rx="22" fill="url(#{uid}-dots)"/>
  <rect x="20" y="20" width="{w - 40}" height="{h - 40}" rx="20" fill="#ffffff" fill-opacity=".05"
        stroke="url(#{uid}-border)" stroke-width="1.6"/>
  <g class="rise" style="animation-delay:.1s">
    <rect x="54" y="48" width="168" height="28" rx="14" fill="#22C55E" fill-opacity=".12" stroke="#4ADE80" stroke-opacity=".35"/>
    <circle class="ring" cx="72" cy="62" r="4.5" fill="none" stroke="#4ADE80"/>
    <circle cx="72" cy="62" r="4.5" fill="#4ADE80"/>
    <text x="86" y="67" font-family="{FONT}" font-size="13" font-weight="600" fill="#BBF7D0">Open to new roles</text>
  </g>
  <text class="rise" style="animation-delay:.25s" x="52" y="140" font-family="{FONT}" font-size="58" font-weight="800"
        fill="url(#{uid}-shimmer)" letter-spacing="-1">Sunil Kumar</text>
  <text class="rise" style="animation-delay:.45s" x="55" y="176" font-family="{FONT}" font-size="20" font-weight="600"
        fill="#F1F5F9">Backend · Integration · Data Engineer</text>
  <text class="rise" style="animation-delay:.6s" x="55" y="203" font-family="{FONT}" font-size="14.5"
        fill="#94A3B8">Building reliable APIs, event-driven integrations and data pipelines.</text>
  <g>{''.join(paths)}{''.join(node_svg)}</g>"""
    return svg(w, h, "Sunil Kumar, Backend, Integration and Data Engineer", body)


# ---------------------------------------------------------------- tech stack

ICON_DATA = json.loads((pathlib.Path(__file__).with_name("icons.json")).read_text(encoding="utf-8"))["icons"]

STACK = [
    ("Integration", "#818CF8", [("Apache Camel", "apache"), ("Apache Kafka", "apachekafka"),
                                ("webMethods", None), ("IBM API Gateway", None), ("REST APIs", None)]),
    ("Backend", "#22D3EE", [("Python", "python"), ("FastAPI", "fastapi"), ("Java", "openjdk"),
                            ("Spring Boot", "springboot"), ("TypeScript", "typescript"), ("PostgreSQL", "postgresql")]),
    ("Testing", "#4ADE80", [("Playwright", None), ("Maestro", None), ("pytest", "pytest"), ("Hypothesis", None)]),
    ("Data", "#38BDF8", [("Snowflake", "snowflake"), ("dbt", None), ("Airbyte", "airbyte"), ("MySQL", "mysql"),
                         ("SQL", None)]),
    ("Cloud & AI", "#F0ABFC", [("AWS", None), ("Docker", "docker"), ("GitHub Actions", "githubactions"),
                               ("Claude API", "claude")]),
]


MONOGRAMS = {"webMethods": "wM", "IBM API Gateway": "GW", "REST APIs": "API", "Playwright": "PW",
             "Maestro": "M", "Hypothesis": "H", "dbt": "dbt", "SQL": "SQL", "AWS": "AWS"}


def _icon_colour(hexcode: str) -> str:
    """Brand colour, lifted towards white when it would vanish on the dark card."""
    r, g, b = (int(hexcode[i:i + 2], 16) for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum < 70:
        return "#E2E8F0"
    if lum < 120:
        r, g, b = (int(c + (255 - c) * 0.45) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def tech() -> str:
    uid, w = "tech", 1000
    pad, row_h, tile_h, label_w = 30, 58, 40, 150
    h = pad * 2 + row_h * len(STACK) - (row_h - tile_h)
    parts = []
    k = 0
    for r, (label, accent, items) in enumerate(STACK):
        y = pad + r * row_h
        parts.append(
            f'<g class="rise" style="animation-delay:{0.1 + r * 0.1:.2f}s">'
            f'<rect x="{pad}" y="{y + 12}" width="4" height="16" rx="2" fill="{accent}"/>'
            f'<text x="{pad + 14}" y="{y + 25}" font-family="{FONT}" font-size="14" font-weight="700" '
            f'fill="#F1F5F9">{esc(label)}</text></g>'
        )
        x = pad + label_w
        for name, slug in items:
            tw = 50 + len(name) * 6.9
            if slug and slug in ICON_DATA:
                ic = ICON_DATA[slug]
                glyph = (f'<g transform="translate({x + 13},{y + 11}) scale(.75)">'
                         f'<path d="{ic["path"]}" fill="{_icon_colour(ic["hex"])}"/></g>')
            else:
                initials = MONOGRAMS.get(name, name[:2])
                glyph = (f'<rect x="{x + 12}" y="{y + 10}" width="20" height="20" rx="6" fill="{accent}" fill-opacity=".9"/>'
                         f'<text x="{x + 22}" y="{y + 24}" text-anchor="middle" font-family="{FONT}" '
                         f'font-size="{9.5 if len(initials) < 3 else 7.5}" font-weight="800" '
                         f'fill="#0B1023">{esc(initials)}</text>')
            delay = 0.2 + k * 0.035
            parts.append(
                f'<g class="rise" style="animation-delay:{delay:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{tw:.0f}" height="{tile_h}" rx="12" fill="#ffffff" fill-opacity=".06" '
                f'stroke="url(#{uid}-edge)"/>'
                f'<rect class="wave" x="{x}" y="{y}" width="{tw:.0f}" height="{tile_h}" rx="12" fill="{accent}" '
                f'style="animation-delay:{(r + k % 6) * 0.22:.2f}s"/>'
                f'{glyph}<text x="{x + 40}" y="{y + 25}" font-family="{FONT}" font-size="13" fill="#E2E8F0">{esc(name)}</text></g>'
            )
            x += tw + 10
            k += 1
    body = defs_common(uid) + f"""
  <style>
    .wave {{ opacity: 0; animation: wave 7s ease-in-out infinite; }}
    @keyframes wave {{ 0%, 100% {{ opacity: 0; }} 8% {{ opacity: .16; }} 18% {{ opacity: 0; }} }}
  </style>""" + backdrop(uid, w, h, [(80, 40, 110, "#4F46E5"), (900, 300, 130, "#0891B2"),
                                    (980, 30, 90, "#C026D3"), (450, 320, 90, "#2563EB")]) + f"""
  {glass(uid, 1, 1, w - 2, h - 2, rx=22)}
  {''.join(parts)}"""
    return svg(w, h, "Tech stack: integration, backend, testing, data, cloud and AI", body)


# ---------------------------------------------------------------- projects

PROJECT_ICONS = {
    "package": '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
    "bot": '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V4"/><circle cx="12" cy="3.5" r="1"/>'
           '<circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/>',
    "db": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/>'
          '<path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "calendar": ICONS["calendar"],
}

PROJECTS = [
    ("package", "#818CF8", "Order integration",
     "Java REST intake, Kafka and Camel routing with idempotent consumer, wire tap and dead-letter topic; rebuilt in Python.",
     ["Spring Boot", "Camel", "Kafka", "FastAPI"]),
    ("bot", "#F0ABFC", "AI code-review agent",
     "LLM pull-request reviewer that posts line-level GitHub comments; typed output checked against the diff.",
     ["Python", "Claude API", "GitHub Actions"]),
    ("db", "#38BDF8", "MySQL to Snowflake pipeline",
     "Airbyte CDC, dbt staging and marts, and 31 automated data-quality checks.",
     ["SQL", "dbt", "Snowflake", "Airbyte"]),
    ("flask", "#4ADE80", "Integration & test POCs",
     "10 POCs around one retailer: REST API design, Playwright and Maestro tests, SQL, Kafka retries, AWS, Docker.",
     ["Python", "Playwright", "SQL", "Docker"]),
    ("layers", "#FBBF24", "Start-up SaaS designs",
     "Five full-stack system designs: billing, RAG assistant, e-commerce, support and analytics.",
     ["Next.js", "TypeScript", "PostgreSQL"]),
    ("calendar", "#FB7185", "GrabSlot",
     "Multi-tenant court-booking platform with payments and role-based access.",
     ["TypeScript", "Next.js", "Prisma"]),
]


def _wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        if len(cur) + len(word) + (1 if cur else 0) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    return lines + ([cur] if cur else [])


def projects() -> str:
    uid, w = "proj", 1000
    pad, gap, cols, ch = 24, 16, 3, 226
    cw = (w - 2 * pad - (cols - 1) * gap) / cols
    rows = (len(PROJECTS) + cols - 1) // cols
    h = 2 * pad + rows * ch + (rows - 1) * gap
    parts = []
    for i, (icon, accent, title, desc, tags) in enumerate(PROJECTS):
        x = pad + (i % cols) * (cw + gap)
        y = pad + (i // cols) * (ch + gap)
        clip = f"{uid}-c{i}"
        lines = "".join(
            f'<tspan x="{x + 22:.0f}" dy="{0 if j == 0 else 19}">{esc(t)}</tspan>'
            for j, t in enumerate(_wrap(desc, 42)[:4])
        )
        tx, ty, pills = x + 22, y + ch - 46, []
        for tag in tags:
            pw = 16 + len(tag) * 6.3
            if tx + pw > x + cw - 18:
                tx, ty = x + 22, ty + 28
            pills.append(
                f'<rect x="{tx:.0f}" y="{ty}" width="{pw:.0f}" height="22" rx="11" fill="{accent}" fill-opacity=".14" '
                f'stroke="{accent}" stroke-opacity=".35"/>'
                f'<text x="{tx + pw / 2:.0f}" y="{ty + 15}" text-anchor="middle" font-family="{FONT}" font-size="11.5" '
                f'fill="#E2E8F0">{esc(tag)}</text>'
            )
            tx += pw + 6
        # pills may have wrapped: shift block up so it stays inside the card
        extra = ty - (y + ch - 46)
        pill_svg = f'<g transform="translate(0,{-extra})">{"".join(pills)}</g>'
        parts.append(
            f'<g class="rise" style="animation-delay:{0.15 + i * 0.12:.2f}s">'
            f'<clipPath id="{clip}"><rect x="{x:.0f}" y="{y}" width="{cw:.0f}" height="{ch}" rx="18"/></clipPath>'
            f'<rect x="{x:.0f}" y="{y}" width="{cw:.0f}" height="{ch}" rx="18" fill="#ffffff" fill-opacity=".06" '
            f'stroke="url(#{uid}-edge)" stroke-width="1.2"/>'
            f'<g clip-path="url(#{clip})">'
            f'<circle class="halo" cx="{x + cw - 30:.0f}" cy="{y + 20}" r="70" fill="{accent}" '
            f'style="animation-delay:{-i * 1.1:.1f}s"/>'
            f'<rect x="{x:.0f}" y="{y}" width="{cw:.0f}" height="3" fill="{accent}"/>'
            f'<rect class="scan" x="{x:.0f}" y="{y}" width="{cw * 0.35:.0f}" height="3" fill="#ffffff" '
            f'style="animation-delay:{i * 0.5:.1f}s"/></g>'
            f'<rect x="{x + 22:.0f}" y="{y + 24}" width="40" height="40" rx="12" fill="{accent}" fill-opacity=".16" '
            f'stroke="{accent}" stroke-opacity=".45"/>'
            f'<g transform="translate({x + 30:.0f},{y + 32})" fill="none" stroke="{accent}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{PROJECT_ICONS[icon]}</g>'
            f'<text x="{x + 22:.0f}" y="{y + 92}" font-family="{FONT}" font-size="17" font-weight="700" '
            f'fill="#F8FAFC">{esc(title)}</text>'
            f'<text x="{x + 22:.0f}" y="{y + 118}" font-family="{FONT}" font-size="13" fill="#94A3B8">{lines}</text>'
            f'{pill_svg}</g>'
        )
    body = defs_common(uid) + f"""
  <style>
    .halo {{ opacity: .10; animation: halo 6s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
    .scan {{ opacity: .0; animation: scan 4s ease-in-out infinite; transform-box: fill-box; }}
    @keyframes halo {{ 50% {{ opacity: .22; transform: scale(1.25); }} }}
    @keyframes scan {{ 0% {{ opacity: 0; transform: translateX(0); }} 20% {{ opacity: .8; }}
                       60%, 100% {{ opacity: 0; transform: translateX(260px); }} }}
  </style>""" + backdrop(uid, w, h, [(150, 60, 120, "#4F46E5"), (850, 420, 140, "#0891B2"),
                                    (950, 40, 100, "#C026D3"), (420, 480, 100, "#2563EB")]) + f"""
  {''.join(parts)}"""
    return svg(w, h, "Selected projects: " + "; ".join(p[2] for p in PROJECTS), body)


# ---------------------------------------------------------------- main

def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for name, build in (("hero", hero), ("tech", tech), ("projects", projects)):
        (ASSETS / f"{name}.svg").write_text(build(), encoding="utf-8", newline="\n")
    if "--static-only" in sys.argv:
        return
    d = collect()
    (ASSETS / "stats.svg").write_text(stats(d), encoding="utf-8", newline="\n")
    (ASSETS / "languages.svg").write_text(languages(d), encoding="utf-8", newline="\n")
    print(f"repos={d['repos']} commits={d['commits']} commits_year={d['commits_year']} "
          f"languages={len(d['languages'])}")


if __name__ == "__main__":
    main()
