"""Build the animated, glass-style SVG cards used by the profile README.

Reads aggregate numbers from the GitHub GraphQL API (private repositories
included, when the token can see them) and writes:

    assets/hero.svg        header card
    assets/typing.svg      terminal typing line
    assets/tech.svg        tech stack with logos (scripts/icons.json, simple-icons, CC0)
    assets/dashboard.svg   editor-window stats + language donut
    assets/projects.svg    bento grid of selected projects
    assets/footer.svg      animated wave footer

Only totals are published: no repository names, paths or descriptions.

Usage:  GH_TOKEN=<token> python scripts/build_cards.py
        python scripts/build_cards.py --static-only   (no API calls; dashboard from scripts/stats-cache.json)
Standard library only.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE = ROOT / "scripts" / "stats-cache.json"   # totals only, lets --static-only rebuild the dashboard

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
    result = {
        "repos": repos["totalCount"],
        "commits": commits,
        "commits_year": commits_year,
        "languages": langs,
    }
    CACHE.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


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


# ---------------------------------------------------------------- projects (bento grid)

PROJECT_ICONS = {
    "package": '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
    "bot": '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V4"/><circle cx="12" cy="3.5" r="1"/>'
           '<circle cx="9" cy="14" r="1"/><circle cx="15" cy="14" r="1"/>',
    "db": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/>'
          '<path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2h12.4a1.5 1.5 0 0 0 1.3-2L14 9V3"/><path d="M7 15h10"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
}

# (icon, accent, title, description, tags, extra)   extra: "pipeline" | (number, label) | None
PROJECTS = [
    ("package", "#818CF8", "Order integration",
     "Java REST intake, Kafka and Camel routing with idempotent consumer, wire tap and dead-letter topic; "
     "the same flow rebuilt in Python.",
     ["spring-boot", "camel", "kafka", "fastapi"], "pipeline"),
    ("bot", "#F0ABFC", "AI code-review agent",
     "LLM pull-request reviewer that posts line-level GitHub comments; typed output checked against the diff.",
     ["python", "claude-api", "github-actions"], None),
    ("db", "#38BDF8", "MySQL → Snowflake pipeline",
     "Airbyte CDC, dbt staging and marts, automated data-quality checks.",
     ["sql", "dbt", "snowflake", "airbyte"], ("31", "quality checks")),
    ("flask", "#4ADE80", "Integration & test-automation POCs",
     "Built around one retailer: REST API design, Playwright and Maestro tests, SQL, Kafka retries, AWS "
     "and a Docker capstone.",
     ["python", "playwright", "maestro", "docker"], ("10", "POCs")),
    ("layers", "#FBBF24", "Start-up SaaS designs",
     "Full-stack system designs: billing, RAG assistant, e-commerce, support and analytics.",
     ["nextjs", "typescript", "postgresql"], ("5", "designs")),
    ("calendar", "#FB7185", "GrabSlot",
     "Multi-tenant court-booking platform with payments and role-based access.",
     ["typescript", "nextjs", "prisma"], None),
]

BENTO = [  # rows of (project index, width); row height
    ([(0, 586), (1, 400)], 214),
    ([(2, 400), (3, 586)], 214),
    ([(4, 493), (5, 493)], 184),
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


def _pipeline(x: float, y: float, accent: str) -> str:
    """Mini REST -> Kafka -> Camel -> topic flow with a dead-letter branch (x, y = top-left)."""
    nodes = [("REST", x + 40, y + 8, accent), ("Kafka", x + 140, y + 50, accent),
             ("Camel", x + 40, y + 92, accent), ("orders", x + 140, y + 134, accent),
             ("DLT", x - 50, y + 134, "#FB7185")]
    out = []
    for n, (a, b) in enumerate([(0, 1), (1, 2), (2, 3), (2, 4)]):
        _, x1, y1, _ = nodes[a]
        _, x2, y2, col = nodes[b]
        my = (y1 + y2) / 2
        d = f"M{x1},{y1} C{x1},{my} {x2},{my} {x2},{y2}"
        dash = "2 5" if b == 4 else "4 6"
        out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-opacity=".5" stroke-width="1.6" '
                   f'stroke-dasharray="{dash}" class="march"/>')
        if b != 4:
            out.append(f'<circle r="3.5" fill="{accent}"><animateMotion dur="2.4s" begin="-{n * 0.8}s" '
                       f'repeatCount="indefinite" path="{d}"/></circle>')
    for label, cx, cy, col in nodes:
        nw = 22 + len(label) * 7.5
        out.append(f'<rect x="{cx - nw / 2:.0f}" y="{cy - 13}" width="{nw:.0f}" height="26" rx="8" fill="#0D1117" '
                   f'stroke="{col}" stroke-opacity=".6"/>'
                   f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" font-family="{MONO}" font-size="11.5" '
                   f'fill="{"#FDA4AF" if col != accent else "#E6EDF3"}">{esc(label)}</text>')
    return "".join(out)


def projects() -> str:
    w, gap = 1000, 14
    h = sum(rh for _, rh in BENTO) + gap * (len(BENTO) - 1)
    defs, cards, y, k = [], [], 0, 0
    for row, rh in BENTO:
        x = 0
        for idx, cw in row:
            icon, accent, title, desc, tags, extra = PROJECTS[idx]
            gid = f"p{idx}"
            defs.append(
                f'<linearGradient id="{gid}-b" x1="0" y1="0" x2="1" y2="1">'
                f'<stop offset="0" stop-color="{accent}" stop-opacity=".9">'
                f'<animate attributeName="stop-opacity" values=".9;.35;.9" dur="{5 + idx}s" repeatCount="indefinite"/></stop>'
                f'<stop offset=".45" stop-color="#30363D" stop-opacity=".6"/>'
                f'<stop offset="1" stop-color="{accent}" stop-opacity=".25"/></linearGradient>'
                f'<radialGradient id="{gid}-g" cx="1" cy="0" r="1">'
                f'<stop offset="0" stop-color="{accent}" stop-opacity=".22"/>'
                f'<stop offset=".6" stop-color="{accent}" stop-opacity="0"/></radialGradient>'
                f'<clipPath id="{gid}-c"><rect x="{x}" y="{y}" width="{cw}" height="{rh}" rx="18"/></clipPath>'
            )
            side = 250 if extra == "pipeline" else (130 if extra else 0)
            chars = int((cw - 48 - side) / 6.9)
            max_lines = 4 if rh > 200 else 2
            lines = "".join(
                f'<tspan x="{x + 24}" dy="{0 if j == 0 else 19}">{esc(t)}</tspan>'
                for j, t in enumerate(_wrap(desc, chars)[:max_lines])
            )
            extra_svg = ""
            if extra == "pipeline":
                extra_svg = _pipeline(x + cw - 200, y + 28, accent)
            elif extra:
                num, label = extra
                extra_svg = (
                    f'<text x="{x + cw - 28}" y="{y + rh / 2 + 18:.0f}" text-anchor="end" font-family="{FONT}" '
                    f'font-size="68" font-weight="800" fill="url(#shim)">{esc(num)}</text>'
                    f'<text x="{x + cw - 30}" y="{y + rh / 2 + 42:.0f}" text-anchor="end" font-family="{MONO}" '
                    f'font-size="12" fill="#8B949E">{esc(label)}</text>'
                )
            tag_svg = "".join(
                f'<tspan fill="{accent}">#</tspan><tspan fill="#C9D1D9">{esc(t)}</tspan><tspan>   </tspan>'
                for t in tags
            )
            cards.append(
                f'<g class="rise" style="animation-delay:{0.1 + k * 0.12:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{cw}" height="{rh}" rx="18" fill="#0D1117"/>'
                f'<g clip-path="url(#{gid}-c)"><rect x="{x}" y="{y}" width="{cw}" height="{rh}" fill="url(#{gid}-g)"/>'
                f'<rect class="beam" x="{x}" y="{y + rh - 2}" width="{cw * .3:.0f}" height="2" fill="{accent}" '
                f'style="animation-delay:{k * 0.7:.1f}s"/></g>'
                f'<rect x="{x + .75}" y="{y + .75}" width="{cw - 1.5}" height="{rh - 1.5}" rx="17.5" fill="none" '
                f'stroke="url(#{gid}-b)" stroke-width="1.5"/>'
                f'<text x="{x + 24}" y="{y + 40}" font-family="{MONO}" font-size="12" fill="{accent}">'
                f'0{idx + 1}</text>'
                f'<g transform="translate({x + 54},{y + 24})" fill="none" stroke="{accent}" stroke-width="1.7" '
                f'stroke-linecap="round" stroke-linejoin="round">{PROJECT_ICONS[icon]}</g>'
                f'<text x="{x + 24}" y="{y + 82}" font-family="{FONT}" font-size="19" font-weight="700" '
                f'fill="#F0F6FC">{esc(title)}</text>'
                f'<text x="{x + 24}" y="{y + 108}" font-family="{FONT}" font-size="13" fill="#8B949E">{lines}</text>'
                f'<text x="{x + 24}" y="{y + rh - 24}" font-family="{MONO}" font-size="12">{tag_svg}</text>'
                f'{extra_svg}</g>'
            )
            x += cw + gap
            k += 1
        y += rh + gap
    body = f"""
  <defs>
    <linearGradient id="shim" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="300" y2="0" spreadMethod="reflect">
      <stop offset="0" stop-color="#A5B4FC"/><stop offset=".5" stop-color="#67E8F9"/><stop offset="1" stop-color="#F0ABFC"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="600 0" dur="6s" repeatCount="indefinite"/>
    </linearGradient>
    {''.join(defs)}
  </defs>
  <style>
    .rise {{ animation: rise .8s cubic-bezier(.2,.8,.2,1) both; }}
    .beam {{ opacity: 0; animation: beam 5s ease-in-out infinite; transform-box: fill-box; }}
    .march {{ animation: march 1.2s linear infinite; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes beam {{ 0% {{ opacity: 0; transform: translateX(0); }} 15% {{ opacity: 1; }}
                       55%, 100% {{ opacity: 0; transform: translateX(240%); }} }}
    @keyframes march {{ to {{ stroke-dashoffset: -20; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  {''.join(cards)}"""
    return svg(w, h, "Selected projects: " + "; ".join(p[2] for p in PROJECTS), body)


# ---------------------------------------------------------------- dashboard (editor window)

def dashboard(d: dict) -> str:
    w, h = 1000, 320
    year = dt.date.today().year
    items = sorted(((k, v) for k, v in d["languages"].items() if k not in EXCLUDED_LANGUAGES),
                   key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in items) or 1
    top = items[:6]
    rows = [(k, v[0] / total, v[1]) for k, v in top]
    rest = 1 - sum(r[1] for r in rows)
    if rest > 0.0005:
        rows.append(("Other", rest, "#484F58"))

    # terminal pane
    stats_rows = [
        ("total commits", f"{d['commits']:,}"),
        (f"commits in {year}", f"{d['commits_year']:,}"),
        ("repositories", str(d["repos"])),
        ("languages", str(len(items))),
    ]
    term = [
        f'<g class="type0"><text x="36" y="92" font-family="{MONO}" font-size="15">'
        f'<tspan fill="#3FB950">sunil</tspan><tspan fill="#8B949E">@github</tspan>'
        f'<tspan fill="#58A6FF"> ~ $ </tspan><tspan fill="#E6EDF3">gh stats --all-repos</tspan></text></g>'
    ]
    for i, (label, value) in enumerate(stats_rows):
        yy = 136 + i * 34
        dots = "." * (24 - len(label))
        term.append(
            f'<g class="rise" style="animation-delay:{1.3 + i * 0.25:.2f}s">'
            f'<text x="36" y="{yy}" font-family="{MONO}" font-size="15"><tspan fill="#C9D1D9">{esc(label)}</tspan>'
            f'<tspan fill="#30363D"> {dots}</tspan></text>'
            f'<text x="440" y="{yy}" text-anchor="end" font-family="{MONO}" font-size="19" font-weight="700" '
            f'fill="url(#shim2)">{esc(value)}</text></g>'
        )
    term.append(
        f'<g class="rise" style="animation-delay:2.5s"><text x="36" y="282" font-family="{MONO}" font-size="15">'
        f'<tspan fill="#3FB950">sunil</tspan><tspan fill="#8B949E">@github</tspan><tspan fill="#58A6FF"> ~ $</tspan>'
        f'</text><rect class="cursor" x="194" y="268" width="9" height="18" fill="#E6EDF3"/></g>'
    )

    # donut pane
    cx, cy, r = 650, 190, 82
    circ = 2 * 3.14159265 * r
    segs, offset = [], 0.0
    for i, (name, share, color) in enumerate(rows):
        seg = circ * share
        segs.append(
            f'<circle class="draw" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="20" '
            f'stroke-dasharray="{max(seg - 2, 0.5):.1f} {circ:.1f}" stroke-dashoffset="{-offset:.1f}" '
            f'transform="rotate(-90 {cx} {cy})" style="animation-delay:{0.6 + i * 0.12:.2f}s"/>'
        )
        offset += seg
    lead_name, lead_share, _ = rows[0]
    legend = []
    for i, (name, share, color) in enumerate(rows):
        ly = 110 + i * 29
        legend.append(
            f'<g class="rise" style="animation-delay:{0.8 + i * 0.1:.2f}s">'
            f'<rect x="790" y="{ly - 11}" width="12" height="12" rx="3" fill="{color}"/>'
            f'<text x="812" y="{ly}" font-family="{FONT}" font-size="14" fill="#E6EDF3">{esc(name)}</text>'
            f'<text x="964" y="{ly}" text-anchor="end" font-family="{MONO}" font-size="13" fill="#8B949E">'
            f'{share * 100:.1f}%</text></g>'
        )

    body = f"""
  <defs>
    <linearGradient id="shim2" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="200" y2="0" spreadMethod="reflect">
      <stop offset="0" stop-color="#A5B4FC"/><stop offset=".5" stop-color="#67E8F9"/><stop offset="1" stop-color="#F0ABFC"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="400 0" dur="5s" repeatCount="indefinite"/>
    </linearGradient>
    <clipPath id="t0clip"><rect class="typer" x="36" y="70" width="420" height="30"/></clipPath>
  </defs>
  <style>
    .rise {{ animation: rise .6s ease-out both; }}
    .type0 {{ clip-path: url(#t0clip); }}
    .typer {{ transform-box: fill-box; transform-origin: left; animation: typer 1.1s steps(34, end) .2s both; }}
    .cursor {{ animation: blink 1s steps(1) infinite; }}
    .draw {{ animation: draw 1.1s cubic-bezier(.3,.7,.2,1) both; }}
    .spin {{ animation: spin 24s linear infinite; transform-box: fill-box; transform-origin: center; }}
    @keyframes rise  {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes typer {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    @keyframes draw  {{ from {{ stroke-dasharray: 0 {circ:.1f}; }} }}
    @keyframes spin  {{ to {{ transform: rotate(360deg); }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="#0D1117" stroke="#30363D"/>
  <path d="M.5 40V14.5A14 14 0 0 1 14.5 .5h{w - 29}a14 14 0 0 1 14 14V40z" fill="#161B22"/>
  <line x1="0" y1="40" x2="{w}" y2="40" stroke="#30363D"/>
  <circle cx="24" cy="20" r="6" fill="#FF5F57"/><circle cx="44" cy="20" r="6" fill="#FEBC2E"/><circle cx="64" cy="20" r="6" fill="#28C840"/>
  <text x="{w / 2}" y="25" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#8B949E">sunil@github: ~/stats</text>
  <text x="{w - 24}" y="25" text-anchor="end" font-family="{MONO}" font-size="11" fill="#484F58">all repos · incl. private</text>
  <line x1="500" y1="64" x2="500" y2="{h - 24}" stroke="#21262D"/>
  {''.join(term)}
  <text x="536" y="78" font-family="{MONO}" font-size="12" fill="#8B949E">// most used languages</text>
  <circle class="spin" cx="{cx}" cy="{cy}" r="{r + 20}" fill="none" stroke="#30363D" stroke-dasharray="2 8"/>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#161B22" stroke-width="20"/>
  {''.join(segs)}
  <text x="{cx}" y="{cy - 2}" text-anchor="middle" font-family="{FONT}" font-size="30" font-weight="800"
        fill="url(#shim2)">{lead_share * 100:.0f}%</text>
  <text x="{cx}" y="{cy + 20}" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#8B949E">{esc(lead_name)}</text>
  {''.join(legend)}"""
    return svg(w, h, f"GitHub stats: {d['commits']} commits, {d['repos']} repositories, "
                     f"{len(items)} languages; most used {lead_name}", body)


# ---------------------------------------------------------------- typing line

TYPING_LINES = [
    "Enterprise integrations with Camel, webMethods & Kafka",
    "REST APIs that retry safely and never lose data",
    "Data pipelines: Airbyte → dbt → Snowflake",
    "Test automation with Playwright & Maestro",
]


def typing() -> str:
    w, h = 1000, 64
    cw, x0, base = 11.0, 142, 39          # monospace advance at 18px, text start, baseline
    n = len(TYPING_LINES)
    slot = 100 / n
    styles, lines = [], []
    for i, text in enumerate(TYPING_LINES):
        L = len(text)
        s0 = i * slot
        typed, hold, gone = s0 + slot * 0.42, s0 + slot * 0.86, s0 + slot * 0.97
        frames = (f"0% {{ transform: scaleX(0); }} "
                  f"{s0:.2f}% {{ transform: scaleX(0); animation-timing-function: steps({L}, end); }} "
                  f"{typed:.2f}% {{ transform: scaleX(1); }} "
                  f"{hold:.2f}% {{ transform: scaleX(1); animation-timing-function: steps({L}, end); }} "
                  f"{gone:.2f}%, 100% {{ transform: scaleX(0); }}")
        cur = (f"0% {{ transform: translateX(0); opacity: 0; }} "
               + (f"{s0 - 0.01:.2f}% {{ transform: translateX(0); opacity: 0; }} " if i else "")
               + f"{s0:.2f}% {{ transform: translateX(0); opacity: 1; animation-timing-function: steps({L}, end); }} "
               f"{typed:.2f}% {{ transform: translateX({L * cw:.1f}px); opacity: 1; }} "
               f"{hold:.2f}% {{ transform: translateX({L * cw:.1f}px); opacity: 1; animation-timing-function: steps({L}, end); }} "
               f"{gone:.2f}% {{ transform: translateX(0); opacity: 1; }} "
               f"{min(gone + 0.01, 100):.2f}%, 100% {{ transform: translateX(0); opacity: 0; }}")
        styles.append(f"@keyframes clip{i} {{ {frames} }} @keyframes cur{i} {{ {cur} }} "
                      f".c{i} {{ transform-box: fill-box; transform-origin: left; "
                      f"animation: clip{i} 18s infinite both; }} "
                      f".k{i} {{ animation: cur{i} 18s infinite both; }}")
        default_clip = "" if i == 0 else ' style="transform: scaleX(0)"'
        default_cur = f' style="transform: translateX({L * cw:.1f}px)"' if i == 0 else ' style="opacity: 0"'
        lines.append(
            f'<clipPath id="ty{i}"><rect class="c{i}" x="{x0}" y="14" width="{L * cw + 2:.1f}" height="36"{default_clip}/></clipPath>'
            f'<text clip-path="url(#ty{i})" x="{x0}" y="{base}" font-family="{MONO}" font-size="18" '
            f'textLength="{L * cw:.1f}" lengthAdjust="spacingAndGlyphs" fill="url(#tyg)">{esc(text)}</text>'
            f'<g class="k{i}"{default_cur}><rect class="blink" x="{x0 + 2}" y="22" width="10" height="22" '
            f'fill="#67E8F9"/></g>'
        )
    body = f"""
  <defs>
    <linearGradient id="tyg" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#E0F2FE"/><stop offset=".6" stop-color="#67E8F9"/><stop offset="1" stop-color="#F0ABFC"/>
    </linearGradient>
    <linearGradient id="tyb" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#818CF8"><animate attributeName="stop-color" values="#818CF8;#22D3EE;#E879F9;#818CF8" dur="8s" repeatCount="indefinite"/></stop>
      <stop offset=".5" stop-color="#30363D"/>
      <stop offset="1" stop-color="#22D3EE"><animate attributeName="stop-color" values="#22D3EE;#E879F9;#818CF8;#22D3EE" dur="8s" repeatCount="indefinite"/></stop>
    </linearGradient>
  </defs>
  <style>
    .blink {{ animation: blink 1s steps(1) infinite; }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    {' '.join(styles)}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="#0D1117" stroke="url(#tyb)" stroke-width="1.5"/>
  <text x="34" y="{base}" font-family="{MONO}" font-size="18"><tspan fill="#3FB950">~</tspan><tspan fill="#58A6FF"> $ </tspan><tspan fill="#8B949E">echo</tspan></text>
  {''.join(lines)}"""
    return svg(w, h, "; ".join(TYPING_LINES), body)


# ---------------------------------------------------------------- footer

def _wave(amp: float, phase: float, base: float, w: int = 1000, h: int = 170, length: float = 420) -> str:
    pts = " ".join(f"L{x:.0f},{base + amp * math.sin(2 * math.pi * x / length + phase):.1f}"
                   for x in range(0, w + 1, 10))
    return "M" + pts[1:] + f" L{w},{h} L0,{h} Z"


def footer() -> str:
    w, h = 1000, 170
    layers = [
        ("#6366F1", .55, 18, 70, 9),
        ("#0891B2", .65, 14, 92, 12),
        ("url(#fg)", 1.0, 12, 112, 15),
    ]
    paths = []
    for fill, op, amp, base, dur in layers:
        a, b = _wave(amp, 0, base), _wave(amp, math.pi, base)
        paths.append(f'<path d="{a}" fill="{fill}" fill-opacity="{op}">'
                     f'<animate attributeName="d" values="{a};{b};{a}" dur="{dur}s" repeatCount="indefinite" '
                     f'calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/></path>')
    body = f"""
  <defs>
    <linearGradient id="fg" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#1E1B4B"/><stop offset=".5" stop-color="#3730A3"/><stop offset="1" stop-color="#0E7490"/>
    </linearGradient>
  </defs>
  <style>
    .glow {{ animation: glow 3s ease-in-out infinite; }}
    @keyframes glow {{ 50% {{ opacity: .55; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  {''.join(paths)}
  <text class="glow" x="{w / 2}" y="150" text-anchor="middle" font-family="{MONO}" font-size="14" fill="#E0F2FE"
        letter-spacing="1">thanks for visiting · let's build something reliable</text>"""
    return svg(w, h, "Thanks for visiting", body)


# ---------------------------------------------------------------- main

def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    builders = {"hero": hero, "typing": typing, "tech": tech, "projects": projects, "footer": footer}
    for name, build in builders.items():
        (ASSETS / f"{name}.svg").write_text(build(), encoding="utf-8", newline="\n")
    if "--static-only" in sys.argv:
        if not CACHE.exists():
            print("no stats cache; dashboard not rebuilt")
            return
        d = json.loads(CACHE.read_text(encoding="utf-8"))
    else:
        d = collect()
    (ASSETS / "dashboard.svg").write_text(dashboard(d), encoding="utf-8", newline="\n")
    print(f"repos={d['repos']} commits={d['commits']} commits_year={d['commits_year']} "
          f"languages={len(d['languages'])}")


if __name__ == "__main__":
    main()
