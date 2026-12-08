"""Build the animated SVG sections used by the profile README.

Reads aggregate numbers from the GitHub GraphQL API (private repositories
included, when the token can see them) and writes:

    assets/hero.svg        header: name, role, typing line
    assets/connect.svg     LinkedIn button
    assets/certs.svg       certification cards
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


def svg(w: int, h: int, title: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>{body}\n</svg>\n'
    )


# ---------------------------------------------------------------- shared: typing effect

TYPING_LINES = [
    "Enterprise integrations with Camel, webMethods & Kafka",
    "REST APIs that retry safely and never lose data",
    "Data pipelines: Airbyte → dbt → Snowflake",
    "Test automation with Playwright & Maestro",
]

LINKEDIN = "https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"
LINKEDIN_PATH = ("M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9"
                 "h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 "
                 "0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 "
                 "2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 "
                 "24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z")


def _typer(x0: float, base: float, size: float, fill: str, cursor: str, period: int = 18) -> tuple[str, str]:
    """Type, hold and delete each line of TYPING_LINES in turn. Returns (css, svg)."""
    cw = size * 0.6
    slot = 100 / len(TYPING_LINES)
    css, out = [], []
    for i, text in enumerate(TYPING_LINES):
        L = len(text)
        s0 = i * slot
        typed, hold, gone = s0 + slot * 0.42, s0 + slot * 0.86, s0 + slot * 0.97
        st = f"animation-timing-function: steps({L}, end);"
        clip = (f"0% {{ transform: scaleX(0); }} {s0:.2f}% {{ transform: scaleX(0); {st} }} "
                f"{typed:.2f}% {{ transform: scaleX(1); }} {hold:.2f}% {{ transform: scaleX(1); {st} }} "
                f"{gone:.2f}%, 100% {{ transform: scaleX(0); }}")
        end = f"translateX({L * cw:.1f}px)"
        cur = ("0% { transform: translateX(0); opacity: 0; } "
               + (f"{s0 - 0.01:.2f}% {{ transform: translateX(0); opacity: 0; }} " if i else "")
               + f"{s0:.2f}% {{ transform: translateX(0); opacity: 1; {st} }} "
               f"{typed:.2f}% {{ transform: {end}; opacity: 1; }} {hold:.2f}% {{ transform: {end}; opacity: 1; {st} }} "
               f"{gone:.2f}% {{ transform: translateX(0); opacity: 1; }} "
               f"{min(gone + 0.01, 100):.2f}%, 100% {{ transform: translateX(0); opacity: 0; }}")
        css.append(f"@keyframes clip{i} {{ {clip} }} @keyframes cur{i} {{ {cur} }} "
                   f".c{i} {{ transform-box: fill-box; transform-origin: left; animation: clip{i} {period}s infinite both; }} "
                   f".k{i} {{ animation: cur{i} {period}s infinite both; }}")
        dclip = "" if i == 0 else ' style="transform: scaleX(0)"'
        dcur = f' style="transform: {end}"' if i == 0 else ' style="opacity: 0"'
        out.append(
            f'<clipPath id="ty{i}"><rect class="c{i}" x="{x0}" y="{base - size}" width="{L * cw + 2:.1f}" '
            f'height="{size * 1.6:.0f}"{dclip}/></clipPath>'
            f'<text clip-path="url(#ty{i})" x="{x0}" y="{base}" font-family="{MONO}" font-size="{size}" '
            f'textLength="{L * cw:.1f}" lengthAdjust="spacingAndGlyphs" fill="{fill}">{esc(text)}</text>'
            f'<g class="k{i}"{dcur}><rect class="blink" x="{x0 + 2}" y="{base - size * .85:.1f}" width="{size * .55:.1f}" '
            f'height="{size * 1.1:.1f}" fill="{cursor}"/></g>'
        )
    css.append(".blink { animation: blink 1s steps(1) infinite; } @keyframes blink { 50% { opacity: 0; } }")
    return " ".join(css), "".join(out)


ACCENT_LINE = """<linearGradient id="acc" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="500" y2="0" spreadMethod="reflect">
      <stop offset="0" stop-color="#818CF8"/><stop offset=".5" stop-color="#22D3EE"/><stop offset="1" stop-color="#F0ABFC"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="1000 0" dur="8s" repeatCount="indefinite"/>
    </linearGradient>"""

REDUCED = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"


def surface(w: float, h: float, rx: int = 16) -> str:
    """The shared card surface: GitHub-dark fill, hairline border, animated accent line on top."""
    return (f'<clipPath id="surf"><rect width="{w}" height="{h}" rx="{rx}"/></clipPath>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="#0D1117" stroke="#30363D"/>'
            f'<rect clip-path="url(#surf)" width="{w}" height="2" fill="url(#acc)"/>')


# ---------------------------------------------------------------- hero

def _edge(amp: float, phase: float, base: float, w: int, length: float = 520) -> str:
    """Wavy bottom edge, right to left, for closing a banner path."""
    return " ".join(f"L{x},{base + amp * math.sin(2 * math.pi * x / length + phase):.1f}" for x in range(w, -1, -10))


def hero() -> str:
    """Gradient banner with a wavy bottom edge, centred name and title; typing line below it."""
    w, bh, h = 1000, 210, 290
    banner_a = f"M0,0 H{w} " + _edge(10, 0, bh - 22, w) + " Z"
    banner_b = f"M0,0 H{w} " + _edge(10, math.pi, bh - 22, w) + " Z"
    veil_a = f"M{w},{bh} L0,{bh} " + " ".join(
        f"L{x},{bh - 40 + 9 * math.sin(2 * math.pi * x / 430 + 1.2):.1f}" for x in range(0, w + 1, 10)) + " Z"
    veil_b = f"M{w},{bh} L0,{bh} " + " ".join(
        f"L{x},{bh - 40 + 9 * math.sin(2 * math.pi * x / 430 + 1.2 + math.pi):.1f}" for x in range(0, w + 1, 10)) + " Z"
    css, typed = _typer(4, 262, 26, "#6366F1", "#6366F1", period=20)
    body = f"""
  <defs>
    <linearGradient id="bg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{w}" y2="0">
      <stop offset="0" stop-color="#6366F1"><animate attributeName="stop-color" values="#6366F1;#0891B2;#6366F1" dur="12s" repeatCount="indefinite"/></stop>
      <stop offset=".5" stop-color="#3B82F6"/>
      <stop offset="1" stop-color="#C026D3"><animate attributeName="stop-color" values="#C026D3;#6366F1;#C026D3" dur="12s" repeatCount="indefinite"/></stop>
    </linearGradient>
  </defs>
  <style>
    .rise {{ animation: rise .8s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
    {css}
    {REDUCED}
  </style>
  <path d="{banner_a}" fill="url(#bg)">
    <animate attributeName="d" values="{banner_a};{banner_b};{banner_a}" dur="10s" repeatCount="indefinite"
             calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>
  </path>
  <clipPath id="bclip"><path d="{banner_a}">
    <animate attributeName="d" values="{banner_a};{banner_b};{banner_a}" dur="10s" repeatCount="indefinite"
             calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/></path></clipPath>
  <path clip-path="url(#bclip)" d="{veil_a}" fill="#ffffff" fill-opacity=".22">
    <animate attributeName="d" values="{veil_a};{veil_b};{veil_a}" dur="8s" repeatCount="indefinite"
             calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>
  </path>
  <text class="rise" x="{w / 2}" y="98" text-anchor="middle" font-family="{FONT}" font-size="50" font-weight="700"
        fill="#ffffff" letter-spacing="-.5">Sunil Kumar Thadapaneni</text>
  <text class="rise" style="animation-delay:.2s" x="{w / 2}" y="140" text-anchor="middle" font-family="{FONT}"
        font-size="21" font-weight="600" fill="#ffffff" fill-opacity=".92">Software Engineer · Integration, Backend &amp; Data</text>
  {typed}"""
    return svg(w, h, "Sunil Kumar Thadapaneni, Software Engineer: integration, backend and data", body)


# ---------------------------------------------------------------- buttons and certifications

def connect_button() -> str:
    w, h = 250, 46
    body = f"""
  <defs>{ACCENT_LINE}</defs>
  <style>
    .nudge {{ animation: nudge 1.6s ease-in-out infinite; }}
    @keyframes nudge {{ 50% {{ transform: translateX(4px); }} }}
    {REDUCED}
  </style>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="#0D1117" stroke="url(#acc)" stroke-width="1.5"/>
  <g transform="translate(22,14) scale(.75)"><path d="{LINKEDIN_PATH}" fill="#58A6FF"/></g>
  <text x="52" y="29" font-family="{FONT}" font-size="15" font-weight="600" fill="#F0F6FC">Connect on LinkedIn</text>
  <text class="nudge" x="214" y="29" font-family="{FONT}" font-size="16" fill="#22D3EE">→</text>"""
    return svg(w, h, "Connect on LinkedIn", body)


EMAIL = "thadapanenisunil502@gmail.com"   # the public email already shown on the GitHub profile
MAIL_ICON = '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 6.5 8.5 6.5 8.5-6.5"/>'


def email_button() -> str:
    w, h = 190, 46
    body = f"""
  <defs>{ACCENT_LINE}</defs>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="#0D1117" stroke="#30363D" stroke-width="1.5"/>
  <g transform="translate(20,11)" fill="none" stroke="#22D3EE" stroke-width="1.8" stroke-linecap="round"
     stroke-linejoin="round">{MAIL_ICON}</g>
  <text x="52" y="29" font-family="{FONT}" font-size="15" font-weight="600" fill="#F0F6FC">Email me</text>
  <text x="168" y="29" text-anchor="end" font-family="{FONT}" font-size="15" fill="#8B949E">↗</text>"""
    return svg(w, h, f"Email {EMAIL}", body)


CERTS = [
    ("AWS", "#FBBF24", "Certified Cloud Practitioner", ""),
    ("CONFLUENT", "#22D3EE", "Fundamentals for Apache Kafka", ""),
    ("IBM", "#818CF8", "webMethods Integration, B2B & API Gateway", "basic courses"),
]


def certs() -> str:
    w, gap, ch = 1000, 14, 112
    cw = (w - gap * (len(CERTS) - 1)) / len(CERTS)
    award = '<circle cx="12" cy="9" r="6"/><path d="M8.5 14 7 22l5-3 5 3-1.5-8"/>'
    cards = []
    for i, (issuer, accent, title, note) in enumerate(CERTS):
        x = i * (cw + gap)
        lines = _wrap(title, 30)[:2]
        tsp = "".join(f'<tspan x="{x + 24:.0f}" dy="{0 if j == 0 else 21}">{esc(t)}</tspan>' for j, t in enumerate(lines))
        cards.append(
            f'<g class="rise" style="animation-delay:{0.1 + i * 0.12:.2f}s">'
            f'<rect x="{x + .5:.1f}" y=".5" width="{cw - 1:.1f}" height="{ch - 1}" rx="14" fill="#0D1117" stroke="#30363D"/>'
            f'<rect x="{x + .5:.1f}" y="20" width="3" height="{ch - 40}" rx="1.5" fill="{accent}"/>'
            f'<text x="{x + 24:.0f}" y="34" font-family="{MONO}" font-size="12" letter-spacing="1.5" fill="{accent}">{esc(issuer)}</text>'
            f'<text x="{x + 24:.0f}" y="{62 if len(lines) > 1 else 66}" font-family="{FONT}" font-size="16" font-weight="700" '
            f'fill="#F0F6FC">{tsp}</text>'
            + (f'<text x="{x + cw - 20:.0f}" y="34" text-anchor="end" font-family="{MONO}" font-size="11" '
               f'fill="#8B949E">{esc(note)}</text>' if note else
               f'<g transform="translate({x + cw - 44:.0f},18)" fill="none" stroke="{accent}" stroke-width="1.6" '
               f'stroke-linecap="round" stroke-linejoin="round">{award}</g>')
            + '</g>'
        )
    body = f"""
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    {REDUCED}
  </style>
  {''.join(cards)}"""
    return svg(w, ch, "Certifications: " + "; ".join(f"{c[0]} {c[2]}" for c in CERTS), body)


# ---------------------------------------------------------------- proof in numbers

# (number, label, evidence, accent): every figure comes from a repository or the résumé.
HIGHLIGHTS = [
    ("15+", "interfaces migrated", "webMethods → Camel, in production", "#818CF8"),
    ("180+", "automated tests", "pytest, Playwright, Maestro, JUnit", "#22D3EE"),
    ("31", "data-quality checks", "dbt tests on every pipeline build", "#38BDF8"),
    ("10", "integration POCs", "REST, Kafka, AWS, Docker", "#F0ABFC"),
]


def highlights() -> str:
    """A single stat strip: big number, label, and where the number comes from."""
    w, h = 1000, 150
    cw = w / len(HIGHLIGHTS)
    cols = []
    for i, (num, label, proof, accent) in enumerate(HIGHLIGHTS):
        x = i * cw + 30
        sep = (f'<rect x="{i * cw:.0f}" y="34" width="1" height="{h - 68}" fill="#30363D"/>' if i else "")
        cols.append(
            f'{sep}<g class="rise" style="animation-delay:{0.1 + i * 0.12:.2f}s">'
            f'<text x="{x:.0f}" y="70" font-family="{FONT}" font-size="40" font-weight="800" fill="{accent}" '
            f'letter-spacing="-1">{esc(num)}</text>'
            f'<text x="{x:.0f}" y="98" font-family="{FONT}" font-size="15" font-weight="600" fill="#F0F6FC">{esc(label)}</text>'
            f'<text x="{x:.0f}" y="120" font-family="{MONO}" font-size="10.5" fill="#8B949E">{esc(proof)}</text></g>'
        )
    body = f"""
  <defs>{ACCENT_LINE}</defs>
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    {REDUCED}
  </style>
  {surface(w, h)}
  {''.join(cols)}"""
    return svg(w, h, "Proof in numbers: " + "; ".join(f"{n} {l} ({p})" for n, l, p, _ in HIGHLIGHTS), body)


# ---------------------------------------------------------------- currently exploring (roadmap)

STATUS = {"deepening": "#818CF8", "building": "#22D3EE", "learning": "#F0ABFC"}

# (topic, detail, status): learning interests, not claims of expertise.
EXPLORING = [
    ("Advanced Apache Camel", "EIPs, error handling", "deepening"),
    ("Event-driven Kafka", "retries, dead letters", "building"),
    ("Data pipelines", "Airbyte, dbt, Snowflake", "building"),
    ("AI agents", "Claude API, MCP, RAG", "learning"),
    ("Full-stack apps", "React, Next.js, TypeScript", "learning"),
]


def exploring() -> str:
    """A roadmap track: a light travels along it past one stop per topic."""
    w, h = 1000, 196
    n = len(EXPLORING)
    cw = (w - 40) / n
    ty = 52
    x0, x1 = 20 + cw / 2, 20 + cw * (n - .5)
    stops = []
    for i, (topic, detail, status) in enumerate(EXPLORING):
        cx = 20 + cw * (i + .5)
        col = STATUS[status]
        pill_w = 16 + len(status) * 7
        stops.append(
            f'<g class="rise" style="animation-delay:{0.1 + i * 0.12:.2f}s">'
            f'<circle cx="{cx:.0f}" cy="{ty}" r="9" fill="#0D1117" stroke="{col}" stroke-width="2"/>'
            f'<circle cx="{cx:.0f}" cy="{ty}" r="3.5" fill="{col}"/>'
            f'<text x="{cx:.0f}" y="{ty + 42}" text-anchor="middle" font-family="{FONT}" font-size="15" '
            f'font-weight="700" fill="#F0F6FC">{esc(topic)}</text>'
            f'<text x="{cx:.0f}" y="{ty + 64}" text-anchor="middle" font-family="{FONT}" font-size="12.5" '
            f'fill="#8B949E">{esc(detail)}</text>'
            f'<rect x="{cx - pill_w / 2:.0f}" y="{ty + 82}" width="{pill_w}" height="22" rx="11" fill="{col}" '
            f'fill-opacity=".12" stroke="{col}" stroke-opacity=".5"/>'
            f'<text x="{cx:.0f}" y="{ty + 97}" text-anchor="middle" font-family="{MONO}" font-size="11" '
            f'fill="{col}">{esc(status)}</text></g>'
        )
    track = f"M{x0:.0f},{ty} H{x1:.0f}"
    body = f"""
  <defs>{ACCENT_LINE}
    <radialGradient id="glow"><stop offset="0" stop-color="#E0F2FE"/><stop offset=".4" stop-color="#22D3EE" stop-opacity=".7"/>
      <stop offset="1" stop-color="#22D3EE" stop-opacity="0"/></radialGradient>
  </defs>
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    .travel {{ animation: fade 1s .9s both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .travel {{ display: none; }} }}
  </style>
  {surface(w, h)}
  <path d="{track}" stroke="#30363D" stroke-width="2"/>
  <path d="{track}" stroke="url(#acc)" stroke-width="2" stroke-opacity=".7"/>
  <g class="travel"><circle r="10" fill="url(#glow)"><animateMotion dur="9s" repeatCount="indefinite" path="{track}"/></circle></g>
  {''.join(stops)}"""
    return svg(w, h, "Currently exploring: " + "; ".join(f"{t} ({d}), {s}" for t, d, s in EXPLORING), body)


# ---------------------------------------------------------------- architecture diagrams

KIND = {"svc": "#818CF8", "topic": "#22D3EE", "store": "#38BDF8", "err": "#FB7185", "ext": "#8B949E",
        "ai": "#F0ABFC", "test": "#4ADE80"}
NODE_H = 52


def _anchor(a: tuple, b: tuple) -> str:
    """Edge path between two node boxes (x, y, w, ...): side to side if b is to the right, else top/bottom."""
    ax, ay, aw = a[:3]
    bx, by, bw = b[:3]
    if bx >= ax + aw - 1:
        x1, y1, x2, y2 = ax + aw, ay + NODE_H / 2, bx, by + NODE_H / 2
        mx = (x1 + x2) / 2
        return f"M{x1:.0f},{y1:.0f} C{mx:.0f},{y1:.0f} {mx:.0f},{y2:.0f} {x2 - 2:.0f},{y2:.0f}"
    x1, x2 = ax + aw / 2, bx + bw / 2
    if by > ay:
        y1, y2 = ay + NODE_H, by
    else:
        y1, y2 = ay, by + NODE_H
    my = (y1 + y2) / 2
    return f"M{x1:.0f},{y1:.0f} C{x1:.0f},{my:.0f} {x2:.0f},{my:.0f} {x2:.0f},{y2 + (-2 if by > ay else 2):.0f}"


def architecture(caption: str, title: str, h: int, nodes: dict, edges: list, extra: str = "") -> str:
    """Boxes-and-arrows diagram on the shared surface. edges: (from, to, style) with style flow | dash | err,
    or (None, path, style, label) for a hand-drawn path."""
    w = 1000
    markers = "".join(
        f'<marker id="ar-{k}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z" fill="{c}"/></marker>' for k, c in
        (("flow", "#6E7681"), ("dash", "#22D3EE"), ("err", "#FB7185")))
    lines, dots = [], []
    for n, e in enumerate(edges):
        if e[0] is None:
            d, style = e[1], e[2]
        else:
            d, style = _anchor(nodes[e[0]], nodes[e[1]]), e[2]
        col = {"flow": "#6E7681", "dash": "#22D3EE", "err": "#FB7185"}[style]
        dash = '' if style == "flow" else ' stroke-dasharray="5 5"'
        lines.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-opacity=".8" stroke-width="1.5"{dash} '
                     f'marker-end="url(#ar-{style})"/>')
        if style == "flow":
            dots.append(f'<circle r="3" fill="#22D3EE"><animateMotion dur="2.6s" begin="{n * .35:.2f}s" '
                        f'repeatCount="indefinite" path="{d}"/></circle>')
        if len(e) > 3:
            lx, ly, text = e[3]
            lines.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" font-family="{MONO}" font-size="11" '
                         f'fill="{col}">{esc(text)}</text>')
    boxes = []
    for i, (key, (x, y, bw, name, sub, kind)) in enumerate(nodes.items()):
        col = KIND[kind]
        boxes.append(
            f'<g class="rise" style="animation-delay:{0.05 + i * 0.07:.2f}s">'
            f'<rect x="{x}" y="{y}" width="{bw}" height="{NODE_H}" rx="10" fill="#161B22" stroke="{col}" '
            f'stroke-opacity=".7"/>'
            f'<rect x="{x}" y="{y + 12}" width="3" height="{NODE_H - 24}" rx="1.5" fill="{col}"/>'
            f'<text x="{x + bw / 2:.0f}" y="{y + 22}" text-anchor="middle" font-family="{FONT}" font-size="13.5" '
            f'font-weight="700" fill="#F0F6FC">{esc(name)}</text>'
            f'<text x="{x + bw / 2:.0f}" y="{y + 40}" text-anchor="middle" font-family="{MONO}" font-size="10.5" '
            f'fill="#8B949E">{esc(sub)}</text></g>')
    body = f"""
  <defs>{ACCENT_LINE}{markers}</defs>
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .dots {{ display: none; }} }}
  </style>
  {surface(w, h)}
  <text x="24" y="30" font-family="{MONO}" font-size="12" fill="#8B949E">// {esc(caption)}</text>
  {extra}
  {''.join(lines)}
  <g class="dots">{''.join(dots)}</g>
  {''.join(boxes)}"""
    return svg(w, h, title, body)


def arch_order_hub() -> str:
    n = {
        "client": (24, 108, 112, "Client", "POST /api/orders", "ext"),
        "api": (166, 108, 150, "REST API", "Spring · validation", "svc"),
        "inbound": (346, 108, 150, "orders.inbound", "Kafka topic", "topic"),
        "proc": (528, 108, 180, "Camel processor", "idempotent · enricher", "svc"),
        "express": (810, 52, 166, "orders.express", "router: EXPRESS", "topic"),
        "standard": (810, 164, 166, "orders.standard", "router: STANDARD", "topic"),
        "review": (452, 212, 160, "orders.review", "wire tap · high value", "topic"),
        "dlq": (628, 212, 160, "orders.dlq", "retries exhausted", "err"),
    }
    e = [("client", "api", "flow"), ("api", "inbound", "flow"), ("inbound", "proc", "flow"),
         ("proc", "express", "flow"), ("proc", "standard", "flow"), ("proc", "review", "dash"),
         ("proc", "dlq", "err")]
    return architecture("order-integration-hub · Java 21 · Spring Boot · Camel · Kafka",
                        "Order integration hub architecture: client posts an order to a Spring REST API, which "
                        "publishes to the Kafka topic orders.inbound; a Camel processor de-duplicates (idempotent "
                        "consumer), enriches and routes each order to orders.express or orders.standard, copies "
                        "high-value orders to orders.review with a wire tap, and sends failures to orders.dlq.",
                        284, n, e)


def arch_code_review() -> str:
    y = 92
    n = {
        "pr": (20, y, 136, "GitHub PR", "metadata + .diff", "ext"),
        "parser": (180, y, 140, "Diff parser", "line-number map", "svc"),
        "select": (344, y, 150, "Selector", "ignore · size budget", "svc"),
        "llm": (518, y, 140, "Claude", "structured output", "ai"),
        "valid": (682, y, 140, "Validator", "findings vs. diff", "svc"),
        "render": (846, y, 134, "Renderer", "inline comments", "svc"),
    }
    back = f"M913,{y + NODE_H} C913,{y + 120} 88,{y + 120} 88,{y + NODE_H + 2}"
    e = [("pr", "parser", "flow"), ("parser", "select", "flow"), ("select", "llm", "flow"),
         ("llm", "valid", "flow"), ("valid", "render", "flow"),
         (None, back, "dash", (500, y + 116, "one review per PR, posted back to GitHub"))]
    return architecture("ai-code-review-agent · Python · Claude API · Pydantic · GitHub Actions",
                        "AI code-review agent architecture: a GitHub pull request diff is parsed with line numbers, "
                        "filtered by ignore rules and a size budget, reviewed by Claude with structured output, "
                        "validated against the changed lines, and rendered as one review with inline comments "
                        "posted back to the pull request.",
                        236, n, e)


def arch_pipeline() -> str:
    y = 76
    n = {
        "mysql": (20, y, 130, "MySQL 8.4", "binlog · ROW", "store"),
        "airbyte": (178, y, 130, "Airbyte", "CDC · dedupe", "svc"),
        "raw": (336, y, 130, "RAW", "LOADER role", "store"),
        "stg": (494, y, 140, "STAGING", "dbt views", "svc"),
        "an": (662, y, 140, "ANALYTICS", "dbt marts", "store"),
        "bi": (830, y, 150, "BI / analysts", "REPORTER role", "ext"),
        "tests": (560, 176, 176, "dbt tests", "31 checks · CI on DuckDB", "test"),
    }
    e = [("mysql", "airbyte", "flow"), ("airbyte", "raw", "flow"), ("raw", "stg", "flow"),
         ("stg", "an", "flow"), ("an", "bi", "flow"), ("tests", "stg", "dash"), ("tests", "an", "dash")]
    return architecture("mysql-snowflake-pipeline · Airbyte · dbt · Snowflake",
                        "MySQL to Snowflake ELT pipeline architecture: MySQL binlog changes are replicated by Airbyte "
                        "CDC into the RAW schema, modelled by dbt into STAGING views and ANALYTICS marts read by BI, "
                        "with 31 dbt data-quality tests that also run on DuckDB in CI.",
                        252, n, e)


# ---------------------------------------------------------------- tech stack

ICON_DATA = json.loads((pathlib.Path(__file__).with_name("icons.json")).read_text(encoding="utf-8"))["icons"]

# (name, simple-icons slug or None, used at work). Work flags follow
# personal-vault/resume/master/skills-inventory.md; everything else is from personal projects.
STACK = [
    ("Integration", "#818CF8", [("Apache Camel", "apache", 1), ("Apache Kafka", "apachekafka", 1),
                                ("webMethods", None, 1), ("IBM API Gateway", None, 1), ("REST APIs", None, 1)]),
    ("Backend & Web", "#22D3EE", [("Python", "python", 0), ("FastAPI", "fastapi", 0), ("Java", "openjdk", 0),
                                  ("Spring Boot", "springboot", 0), ("TypeScript", "typescript", 0),
                                  ("React", "react", 0), ("PostgreSQL", "postgresql", 0)]),
    ("Testing", "#4ADE80", [("JUnit 5", "junit5", 0), ("pytest", "pytest", 0), ("Playwright", None, 0),
                            ("Maestro", None, 0), ("Hypothesis", None, 0)]),
    ("Data", "#38BDF8", [("Snowflake", "snowflake", 0), ("dbt", None, 0), ("Airbyte", "airbyte", 0),
                         ("MySQL", "mysql", 0), ("SQL", None, 0)]),
    ("DevOps", "#FBBF24", [("Docker", "docker", 1), ("Kubernetes", "kubernetes", 1), ("Jenkins", "jenkins", 1),
                           ("Grafana", "grafana", 1), ("GitHub Actions", "githubactions", 0),
                           ("Terraform", "terraform", 0)]),
    ("Cloud & AI", "#F0ABFC", [("Azure", None, 1), ("AWS", None, 0), ("Claude API", "claude", 0)]),
]


MONOGRAMS = {"webMethods": "wM", "IBM API Gateway": "GW", "REST APIs": "API", "Playwright": "PW",
             "Maestro": "M", "Hypothesis": "H", "dbt": "dbt", "SQL": "SQL", "AWS": "AWS", "Azure": "Az"}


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
    pad, row_h, tile_h, label_w, top = 30, 58, 40, 150, 34
    h = pad * 2 + top + row_h * len(STACK) - (row_h - tile_h)
    parts = [
        f'<text x="{pad}" y="{pad + 8}" font-family="{MONO}" font-size="12" fill="#8B949E">// tech stack</text>'
        f'<g font-family="{FONT}" font-size="12.5" fill="#8B949E">'
        f'<circle cx="{w - 290}" cy="{pad + 4}" r="4" fill="#4ADE80"/><text x="{w - 280}" y="{pad + 8}">used at work</text>'
        f'<circle cx="{w - 166}" cy="{pad + 4}" r="4" fill="none" stroke="#8B949E" stroke-width="1.3"/>'
        f'<text x="{w - 156}" y="{pad + 8}">personal projects</text></g>'
    ]
    k = 0
    for r, (label, accent, items) in enumerate(STACK):
        y = pad + top + r * row_h
        parts.append(
            f'<g class="rise" style="animation-delay:{0.1 + r * 0.1:.2f}s">'
            f'<rect x="{pad}" y="{y + 12}" width="4" height="16" rx="2" fill="{accent}"/>'
            f'<text x="{pad + 14}" y="{y + 25}" font-family="{FONT}" font-size="14" font-weight="700" '
            f'fill="#F1F5F9">{esc(label)}</text></g>'
        )
        x = pad + label_w
        for name, slug, work in items:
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
                f'<rect x="{x}" y="{y}" width="{tw:.0f}" height="{tile_h}" rx="12" fill="#161B22" '
                f'stroke="{"#2EA04366" if work else "#30363D"}"/>'
                + (f'<circle cx="{x + tw - 8:.0f}" cy="{y + 8}" r="3" fill="#4ADE80"/>' if work else "")
                + f'<rect class="wave" x="{x}" y="{y}" width="{tw:.0f}" height="{tile_h}" rx="12" fill="{accent}" '
                f'style="animation-delay:{(r + k % 6) * 0.22:.2f}s"/>'
                f'{glyph}<text x="{x + 40}" y="{y + 25}" font-family="{FONT}" font-size="13" fill="#E2E8F0">{esc(name)}</text></g>'
            )
            x += tw + 10
            k += 1
    body = f"""
  <defs>{ACCENT_LINE}</defs>
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    .wave {{ opacity: 0; animation: wave 7s ease-in-out infinite; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes wave {{ 0%, 100% {{ opacity: 0; }} 8% {{ opacity: .16; }} 18% {{ opacity: 0; }} }}
    {REDUCED}
  </style>
  {surface(w, h)}
  {''.join(parts)}"""
    return svg(w, h, "Tech stack. " + " ".join(f"{label}: {', '.join(n + (' (work)' if wk else '') for n, _, wk in items)}." for label, _, items in STACK), body)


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


# ---------------------------------------------------------------- footer

def _wave(amp: float, phase: float, base: float, w: int, h: int, length: float = 380) -> str:
    pts = " ".join(f"L{x:.0f},{base + amp * math.sin(2 * math.pi * x / length + phase):.1f}"
                   for x in range(0, w + 1, 10))
    return "M" + pts[1:] + f" L{w},{h} L0,{h} Z"


def footer() -> str:
    """Closing card and call to action (the README links it to LinkedIn)."""
    w, h = 1000, 180
    waves = []
    for colour, op, amp, base, dur in (("#818CF8", .14, 7, 150, 9), ("#22D3EE", .12, 6, 160, 12),
                                       ("#F0ABFC", .10, 5, 170, 15)):
        a, b = _wave(amp, 0, base, w, h), _wave(amp, math.pi, base, w, h)
        waves.append(f'<path d="{a}" fill="{colour}" fill-opacity="{op}">'
                     f'<animate attributeName="d" values="{a};{b};{a}" dur="{dur}s" repeatCount="indefinite" '
                     f'calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/></path>')
    body = f"""
  <defs>{ACCENT_LINE}</defs>
  <style>
    .rise {{ animation: rise .7s cubic-bezier(.2,.8,.2,1) both; }}
    .nudge {{ animation: nudge 1.6s ease-in-out infinite; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes nudge {{ 50% {{ transform: translateX(4px); }} }}
    {REDUCED}
  </style>
  {surface(w, h)}
  <g clip-path="url(#surf)">{''.join(waves)}</g>
  <text class="rise" x="48" y="52" font-family="{MONO}" font-size="13" fill="#8B949E">// let's connect</text>
  <text class="rise" style="animation-delay:.1s" x="46" y="92" font-family="{FONT}" font-size="28" font-weight="800"
        fill="#F0F6FC" letter-spacing="-.5">Let's build something reliable.</text>
  <text class="rise" style="animation-delay:.2s" x="48" y="122" font-family="{FONT}" font-size="15" fill="#8B949E">Open to Backend, Integration, Test Automation and Cloud roles.</text>
  <g class="rise" style="animation-delay:.3s">
    <rect x="{w - 278}" y="62" width="230" height="44" rx="22" fill="#161B22" stroke="url(#acc)" stroke-width="1.5"/>
    <g transform="translate({w - 256},75) scale(.75)"><path d="{LINKEDIN_PATH}" fill="#58A6FF"/></g>
    <text x="{w - 226}" y="89" font-family="{FONT}" font-size="15" font-weight="600" fill="#F0F6FC">Message me on LinkedIn</text>
  </g>"""
    return svg(w, h, "Let's build something reliable. Open to Backend, Integration, Test Automation and Cloud roles. "
                     "Message me on LinkedIn.", body)


# ---------------------------------------------------------------- main

def main() -> None:
    (ASSETS / "architecture").mkdir(parents=True, exist_ok=True)
    builders = {"hero": hero, "connect": connect_button, "tech": tech, "projects": projects,
                "certs": certs, "footer": footer,
                "highlights": highlights, "exploring": exploring, "email": email_button,
                "architecture/order-integration-hub": arch_order_hub,
                "architecture/ai-code-review-agent": arch_code_review,
                "architecture/mysql-snowflake-pipeline": arch_pipeline}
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
