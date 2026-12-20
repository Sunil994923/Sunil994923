"""Build the SVG cards of the profile README, each in a light and a dark variant.

The README shows every card through <picture> with a prefers-color-scheme source, so the cards
follow the visitor's GitHub theme:

    assets/hero.svg                     banner (theme-neutral)
    assets/linkedin.svg                 LinkedIn link tile (theme-neutral)
    assets/{light,dark}/email.svg       email link tile (only when PROFILE_EMAIL is set)
    assets/{light,dark}/work.svg        "At work": role and four highlights
    assets/{light,dark}/map.svg         "One order, end to end": how the projects connect
    assets/{light,dark}/h-projects.svg, h-labs.svg     section headings
    assets/{light,dark}/p-<repo>.svg    one card per featured project (README links each to its repo)
    assets/{light,dark}/k-<repo>.svg    one card per knowledge & labs repository
    assets/{light,dark}/tech.svg, certs.svg, glance.svg, cta.svg

"GitHub at a glance" reads totals for the public repositories from the GitHub GraphQL API.
.github/workflows/refresh-cards.yml rebuilds it every week.

The contact email is not stored in this repository's code: set PROFILE_EMAIL to draw the email
tile and fill the README contact block (between <!-- contact:start --> and <!-- contact:end -->).
Without it, both are left as they are.

Usage:  GH_TOKEN=<token> python scripts/build_cards.py
        python scripts/build_cards.py --static-only   (no API calls; uses scripts/stats-cache.json)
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
CACHE = ROOT / "scripts" / "stats-cache.json"
LOGIN = "Sunil994923"

# Generated output (test reports, rendered notebooks) skews the language mix.
EXCLUDED_LANGUAGES = {"HTML", "Jupyter Notebook"}

FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "'Cascadia Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

LINKEDIN = "https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"
EMAIL = os.environ.get("PROFILE_EMAIL", "").strip()
LINKEDIN_PATH = ("M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9"
                 "h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 "
                 "0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 "
                 "2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 "
                 "24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z")

THEMES = {
    "light": {"bg": "#FFFFFF", "soft": "#F6F8FA", "line": "#D8DEE4", "fg": "#1F2328", "mut": "#59636E",
              "a1": "#4F46E5", "a2": "#0891B2", "a3": "#C026D3", "work": "#16A34A"},
    "dark": {"bg": "#151B23", "soft": "#1C232D", "line": "#30363D", "fg": "#E6EDF3", "mut": "#8B949E",
             "a1": "#818CF8", "a2": "#22D3EE", "a3": "#F0ABFC", "work": "#4ADE80"},
}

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
    """Totals for the PUBLIC, non-fork, non-archived repositories, so the card only shows what a visitor can check."""
    year_start = f"{dt.date.today().year}-01-01T00:00:00Z"
    data = graphql(
        """
        query($login: String!, $since: GitTimestamp!) {
          user(login: $login) {
            repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
              totalCount
              nodes {
                isArchived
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
        {"login": LOGIN, "since": year_start},
    )["user"]
    repos = data["repositories"]
    langs: dict[str, list] = {}
    commits = commits_year = 0
    active = [r for r in repos["nodes"] if not r["isArchived"]]
    for repo in active:
        for edge in repo["languages"]["edges"]:
            entry = langs.setdefault(edge["node"]["name"], [0, edge["node"]["color"] or "#94A3B8"])
            entry[0] += edge["size"]
        target = (repo["defaultBranchRef"] or {}).get("target") or {}
        commits += target.get("all", {}).get("totalCount", 0)
        commits_year += target.get("year", {}).get("totalCount", 0)
    result = {"repos": len(active), "commits": commits, "commits_year": commits_year,
              "year": dt.date.today().year, "languages": langs, "updated": dt.date.today().isoformat()}
    CACHE.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    return result


# ---------------------------------------------------------------- shared pieces

def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def svg(w: float, h: float, title: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>{body}\n</svg>\n')


REDUCED = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
# Content is drawn static: a viewer that does not play SVG animation must still show every word.
# Only decorative parts move.
STYLE = f"<style>{REDUCED}</style>"


def accent(t: dict) -> str:
    """Animated indigo → cyan → pink gradient for the top edge of cards, plus the number gradient."""
    return (f'<linearGradient id="acc" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="500" y2="0" spreadMethod="reflect">'
            f'<stop offset="0" stop-color="{t["a1"]}"/><stop offset=".5" stop-color="{t["a2"]}"/>'
            f'<stop offset="1" stop-color="{t["a3"]}"/>'
            f'<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="1000 0" dur="8s" '
            f'repeatCount="indefinite"/></linearGradient>'
            f'<linearGradient id="num" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["a1"]}"/>'
            f'<stop offset="1" stop-color="{t["a2"]}"/></linearGradient>')


ICONS = {
    "work": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
    "flow": '<circle cx="5" cy="12" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/>'
            '<path d="M7.5 12h4l5-5M11.5 12l5 5"/>',
    "repo": '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2z"/><path d="M4 20a2 2 0 0 0 2 2h13v-4"/>',
    "stack": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "glance": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "cert": '<circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-3 5 3-1.5-7"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 6.5 8.5 6.5 8.5-6.5"/>',
}


def glyph(icon: str, x: float, y: float, box: float, size: float, colour: str, stroke: float = 1.9) -> str:
    """A 24-unit line icon, centred in a box of side `box` at (x, y)."""
    k = size / 24
    off = (box - size) / 2
    return (f'<g transform="translate({x + off:.2f},{y + off:.2f}) scale({k:.4f})" fill="none" stroke="{colour}" '
            f'stroke-width="{stroke / k:.2f}" stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>')


def icon_box(t: dict, icon: str, x: float, y: float, box: float = 30, size: float = 14) -> str:
    return (f'<rect x="{x + .5}" y="{y + .5}" width="{box - 1}" height="{box - 1}" rx="{box * .27:.1f}" fill="{t["a1"]}" '
            f'fill-opacity=".10" stroke="{t["a1"]}" stroke-opacity=".32"/>' + glyph(icon, x, y, box, size, t["a1"]))


def heading(t: dict, icon: str, title: str, aside: str = "", w: float = 1000) -> str:
    """Section heading drawn inside the SVG: icon square + title (+ optional note on the right)."""
    out = icon_box(t, icon, 0, 1) + (f'<text x="44" y="23" font-family="{FONT}" font-size="20" font-weight="700" '
                                     f'fill="{t["fg"]}">{esc(title)}</text>')
    if aside:
        out += (f'<text x="{w - 2}" y="22" text-anchor="end" font-family="{FONT}" font-size="13" '
                f'fill="{t["mut"]}">{esc(aside)}</text>')
    return out


def card(t: dict, x: float, y: float, w: float, h: float, cid: str, edge: bool = True, rx: int = 14) -> str:
    out = (f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>'
           f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="{t["bg"]}" stroke="{t["line"]}"/>')
    if edge:
        out += f'<rect clip-path="url(#{cid})" x="{x}" y="{y}" width="{w}" height="3" fill="url(#acc)"/>'
    return out


def text_w(s: str, size: float) -> float:
    """Rough rendered width of `s` in the UI font: enough to lay out chips without a browser."""
    return len(s) * size * 0.56


def chip(t: dict, x: float, y: float, label: str, kind: str = "soft", size: float = 12) -> tuple[str, float]:
    w = text_w(label, size) + (30 if kind == "work" else 20)
    if kind == "work":
        style = f'fill="{t["work"]}" fill-opacity=".10" stroke="{t["work"]}" stroke-opacity=".45"'
    elif kind == "metric":
        style = f'fill="{t["a1"]}" fill-opacity=".10" stroke="{t["a1"]}" stroke-opacity=".40"'
    else:
        style = f'fill="{t["soft"]}" stroke="{t["line"]}"'
    h = size + 14
    dot = f'<circle cx="{x + 12}" cy="{y + h / 2}" r="3" fill="{t["work"]}"/>' if kind == "work" else ""
    colour = t["a1"] if kind == "metric" else t["fg"]
    weight = ' font-weight="600"' if kind == "metric" else ""
    out = (f'<rect x="{x + .5:.1f}" y="{y + .5}" width="{w - 1:.1f}" height="{h - 1}" rx="7" {style}/>{dot}'
           f'<text x="{x + (22 if kind == "work" else 10):.1f}" y="{y + h / 2 + size * .36:.1f}" font-family="{FONT}" '
           f'font-size="{size}"{weight} fill="{colour}">{esc(label)}</text>')
    return out, w


# ---------------------------------------------------------------- hero (theme-neutral)

def _edge(amp: float, phase: float, base: float, w: int, length: float = 520) -> str:
    return " ".join(f"L{x},{base + amp * math.sin(2 * math.pi * x / length + phase):.1f}" for x in range(w, -1, -10))


TITLE = "Software Engineer · Enterprise Integration"
CORE = ["Apache Camel", "webMethods", "Kafka", "Python", "Java"]
TAGLINE = "Integrations that never lose data."


def hero() -> str:
    w, bh, h = 1000, 200, 268
    banner_a = f"M0,0 H{w} " + _edge(7, 0, bh - 16, w) + " Z"
    banner_b = f"M0,0 H{w} " + _edge(7, math.pi, bh - 16, w) + " Z"
    veil = lambda ph: f"M{w},{bh} L0,{bh} " + " ".join(  # noqa: E731
        f"L{x},{bh - 34 + 8 * math.sin(2 * math.pi * x / 430 + ph):.1f}" for x in range(0, w + 1, 10)) + " Z"
    veil_a, veil_b = veil(1.2), veil(1.2 + math.pi)
    size, n = 24, len(TAGLINE)
    tw = n * size * 0.6
    x0, base = (w - tw) / 2, 248
    spline = 'calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"'
    pill_w = [text_w(s, 13.5) + 26 for s in CORE]
    px = (w - sum(pill_w) - 10 * (len(CORE) - 1)) / 2
    pills = []
    for label, pw in zip(CORE, pill_w):
        pills.append(f'<rect x="{px:.1f}" y="134" width="{pw:.1f}" height="28" rx="14" fill="#ffffff" fill-opacity=".16" '
                     f'stroke="#ffffff" stroke-opacity=".45"/><text x="{px + pw / 2:.1f}" y="153" text-anchor="middle" '
                     f'font-family="{FONT}" font-size="13.5" font-weight="600" fill="#ffffff">{esc(label)}</text>')
        px += pw + 10
    body = f"""
  <defs>
    <linearGradient id="bg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{w}" y2="0">
      <stop offset="0" stop-color="#6366F1"><animate attributeName="stop-color" values="#6366F1;#3B82F6;#6366F1" dur="14s" repeatCount="indefinite"/></stop>
      <stop offset=".5" stop-color="#3B82F6"/>
      <stop offset="1" stop-color="#C026D3"><animate attributeName="stop-color" values="#C026D3;#6366F1;#C026D3" dur="14s" repeatCount="indefinite"/></stop>
    </linearGradient>
    <clipPath id="round"><rect width="{w}" height="{bh}" rx="16"/></clipPath>
    <clipPath id="ty"><rect class="clip" x="{x0:.1f}" y="{base - size}" width="{tw + 2:.1f}" height="{size * 1.6:.0f}"/></clipPath>
  </defs>
  <style>
    .clip {{ transform-box: fill-box; transform-origin: left; animation: type 2.4s steps({n}, end) .7s both; }}
    .cur {{ animation: move 2.4s steps({n}, end) .7s both; }}
    .blink {{ animation: blink 1s steps(1) infinite; }}
    @keyframes type {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
    @keyframes move {{ from {{ transform: translateX(0); }} to {{ transform: translateX({tw:.1f}px); }} }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    @keyframes ping {{ 0% {{ r: 4; opacity: .8; }} 80%, 100% {{ r: 11; opacity: 0; }} }}
    .ping {{ animation: ping 2s ease-out infinite; }}
    {REDUCED}
  </style>
  <clipPath id="wavy"><path d="{banner_a}"><animate attributeName="d" values="{banner_a};{banner_b};{banner_a}" dur="10s" repeatCount="indefinite" {spline}/></path></clipPath>
  <g clip-path="url(#round)">
    <path d="{banner_a}" fill="url(#bg)"><animate attributeName="d" values="{banner_a};{banner_b};{banner_a}" dur="10s" repeatCount="indefinite" {spline}/></path>
    <g clip-path="url(#wavy)"><path d="{veil_a}" fill="#ffffff" fill-opacity=".18"><animate attributeName="d" values="{veil_a};{veil_b};{veil_a}" dur="8s" repeatCount="indefinite" {spline}/></path></g>
  </g>
  <rect x="{w - 178}" y="18" width="158" height="32" rx="16" fill="#ffffff" fill-opacity=".18" stroke="#ffffff" stroke-opacity=".4"/>
  <circle class="ping" cx="{w - 156}" cy="34" r="4" fill="#4ADE80"/>
  <circle cx="{w - 156}" cy="34" r="4.5" fill="#4ADE80"/>
  <text x="{w - 142}" y="39" font-family="{FONT}" font-size="14" font-weight="600" fill="#ffffff">Open to work</text>
  <text x="{w / 2}" y="78" text-anchor="middle" font-family="{FONT}" font-size="44" font-weight="800"
        fill="#ffffff" letter-spacing="-1">Sunil Kumar Thadapaneni</text>
  <text x="{w / 2}" y="114" text-anchor="middle" font-family="{FONT}"
        font-size="19" font-weight="600" fill="#ffffff" fill-opacity=".95">{esc(TITLE)} · Hyderabad, India</text>
  {''.join(pills)}
  <text clip-path="url(#ty)" x="{x0:.1f}" y="{base}" font-family="{MONO}" font-size="{size}" textLength="{tw:.1f}"
        lengthAdjust="spacingAndGlyphs" fill="#6366F1">{esc(TAGLINE)}</text>
  <g class="cur"><rect class="blink" x="{x0 + 1:.1f}" y="{base - size * .85:.1f}" width="2.5" height="{size * 1.1:.1f}" fill="#6366F1"/></g>"""
    return svg(w, h, f"Sunil Kumar Thadapaneni, {TITLE}, Hyderabad, India. Core skills: {', '.join(CORE)}. "
                     f"Open to work. {TAGLINE}", body)


# ---------------------------------------------------------------- link tiles

TILE_W, TILE_H = 320, 64


def linkedin_tile() -> str:
    w, h = TILE_W, TILE_H
    body = f"""
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6366F1"/><stop offset="1" stop-color="#3B82F6"/></linearGradient></defs>
  <rect width="{w}" height="{h}" rx="12" fill="url(#g)"/>
  <rect x="14" y="14" width="36" height="36" rx="9" fill="#ffffff" fill-opacity=".2"/>
  <g transform="translate(24,24) scale(.6667)"><path d="{LINKEDIN_PATH}" fill="#ffffff"/></g>
  <text x="64" y="29" font-family="{FONT}" font-size="15.5" font-weight="700" fill="#ffffff">LinkedIn</text>
  <text x="64" y="48" font-family="{FONT}" font-size="12.5" fill="#ffffff" fill-opacity=".88">Connect and view my experience</text>
  <text x="{w - 18}" y="38" text-anchor="end" font-family="{FONT}" font-size="16" fill="#ffffff">↗</text>"""
    return svg(w, h, "LinkedIn: connect and view my experience", body)


def email_tile(t: dict, address: str) -> str:
    w, h = TILE_W, TILE_H
    body = f"""
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>
  {icon_box(t, "mail", 14, 14, 36, 17)}
  <text x="64" y="29" font-family="{FONT}" font-size="15.5" font-weight="700" fill="{t["fg"]}">Email</text>
  <text x="64" y="48" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(address)}</text>
  <text x="{w - 18}" y="38" text-anchor="end" font-family="{FONT}" font-size="16" fill="{t["mut"]}">↗</text>"""
    return svg(w, h, f"Email {address}", body)


def picture(name: str, alt: str, attrs: str) -> str:
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/{name}.svg" />'
            f'<img src="assets/light/{name}.svg" alt="{esc(alt)}" {attrs} /></picture>')


def update_contact(address: str) -> None:
    """Fill the README contact block: LinkedIn tile, then the email tile."""
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- contact:start -->", "<!-- contact:end -->"
    if start not in text:
        print("README has no contact markers; block not written")
        return
    head, rest = text.split(start, 1)
    tail = rest.split(end, 1)[1]
    block = (f'<p align="center">\n'
             f'  <a href="{LINKEDIN}"><img src="assets/linkedin.svg" alt="LinkedIn: connect and view my experience" height="64" /></a>&nbsp;&nbsp;\n'
             f'  <a href="mailto:{address}">{picture("email", f"Email {address}", "height=\"64\"")}</a>\n'
             f'</p>')
    readme.write_text(f"{head}{start}\n{block}\n{end}{tail}", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- at work

ROLE = "Software Engineer – Enterprise Integration"
EMPLOYER = "Vkraft Software Services · Hyderabad"
ROLE_LINE = "Integration development, testing and production support for retail and supply-chain systems."
WORK = [("15+", "interfaces migrated", ["webMethods → Apache Camel", "YAML / Java DSL · JBang · Kaoto"]),
        ("5", "integrations taken live", ["2 JDE–WMS (Blue Yonder upgrade)", "3 3PL partner integrations"]),
        ("AKS", "platform migration", ["Integration Server → MSR", "on Azure Kubernetes Service"]),
        ("Kafka", "messaging backbone", ["Confluent · retries · DLQs", "schemas · idempotency"])]


def work(t: dict) -> str:
    w, top, ch = 1000, 46, 214
    h = top + ch + 1
    cols = []
    y0 = top + 92
    for i, (big, label, lines) in enumerate(WORK):
        x = i * w / 4 + 26
        sub = "".join(f'<text x="{x}" y="{y0 + 76 + j * 17}" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(s)}</text>'
                      for j, s in enumerate(lines))
        cols.append(f'<text x="{x}" y="{y0 + 32}" font-family="{FONT}" font-size="36" font-weight="800" letter-spacing="-1" '
                    f'fill="url(#num)">{esc(big)}</text>'
                    f'<text x="{x}" y="{y0 + 56}" font-family="{FONT}" font-size="14.5" font-weight="700" fill="{t["fg"]}">{esc(label)}</text>{sub}')
        if i:
            cols.append(f'<line x1="{i * w / 4}" y1="{y0 - 6}" x2="{i * w / 4}" y2="{top + ch - 18}" stroke="{t["line"]}"/>')
    body = (f"<defs>{accent(t)}</defs>{STYLE}{heading(t, 'work', 'At work', '2025 – present')}{card(t, 0, top, w, ch, 'c')}"
            f'<text x="26" y="{top + 36}" font-family="{FONT}" font-size="17" font-weight="700" fill="{t["fg"]}">{esc(ROLE)}'
            f'<tspan font-weight="400" fill="{t["mut"]}" font-size="14.5">   {esc(EMPLOYER)}</tspan></text>'
            f'<text x="26" y="{top + 60}" font-family="{FONT}" font-size="13.5" fill="{t["mut"]}">{esc(ROLE_LINE)}</text>'
            f'<line x1="26" y1="{top + 76}" x2="{w - 26}" y2="{top + 76}" stroke="{t["line"]}" stroke-dasharray="3 4"/>'
            + "".join(cols))
    title = (f"At work, 2025 to present: {ROLE}, {EMPLOYER}. {ROLE_LINE} "
             + "; ".join(f"{b} {label} ({', '.join(s)})" for b, label, s in WORK))
    return svg(w, h, title, body)


# ---------------------------------------------------------------- one order, end to end (system map)

STEPS = [("STEP 1", "Accept & route", "order-integration-hub", "Spring Boot · Camel · Kafka"),
         ("STEP 2", "Fulfil", "python-order-integration-platform", "FastAPI · Kafka → WMS"),
         ("STEP 3", "Analyse", "mysql-snowflake-pipeline", "Airbyte · Snowflake · dbt")]
SUPPORT = [("PATTERNS", "camel-integration-patterns", "the EIPs every step is built from"),
           ("QUALITY", "ai-code-review-agent", "reviews every pull request"),
           ("DELIVERY", "devops-cloud-labs", "builds, ships and runs it")]


def system_map(t: dict) -> str:
    w, top, ch = 1000, 46, 262
    h = top + ch + 1
    bx, bw, bh, gap = 112, 236, 92, 34
    by = top + 74
    parts = []
    py = top + 22
    parts.append(f'<rect x="{bx}" y="{py}" width="{3 * bw + 2 * gap}" height="34" rx="9" fill="{t["a3"]}" fill-opacity=".08" '
                 f'stroke="{t["a3"]}" stroke-opacity=".40" stroke-dasharray="4 3"/>'
                 f'<text x="{bx + 14}" y="{py + 22}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{t["a3"]}">{SUPPORT[0][0]}</text>'
                 f'<text x="{bx + 98}" y="{py + 22}" font-family="{MONO}" font-size="13" font-weight="700" fill="{t["a1"]}">{SUPPORT[0][1]}</text>'
                 f'<text x="{bx + 98 + text_w(SUPPORT[0][1], 13) * 1.07 + 12:.0f}" y="{py + 22}" font-family="{FONT}" font-size="13" fill="{t["mut"]}">{esc(SUPPORT[0][2])}</text>')
    mid = by + bh / 2
    parts.append(f'<text x="26" y="{mid - 4}" font-family="{FONT}" font-size="13" font-weight="700" fill="{t["fg"]}">Web shop</text>'
                 f'<text x="26" y="{mid + 14}" font-family="{FONT}" font-size="12" fill="{t["mut"]}">order placed</text>')
    end_x = bx + 3 * bw + 2 * gap + gap
    parts.append(f'<text x="{end_x}" y="{mid - 4}" font-family="{FONT}" font-size="13" font-weight="700" fill="{t["fg"]}">Reports</text>'
                 f'<text x="{end_x}" y="{mid + 14}" font-family="{FONT}" font-size="12" fill="{t["mut"]}">BI-ready</text>')

    def arrow(x1: float, x2: float) -> str:
        return (f'<line x1="{x1}" y1="{mid}" x2="{x2 - 6}" y2="{mid}" stroke="{t["mut"]}" stroke-width="1.6"/>'
                f'<path d="M{x2 - 8},{mid - 4.5} L{x2},{mid} L{x2 - 8},{mid + 4.5}" fill="none" stroke="{t["mut"]}" stroke-width="1.6" '
                f'stroke-linecap="round" stroke-linejoin="round"/>')

    # A small "order" travelling along the flow; drawn first so it passes behind the boxes (decorative)
    parts.append(f'<circle r="5" fill="{t["work"]}"><animateMotion dur="6s" repeatCount="indefinite" '
                 f'path="M96,{mid} L{end_x - 10},{mid}" keyPoints="0;1;1" keyTimes="0;.85;1" calcMode="linear"/>'
                 f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.8;.9" dur="6s" repeatCount="indefinite"/></circle>')
    parts.append(arrow(96, bx - 4))
    for i, (step, verb, repo, stack) in enumerate(STEPS):
        x = bx + i * (bw + gap)
        parts.append(f'<rect x="{x + .5}" y="{by + .5}" width="{bw - 1}" height="{bh - 1}" rx="12" fill="{t["soft"]}" stroke="{t["a1"]}" stroke-opacity=".45"/>'
                     f'<text x="{x + 16}" y="{by + 24}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{t["a2"]}">{step}</text>'
                     f'<text x="{x + 16}" y="{by + 46}" font-family="{FONT}" font-size="16" font-weight="700" fill="{t["fg"]}">{esc(verb)}</text>'
                     f'<text x="{x + 16}" y="{by + 66}" font-family="{MONO}" font-size="{12 if len(repo) < 28 else 10.5}" font-weight="700" fill="{t["a1"]}">{esc(repo)}</text>'
                     f'<text x="{x + 16}" y="{by + 83}" font-family="{FONT}" font-size="12" fill="{t["mut"]}">{esc(stack)}</text>')
        parts.append(arrow(x + bw + 4, x + bw + gap - 4) if i < 2 else arrow(x + bw + 4, end_x - 8))
    qy = by + bh + 22
    half = (3 * bw + 2 * gap - 16) / 2
    for i, (tag, repo, what) in enumerate(SUPPORT[1:]):
        x = bx + i * (half + 16)
        colour = t["work"]
        parts.append(f'<rect x="{x}" y="{qy}" width="{half}" height="34" rx="9" fill="{colour}" fill-opacity=".08" '
                     f'stroke="{colour}" stroke-opacity=".40" stroke-dasharray="4 3"/>'
                     f'<text x="{x + 14}" y="{qy + 22}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{colour}">{tag}</text>'
                     f'<text x="{x + 92}" y="{qy + 22}" font-family="{MONO}" font-size="12.5" font-weight="700" fill="{t["a1"]}">{repo}</text>'
                     f'<text x="{x + 92 + text_w(repo, 12.5) * 1.07 + 10:.0f}" y="{qy + 22}" font-family="{FONT}" font-size="12" fill="{t["mut"]}">{esc(what)}</text>')
    body = (f"<defs>{accent(t)}</defs>{STYLE}{heading(t, 'flow', 'One order, end to end', 'every box is a repository below')}"
            f"{card(t, 0, top, w, ch, 'c')}{''.join(parts)}")
    title = ("One order, end to end. " + " then ".join(f"{s}: {v}, {r} ({k})" for s, v, r, k in STEPS)
             + ". " + "; ".join(f"{tag}: {r}, {wh}" for tag, r, wh in SUPPORT) + ".")
    return svg(w, h, title, body)


# ---------------------------------------------------------------- featured project cards

PROJECTS = [
    {"repo": "order-integration-hub", "tag": "STEP 1", "title": "Route every order, lose none",
     "desc": ["REST intake → Kafka → Camel routes: idempotent consumer,",
              "enricher, content-based router, wire tap, dead-letter topic."],
     "stack": ["Java 21", "Spring Boot 4", "Camel 4", "Kafka"], "metric": "13 JUnit tests"},
    {"repo": "python-order-integration-platform", "tag": "STEP 2", "title": "Shop orders → warehouse requests",
     "desc": ["FastAPI intake, JSON → WMS mapping, idempotent Kafka",
              "consumer, retries, dead-letter queue, correlation IDs."],
     "stack": ["Python", "FastAPI", "Kafka", "SQLite"], "metric": "16 pytest tests"},
    {"repo": "mysql-snowflake-pipeline", "tag": "STEP 3", "title": "Order data → analytics",
     "desc": ["MySQL → Airbyte CDC → Snowflake → dbt staging and marts;",
              "the same dbt project runs end to end on DuckDB in CI."],
     "stack": ["Airbyte", "Snowflake", "dbt", "DuckDB"], "metric": "31 data checks"},
    {"repo": "camel-integration-patterns", "tag": "PATTERNS", "title": "Camel 4 EIP playbook",
     "desc": ["Small YAML-DSL routes run with Camel JBang and Kaoto, plus",
              "a webMethods → Camel concept map for platform migrations."],
     "stack": ["Camel JBang", "YAML DSL", "Kaoto", "webMethods"], "metric": "12-module path"},
    {"repo": "ai-code-review-agent", "tag": "QUALITY", "title": "A first reviewer on every PR",
     "desc": ["Typed Claude reviews checked against the diff and posted",
              "as inline comments, with prompt-injection safeguards."],
     "stack": ["Python", "Claude API", "Pydantic", "GitHub Actions"], "metric": "18 tests"},
    {"repo": "devops-cloud-labs", "tag": "DELIVERY", "title": "Build, ship and run it",
     "desc": ["Docker → Jenkins → 12-stage CI/CD pipeline with rollback,",
              "then a secured, monitored Azure VM, end to end."],
     "stack": ["Docker", "Jenkins", "Kubernetes", "Azure"], "metric": "5 labs"},
]

PCARD_W, PCARD_H = 492, 178


def project_card(t: dict, p: dict) -> str:
    w, h = PCARD_W, PCARD_H
    tag_colour = {"PATTERNS": t["a3"], "QUALITY": t["work"], "DELIVERY": t["work"]}.get(p["tag"], t["a2"])
    tag_w = text_w(p["tag"], 11) * 1.25 + 18
    name_size = 15.5 if len(p["repo"]) < 28 else 14
    parts = [card(t, 0, 0, w, h, "c"),
             f'<rect x="20" y="20" width="{tag_w:.1f}" height="22" rx="6" fill="{tag_colour}" fill-opacity=".12" stroke="{tag_colour}" stroke-opacity=".45"/>'
             f'<text x="{20 + tag_w / 2:.1f}" y="35" text-anchor="middle" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{tag_colour}">{p["tag"]}</text>'
             f'<text x="{20 + tag_w + 10:.1f}" y="36.5" font-family="{MONO}" font-size="{name_size}" font-weight="700" fill="{t["a1"]}">{esc(p["repo"])}</text>'
             f'<text x="{w - 20}" y="37" text-anchor="end" font-family="{FONT}" font-size="16" fill="{t["mut"]}">↗</text>'
             f'<text x="20" y="70" font-family="{FONT}" font-size="16.5" font-weight="700" fill="{t["fg"]}">{esc(p["title"])}</text>']
    for j, line in enumerate(p["desc"]):
        parts.append(f'<text x="20" y="{94 + j * 18}" font-family="{FONT}" font-size="13" fill="{t["mut"]}">{esc(line)}</text>')
    x = 20
    for label in p["stack"]:
        s, cw = chip(t, x, 134, label)
        parts.append(s)
        x += cw + 6
    m, mw = chip(t, 0, 134, p["metric"], "metric")
    parts.append(f'<g transform="translate({w - 20 - mw:.1f},0)">{m}</g>')
    title = f"{p['repo']} ({p['tag'].lower()}): {p['title']}. {' '.join(p['desc'])} Stack: {', '.join(p['stack'])}. {p['metric']}."
    return svg(w, h, title, f"<defs>{accent(t)}</defs>{STYLE}" + "".join(parts))


def section_heading(t: dict, icon: str, title: str, aside: str) -> str:
    return svg(1000, 34, title, heading(t, icon, title, aside))


# ---------------------------------------------------------------- knowledge & labs cards

LABS = [
    {"repo": "webmethods-handbook", "title": "webMethods handbook",
     "desc": ["Integration Server / MSR, API Gateway and", "Universal Messaging notes, deployment, tuning."]},
    {"repo": "snowmart-integration-pocs", "title": "SnowMart integration POCs",
     "desc": ["10 POCs on one retailer: REST, Playwright,", "Maestro, SQL, Kafka, AWS, Airbyte, Docker."]},
    {"repo": "data-analytics-labs", "title": "Data & analytics labs",
     "desc": ["Snowflake warehouse labs and a Power BI", "developer guide with 13 hands-on POCs."]},
]
KCARD_W, KCARD_H = 324, 118


def lab_card(t: dict, p: dict) -> str:
    w, h = KCARD_W, KCARD_H
    name_size = 12.5 if len(p["repo"]) > 22 else 13.5
    body = (card(t, 0, 0, w, h, "c", edge=False, rx=12)
            + icon_box(t, "book", 18, 18, 30, 15)
            + f'<text x="58" y="31" font-family="{FONT}" font-size="15" font-weight="700" fill="{t["fg"]}">{esc(p["title"])}</text>'
            + f'<text x="58" y="48" font-family="{MONO}" font-size="{name_size}" fill="{t["a1"]}">{esc(p["repo"])}</text>'
            + f'<text x="{w - 16}" y="31" text-anchor="end" font-family="{FONT}" font-size="15" fill="{t["mut"]}">↗</text>'
            + "".join(f'<text x="18" y="{78 + j * 18}" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(s)}</text>'
                      for j, s in enumerate(p["desc"])))
    return svg(w, h, f"{p['title']} ({p['repo']}): {' '.join(p['desc'])}", body)


# ---------------------------------------------------------------- tech stack

# (name, used at work). Grouped like the résumé's skills table.
STACK = [
    ("Integration", [("Apache Camel", 1), ("Kafka / Confluent", 1), ("webMethods IS / MSR", 1), ("IBM API Gateway", 1),
                     ("REST · SOAP · EDI", 1)]),
    ("Mapping & EIP", [("JSLT", 1), ("Velocity", 1), ("Kaoto", 1), ("Camel JBang", 1), ("OpenAPI", 1)]),
    ("Enterprise apps", [("JD Edwards", 1), ("Blue Yonder WMS", 1), ("RedPrairie WMS", 1)]),
    ("Languages", [("Python", 0), ("Java 21", 0), ("SQL", 0), ("Bash", 0), ("FastAPI", 0), ("Spring Boot", 0),
                   ("Pydantic", 0)]),
    ("Testing & ops", [("Partner / E2E testing", 1), ("Grafana", 1), ("GCP Log Explorer", 1), ("JUnit 5", 0),
                       ("pytest", 0), ("Playwright", 0)]),
    ("Cloud & DevOps", [("Docker", 1), ("Kubernetes (AKS)", 1), ("Azure", 1), ("Jenkins", 1), ("CI/CD", 1),
                        ("GitHub Actions", 0), ("AWS", 0)]),
    ("Data & AI", [("Snowflake", 0), ("dbt", 0), ("PostgreSQL", 0), ("MySQL", 0), ("Claude API", 0)]),
]


def tech(t: dict) -> str:
    w, top, pad, row_h, label_w = 1000, 46, 26, 42, 176
    ch = 50 + row_h * len(STACK) + 8
    h = top + ch + 1
    y0 = top + 50
    parts = [
        f'<g font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">'
        f'<circle cx="{w - 268}" cy="{top + 25}" r="4" fill="{t["work"]}"/><text x="{w - 258}" y="{top + 29.5}">used at work</text>'
        f'<circle cx="{w - 150}" cy="{top + 25}" r="4" fill="none" stroke="{t["mut"]}" stroke-width="1.3"/>'
        f'<text x="{w - 140}" y="{top + 29.5}">personal projects</text></g>'
    ]
    for r, (label, items) in enumerate(STACK):
        y = y0 + r * row_h
        if r:
            parts.append(f'<line x1="{pad}" y1="{y - 6}" x2="{w - pad}" y2="{y - 6}" stroke="{t["line"]}" stroke-dasharray="3 4"/>')
        parts.append(f'<text x="{pad}" y="{y + 19}" font-family="{FONT}" font-size="14" font-weight="700" fill="{t["fg"]}">{esc(label)}</text>')
        x = label_w
        for name, at_work in items:
            s, cw = chip(t, x, y + 1, name, "work" if at_work else "soft", 12.5)
            if x + cw > w - pad:
                raise SystemExit(f"tech row '{label}' is too wide; move '{name}' to another row")
            parts.append(s)
            x += cw + 7
    body = f"<defs>{accent(t)}</defs>{STYLE}{heading(t, 'stack', 'Tech stack')}{card(t, 0, top, w, ch, 'c')}{''.join(parts)}"
    title = "Tech stack. " + " ".join(f"{label}: {', '.join(n + (' (work)' if wk else '') for n, wk in items)}."
                                      for label, items in STACK)
    return svg(w, h, title, body)


# ---------------------------------------------------------------- GitHub at a glance (compact)

def languages(d: dict, top_n: int = 4) -> list[tuple[str, float, str]]:
    items = sorted(((k, v) for k, v in d["languages"].items() if k not in EXCLUDED_LANGUAGES), key=lambda kv: -kv[1][0])
    total = sum(v[0] for _, v in items) or 1
    rows = [(k, v[0] / total, v[1]) for k, v in items[:top_n]]
    rest = 1 - sum(r[1] for r in rows)
    if rest > 0.0005:
        rows.append(("Other", rest, "#8B949E"))
    return rows


def glance(t: dict, d: dict) -> str:
    w, top, ch = 1000, 46, 80
    h = top + ch + 1
    year = d.get("year", dt.date.today().year)
    commits = f"{d['commits_year']:,}"
    repos = d["repos"]
    rows = languages(d)
    bx, bw, by = 300, 674, top + 24
    x, segs = bx, []
    for _, share, colour in rows:
        segs.append(f'<rect x="{x:.1f}" y="{by}" width="{bw * share:.1f}" height="8" fill="{colour}"/>')
        x += bw * share
    lx, legend = bx, []
    for name, share, colour in rows:
        pct = f"{share * 100:.1f}%"
        legend.append(f'<circle cx="{lx + 4}" cy="{top + 55}" r="4" fill="{colour}"/>'
                      f'<text x="{lx + 13}" y="{top + 59.5}" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(name)} '
                      f'<tspan font-weight="700" fill="{t["fg"]}">{pct}</tspan></text>')
        lx += 13 + (len(name) + len(pct) + 1) * 7 + 18
    updated = dt.date.fromisoformat(d.get("updated", dt.date.today().isoformat())).strftime("%d %b %Y")
    body = f"""<defs>{accent(t)}<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4"/></clipPath></defs>{STYLE}
  {heading(t, 'glance', 'GitHub at a glance', f'{repos} public repositories · updated weekly · {updated}')}{card(t, 0, top, w, ch, 'c', edge=False)}
  <text x="26" y="{top + 50}" font-family="{FONT}" font-size="28" font-weight="800" letter-spacing="-.5" fill="{t["fg"]}">{commits}</text>
  <text x="{34 + len(commits) * 16}" y="{top + 49}" font-family="{FONT}" font-size="13" fill="{t["mut"]}">commits in {year}</text>
  <line x1="276" y1="{top + 18}" x2="276" y2="{top + ch - 18}" stroke="{t["line"]}"/>
  <rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4" fill="{t["soft"]}"/>
  <g clip-path="url(#bar)">{''.join(segs)}</g>
  {''.join(legend)}"""
    return svg(w, h, f"GitHub at a glance: {commits} commits in {year} across {repos} public repositories; languages " +
               ", ".join(f"{n} {s * 100:.1f}%" for n, s, _ in rows), body)


# ---------------------------------------------------------------- certifications

CERTS = [("AWS", "a1", ["Certified Cloud Practitioner"]),
         ("CONFLUENT", "a2", ["Fundamentals for Apache Kafka"]),
         ("IBM", "a3", ["webMethods Integration, B2B SaaS", "& API Gateway · basic courses"])]


def certs(t: dict) -> str:
    w, top, ch, gap = 1000, 46, 88, 12
    cw = (w - 2 * gap) / 3
    h = top + ch + 1
    parts = []
    for i, (issuer, key, lines) in enumerate(CERTS):
        x = i * (cw + gap)
        ty = top + (58 if len(lines) == 1 else 50)
        text = "".join(f'<text x="{x + 24:.1f}" y="{ty + j * 20}" font-family="{FONT}" font-size="15" font-weight="700" '
                       f'fill="{t["fg"]}">{esc(s)}</text>' for j, s in enumerate(lines))
        parts.append(f'{card(t, x, top, cw, ch, f"c{i}", edge=False, rx=12)}'
                     f'<rect clip-path="url(#c{i})" x="{x:.1f}" y="{top}" width="3.5" height="{ch}" fill="{t[key]}"/>'
                     f'<text x="{x + 24:.1f}" y="{top + 30}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.5" '
                     f'fill="{t["a2"]}">{issuer}</text>{text}')
    body = f"<defs>{accent(t)}</defs>{STYLE}{heading(t, 'cert', 'Certifications')}{''.join(parts)}"
    return svg(w, h, "Certifications: AWS Certified Cloud Practitioner; Confluent Fundamentals for Apache Kafka; "
                     "IBM webMethods Integration, B2B SaaS and API Gateway (basic courses)", body)


# ---------------------------------------------------------------- call to action

def cta(t: dict) -> str:
    w, h = 1000, 118
    body = f"""<defs>{accent(t)}
    <linearGradient id="tint" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["a1"]}" stop-opacity=".10"/>
      <stop offset="1" stop-color="{t["a3"]}" stop-opacity=".08"/></linearGradient>
    <linearGradient id="btn" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6366F1"/><stop offset="1" stop-color="#3B82F6"/></linearGradient></defs>
  <style>.nudge {{ animation: nudge 1.6s ease-in-out infinite; }} @keyframes nudge {{ 50% {{ transform: translateX(4px); }} }} {REDUCED}</style>
  {card(t, 0, 0, w, h, 'c')}
  <rect clip-path="url(#c)" width="{w}" height="{h}" fill="url(#tint)"/>
  <text x="30" y="54" font-family="{FONT}" font-size="27" font-weight="800" letter-spacing="-.5" fill="{t["fg"]}">Let’s build integrations that never lose data.</text>
  <text x="31" y="83" font-family="{FONT}" font-size="15" fill="{t["mut"]}">Open to Integration, Backend and Cloud engineering roles.</text>
  <rect x="{w - 276}" y="37" width="246" height="44" rx="10" fill="url(#btn)"/>
  <text x="{w - 254}" y="64" font-family="{FONT}" font-size="15" font-weight="700" fill="#ffffff">Message me on LinkedIn</text>
  <text class="nudge" x="{w - 62}" y="64" font-family="{FONT}" font-size="16" font-weight="700" fill="#ffffff">→</text>"""
    return svg(w, h, "Let's build integrations that never lose data. Open to Integration, Backend and Cloud engineering "
                     "roles. Message me on LinkedIn.", body)


# ---------------------------------------------------------------- main

def write(rel: str, content: str) -> None:
    path = ASSETS / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    if "--static-only" in sys.argv:
        if not CACHE.exists():
            sys.exit("no stats cache: run once with GH_TOKEN set")
        d = json.loads(CACHE.read_text(encoding="utf-8"))
    else:
        d = collect()
    write("hero.svg", hero())
    write("linkedin.svg", linkedin_tile())
    for key, t in THEMES.items():
        if EMAIL:
            write(f"{key}/email.svg", email_tile(t, EMAIL))
        write(f"{key}/work.svg", work(t))
        write(f"{key}/map.svg", system_map(t))
        write(f"{key}/h-projects.svg", section_heading(t, "repo", "Featured projects", "click a card to open the repository"))
        write(f"{key}/h-labs.svg", section_heading(t, "book", "Knowledge & labs", "notes and guided labs behind the projects"))
        for p in PROJECTS:
            write(f"{key}/p-{p['repo']}.svg", project_card(t, p))
        for p in LABS:
            write(f"{key}/k-{p['repo']}.svg", lab_card(t, p))
        write(f"{key}/tech.svg", tech(t))
        write(f"{key}/glance.svg", glance(t, d))
        write(f"{key}/certs.svg", certs(t))
        write(f"{key}/cta.svg", cta(t))
    if EMAIL:
        update_contact(EMAIL)
    else:
        print("PROFILE_EMAIL not set: email tile and README contact block left unchanged")
    print(f"repos={d['repos']} commits={d['commits']} commits_year={d['commits_year']} languages={len(d['languages'])}")


if __name__ == "__main__":
    main()
