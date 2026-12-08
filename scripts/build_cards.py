"""Build the SVG sections of the profile README (Aurora design), in a light and a dark variant.

The README shows each section through <picture> with a prefers-color-scheme source, so the
cards follow the visitor's GitHub theme:

    assets/hero.svg                 banner, "open to work" badge, typing line (theme-neutral)
    assets/linkedin.svg             LinkedIn link tile (theme-neutral)
    assets/{light,dark}/email.svg   email link tile
    assets/{light,dark}/proof.svg   proof in numbers
    assets/{light,dark}/projects-heading.svg, row-<name>.svg, opt-*.svg, goal-<name>.svg
                                    featured projects: name rows that open a Codebase /
                                    Architecture / Main goal panel (README block between
                                    <!-- projects:start --> and <!-- projects:end -->)
    assets/{light,dark}/tech.svg    tech stack (work vs personal)
    assets/{light,dark}/exploring.svg, glance.svg, certs.svg, cta.svg

The "GitHub at a glance" strip reads totals from the GitHub GraphQL API (private repositories
included when the token can see them). Only totals are published.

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

# Generated output (test reports, rendered notebooks) skews the language mix.
EXCLUDED_LANGUAGES = {"HTML", "Jupyter Notebook"}

FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "'Cascadia Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

LINKEDIN = "https://www.linkedin.com/in/sunil-kumar-thadapaneni-9b8655337/"
EMAIL = "thadapanenisunil502@gmail.com"   # the public email already shown on the GitHub profile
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
    year_start = f"{dt.date.today().year}-01-01T00:00:00Z"
    data = graphql(
        """
        query($since: GitTimestamp!) {
          viewer {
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
            entry = langs.setdefault(edge["node"]["name"], [0, edge["node"]["color"] or "#94A3B8"])
            entry[0] += edge["size"]
        target = (repo["defaultBranchRef"] or {}).get("target") or {}
        commits += target.get("all", {}).get("totalCount", 0)
        commits_year += target.get("year", {}).get("totalCount", 0)
    result = {"repos": repos["totalCount"], "commits": commits, "commits_year": commits_year,
              "languages": langs, "updated": dt.date.today().isoformat()}
    CACHE.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


# ---------------------------------------------------------------- shared pieces

def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def svg(w: float, h: float, title: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>{body}\n</svg>\n')


REDUCED = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
# Content is drawn static: a viewer that does not play SVG animation (or pauses it off-screen)
# must still show every number and chip. Only decorative parts move.
RISE = f"<style>{REDUCED}</style>"


def accent(t: dict) -> str:
    """Animated indigo → cyan → pink gradient for the top edge of cards."""
    return (f'<linearGradient id="acc" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="500" y2="0" spreadMethod="reflect">'
            f'<stop offset="0" stop-color="{t["a1"]}"/><stop offset=".5" stop-color="{t["a2"]}"/>'
            f'<stop offset="1" stop-color="{t["a3"]}"/>'
            f'<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="1000 0" dur="8s" '
            f'repeatCount="indefinite"/></linearGradient>'
            f'<linearGradient id="num" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["a1"]}"/>'
            f'<stop offset="1" stop-color="{t["a2"]}"/></linearGradient>')


ICONS = {
    "proof": '<path d="M3 20h18M7 16v-5M12 16V6M17 16v-8"/>',
    "repo": '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11"/>',
    "stack": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "explore": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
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
        out += f'<rect clip-path="url(#{cid})" x="{x}" y="{y}" width="{w}" height="2.5" fill="url(#acc)"/>'
    return out


# ---------------------------------------------------------------- hero (theme-neutral)

def _edge(amp: float, phase: float, base: float, w: int, length: float = 520) -> str:
    return " ".join(f"L{x},{base + amp * math.sin(2 * math.pi * x / length + phase):.1f}" for x in range(w, -1, -10))


TAGLINE = "Integrations that never lose data."


def hero() -> str:
    w, bh, h = 1000, 176, 246
    banner_a = f"M0,0 H{w} " + _edge(7, 0, bh - 16, w) + " Z"
    banner_b = f"M0,0 H{w} " + _edge(7, math.pi, bh - 16, w) + " Z"
    veil = lambda ph: f"M{w},{bh} L0,{bh} " + " ".join(  # noqa: E731
        f"L{x},{bh - 34 + 8 * math.sin(2 * math.pi * x / 430 + ph):.1f}" for x in range(0, w + 1, 10)) + " Z"
    veil_a, veil_b = veil(1.2), veil(1.2 + math.pi)
    size, n = 24, len(TAGLINE)
    tw = n * size * 0.6
    x0, base = (w - tw) / 2, 226
    spline = 'calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"'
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
  <g class="rise" style="animation-delay:.3s">
    <rect x="{w - 178}" y="18" width="158" height="32" rx="16" fill="#ffffff" fill-opacity=".18" stroke="#ffffff" stroke-opacity=".4"/>
    <circle class="ping" cx="{w - 156}" cy="34" r="4" fill="#4ADE80"/>
    <circle cx="{w - 156}" cy="34" r="4.5" fill="#4ADE80"/>
    <text x="{w - 142}" y="39" font-family="{FONT}" font-size="14" font-weight="600" fill="#ffffff">Open to work</text>
  </g>
  <text class="rise" x="{w / 2}" y="86" text-anchor="middle" font-family="{FONT}" font-size="46" font-weight="800"
        fill="#ffffff" letter-spacing="-1">Sunil Kumar Thadapaneni</text>
  <text class="rise" style="animation-delay:.15s" x="{w / 2}" y="124" text-anchor="middle" font-family="{FONT}"
        font-size="19" font-weight="600" fill="#ffffff" fill-opacity=".95">Software Engineer · Integration, Backend &amp; Data</text>
  <text clip-path="url(#ty)" x="{x0:.1f}" y="{base}" font-family="{MONO}" font-size="{size}" textLength="{tw:.1f}"
        lengthAdjust="spacingAndGlyphs" fill="#6366F1">{esc(TAGLINE)}</text>
  <g class="cur"><rect class="blink" x="{x0 + 1:.1f}" y="{base - size * .85:.1f}" width="2.5" height="{size * 1.1:.1f}" fill="#6366F1"/></g>"""
    return svg(w, h, f"Sunil Kumar Thadapaneni, Software Engineer: integration, backend and data. Open to work. {TAGLINE}", body)


# ---------------------------------------------------------------- link tiles

TILE_W, TILE_H = 300, 64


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


def email_tile(t: dict) -> str:
    w, h = TILE_W, TILE_H
    body = f"""
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>
  {icon_box(t, "mail", 14, 14, 36, 17)}
  <text x="64" y="29" font-family="{FONT}" font-size="15.5" font-weight="700" fill="{t["fg"]}">Email</text>
  <text x="64" y="48" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{EMAIL}</text>
  <text x="{w - 18}" y="38" text-anchor="end" font-family="{FONT}" font-size="16" fill="{t["mut"]}">↗</text>"""
    return svg(w, h, f"Email {EMAIL}", body)


# ---------------------------------------------------------------- proof in numbers

PROOF = [("15", "+", "interfaces migrated", ["webMethods → Camel,", "in production"]),
         ("180", "+", "automated tests", ["pytest, Playwright,", "Maestro, JUnit"]),
         ("31", "", "data-quality checks", ["dbt tests on every build"]),
         ("10", "", "integration POCs", ["REST, Kafka, AWS, Docker"])]


def proof(t: dict) -> str:
    w, top, ch = 1000, 46, 150
    h = top + ch + 1
    cols = []
    for i, (num, plus, label, lines) in enumerate(PROOF):
        x = i * w / 4 + 26
        sub = "".join(f'<text x="{x}" y="{top + 118 + j * 17}" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(s)}</text>'
                      for j, s in enumerate(lines))
        cols.append(f'<g class="rise" style="animation-delay:{.1 + i * .1:.1f}s">'
                    f'<text x="{x}" y="{top + 64}" font-family="{FONT}" font-size="42" font-weight="800" letter-spacing="-1" '
                    f'fill="url(#num)">{num}{plus}</text>'
                    f'<text x="{x}" y="{top + 96}" font-family="{FONT}" font-size="15" font-weight="700" fill="{t["fg"]}">{esc(label)}</text>'
                    f'{sub}</g>')
        if i:
            cols.append(f'<line x1="{i * w / 4}" y1="{top + 1}" x2="{i * w / 4}" y2="{top + ch - 1}" stroke="{t["line"]}"/>')
    body = f"<defs>{accent(t)}</defs>{RISE}{heading(t, 'proof', 'Proof in numbers')}{card(t, 0, top, w, ch, 'c')}{''.join(cols)}"
    return svg(w, h, "Proof in numbers: " + "; ".join(f"{n}{p} {l} ({' '.join(s)})" for n, p, l, s in PROOF), body)


# ---------------------------------------------------------------- featured projects (expandable panels)

GH = "https://github.com/Sunil994923/"
EP = GH + "engineering-portfolio/"

# Each project: name, codebase link, architecture link, three-line business goal.
# Links point at real folders and the architecture section of each project's own README.
PROJECTS = [
    {"name": "order-integration-hub",
     "code": EP + "tree/main/projects/order-integration-hub",
     "arch": EP + "blob/main/projects/order-integration-hub/README.md#architecture",
     "goal": ["Routes every customer order to the right fulfilment channel.",
              "Guarantees no order is lost or processed twice, even on failure.",
              "Flags high-value orders for review without slowing the main flow."]},
    {"name": "python-order-integration-platform",
     "code": EP + "tree/main/projects/python-order-integration-platform",
     "arch": EP + "blob/main/projects/python-order-integration-platform/README.md#architecture-and-end-to-end-workflow",
     "goal": ["Converts web-shop orders into warehouse-ready requests.",
              "Processes them in the background and tracks each order's status.",
              "Retries temporary failures and parks the rest for follow-up."]},
    {"name": "ai-code-review-agent",
     "code": EP + "tree/main/projects/ai-code-review-agent",
     "arch": EP + "blob/main/projects/ai-code-review-agent/README.md#architecture",
     "goal": ["Gives every pull request a fast, consistent first review.",
              "Comments only on the lines that changed, so feedback is actionable.",
              "Frees reviewers to focus on design and business logic."]},
    {"name": "mysql-snowflake-pipeline",
     "code": GH + "snowflake-data-engineering/tree/main/mysql-snowflake-pipeline",
     "arch": GH + "snowflake-data-engineering/blob/main/mysql-snowflake-pipeline/README.md#architecture",
     "goal": ["Keeps an up-to-date copy of shop data in Snowflake for analytics.",
              "Shapes it into ready-to-use orders, customer and revenue tables.",
              "31 automated checks stop bad data before it reaches reports."]},
    {"name": "integration-backend-pocs",
     "code": EP + "tree/main/projects/integration-backend-pocs",
     "arch": EP + "blob/main/projects/integration-backend-pocs/README.md#how-the-pocs-fit-together",
     "goal": ["Ten runnable projects built around one fictional retailer.",
              "Covers APIs, test automation, Kafka, AWS and data sync.",
              "Shows how each building block answers a real business need."]},
    {"name": "integration-knowledge-base",
     "code": GH + "integration-knowledge-base",
     "arch": GH + "integration-knowledge-base/blob/main/camel/12-webmethods-migration/README.md",
     "goal": ["A practical, employer-neutral guide to Apache Camel and webMethods.",
              "Runnable examples for REST, Kafka, databases and error handling.",
              "Maps webMethods concepts to Camel to support platform migrations."]},
    {"name": "devops-cloud-labs",
     "code": GH + "devops-cloud-labs",
     "arch": GH + "devops-cloud-labs/blob/main/devops-learning-series/04-cicd-poc/docs/01-architecture.md",
     "goal": ["Takes an application from a container to automated delivery.",
              "Docker, Jenkins and a 12-stage CI/CD pipeline with rollback.",
              "Applies the same skills to a secured, monitored Azure VM."]},
    {"name": "startup-saas",
     "code": EP + "tree/main/system-designs/startup-saas",
     "arch": EP + "blob/main/system-designs/startup-saas/README.md#architecture-at-a-glance",
     "goal": ["Five start-up products designed end to end, ready to build.",
              "Billing, AI document search, e-commerce, support and analytics.",
              "Each has its architecture, security design and a setup guide."]},
]

ROW_W, ROW_H, OPT_W, OPT_H = 960, 44, 560, 56
MARKER = 17   # GitHub draws a disclosure marker before <summary>; link tiles get the same inset so all three options align
CHEVRON = '<path d="m6 9 6 6 6-6"/>'


def projects_heading(t: dict) -> str:
    return svg(1000, 34, "Featured projects", heading(t, "repo", "Featured projects", "select a project to explore"))


def project_row(t: dict, name: str) -> str:
    """Collapsed state: the project name only, with an expand hint."""
    w, h = ROW_W, ROW_H
    body = f"""
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>
  {icon_box(t, "repo", 9, 8, 28, 14)}
  <text x="50" y="27.5" font-family="{MONO}" font-size="15.5" font-weight="700" fill="{t["a1"]}">{esc(name)}</text>
  <text x="{w - 46}" y="27" text-anchor="end" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">Codebase · Architecture · Main goal</text>
  <g transform="translate({w - 36},11) scale(.9167)" fill="none" stroke="{t["mut"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{CHEVRON}</g>"""
    return svg(w, h, f"{name}: select to see Codebase, Architecture and Main goal", body)


OPTIONS = {
    "codebase": ('<path d="m8 7-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/>', "Codebase", "Browse the source on GitHub", "↗"),
    "architecture": ('<rect x="3" y="3" width="6" height="6" rx="1"/><rect x="15" y="15" width="6" height="6" rx="1"/>'
                     '<path d="M9 6h4a2 2 0 0 1 2 2v7"/>', "Architecture", "Diagram and design notes", "↗"),
    "goal": ('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
             "Main goal", "What it solves, in three lines", "⌄"),
}


ICONS.update({f"opt-{k}": v[0] for k, v in OPTIONS.items()})


def option_tile(t: dict, key: str) -> str:
    path, title, sub, mark = OPTIONS[key]
    inset = 0 if key == "goal" else MARKER
    w, h = OPT_W, OPT_H
    body = f"""<g transform="translate({inset},0)">
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="11" fill="{t["soft"]}" stroke="{t["line"]}" stroke-width="1.5"/>
  {icon_box(t, "opt-" + key, 12, 11, 34, 16)}
  <text x="60" y="26" font-family="{FONT}" font-size="15" font-weight="700" fill="{t["fg"]}">{title}</text>
  <text x="60" y="44" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{sub}</text>
  <text x="{w - 20}" y="{36 if mark == '↗' else 33}" text-anchor="end" font-family="{FONT}" font-size="{16 if mark == '↗' else 20}" fill="{t["a1"]}">{mark}</text></g>"""
    return svg(w + inset, h, f"{title}: {sub}", body)


def goal_card(t: dict, lines: list[str]) -> str:
    w, h = OPT_W, 30 + 24 * len(lines) + 12
    inset = MARKER
    rows = "".join(
        f'<circle cx="26" cy="{34 + i * 24}" r="3.5" fill="{t[("a1", "a2", "a3")[i % 3]]}"/>'
        f'<text x="40" y="{39 + i * 24}" font-family="{FONT}" font-size="14" fill="{t["fg"]}">{esc(s)}</text>'
        for i, s in enumerate(lines))
    body = f"""
  <g transform="translate({inset},0)">
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="11" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>
  <rect x="0" y="10" width="3.5" height="{h - 20}" rx="1.75" fill="{t["a1"]}"/>
  {rows}</g>"""
    return svg(w + inset, h, " ".join(lines), body)


def _picture(name: str, alt: str, attrs: str) -> str:
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/dark/{name}.svg" />'
            f'<img src="assets/light/{name}.svg" alt="{esc(alt)}" {attrs} /></picture>')


def projects_markdown() -> str:
    """The README block for the projects: collapsed rows that open a three-option panel."""
    out = [_picture("projects-heading", "Featured projects", 'width="100%"'), ""]
    for p in PROJECTS:
        n = p["name"]
        out += [
            "<details>",
            f'<summary>{_picture("row-" + n, n, f"width=\"{ROW_W * 100 // 1000 - 3}%\"")}</summary>',
            "<blockquote>",
            f'<a href="{p["code"]}">{_picture("opt-codebase", f"Codebase: {n} on GitHub", f'width="{OPT_W + MARKER}"')}</a><br />',
            f'<a href="{p["arch"]}">{_picture("opt-architecture", f"Architecture of {n}", f'width="{OPT_W + MARKER}"')}</a>',
            "<details>",
            f'<summary>{_picture("opt-goal", f"Main goal of {n}", "width=\"" + str(OPT_W) + "\"")}</summary>',
            _picture("goal-" + n, " ".join(p["goal"]), f'width="{OPT_W + MARKER}"'),
            "</details>",
            "</blockquote>",
            "</details>",
        ]
    return "\n".join(out)


def update_readme() -> None:
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- projects:start -->", "<!-- projects:end -->"
    if start not in text:
        print("README has no projects markers; block not written")
        return
    head, rest = text.split(start, 1)
    tail = rest.split(end, 1)[1]
    readme.write_text(f"{head}{start}\n{projects_markdown()}\n{end}{tail}", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- tech stack

# (name, used at work). Work flags follow personal-vault/resume/master/skills-inventory.md.
STACK = [
    ("Integration", [("Apache Camel", 1), ("Apache Kafka", 1), ("webMethods", 1), ("IBM API Gateway", 1), ("REST APIs", 1)]),
    ("Backend & Web", [("Python", 0), ("FastAPI", 0), ("Java", 0), ("Spring Boot", 0), ("TypeScript", 0), ("React", 0), ("PostgreSQL", 0)]),
    ("Testing", [("JUnit 5", 0), ("pytest", 0), ("Playwright", 0), ("Maestro", 0), ("Hypothesis", 0)]),
    ("Data", [("Snowflake", 0), ("dbt", 0), ("Airbyte", 0), ("MySQL", 0), ("SQL", 0)]),
    ("DevOps", [("Docker", 1), ("Kubernetes", 1), ("Jenkins", 1), ("Grafana", 1), ("GitHub Actions", 0), ("Terraform", 0)]),
    ("Cloud & AI", [("Azure", 1), ("AWS", 0), ("Claude API", 0)]),
]


def tech(t: dict) -> str:
    w, top, pad, row_h, chip_h = 1000, 46, 26, 44, 30
    ch = 58 + row_h * len(STACK) + 6
    h = top + ch + 1
    y0 = top + 56
    parts = [
        f'<g font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">'
        f'<circle cx="{w - 268}" cy="{top + 27}" r="4" fill="{t["work"]}"/><text x="{w - 258}" y="{top + 31.5}">used at work</text>'
        f'<circle cx="{w - 150}" cy="{top + 27}" r="4" fill="none" stroke="{t["mut"]}" stroke-width="1.3"/>'
        f'<text x="{w - 140}" y="{top + 31.5}">personal projects</text></g>'
    ]
    k = 0
    for r, (label, items) in enumerate(STACK):
        y = y0 + r * row_h
        if r:
            parts.append(f'<line x1="{pad}" y1="{y - 7}" x2="{w - pad}" y2="{y - 7}" stroke="{t["line"]}" stroke-dasharray="3 4"/>')
        parts.append(f'<text x="{pad}" y="{y + 20}" font-family="{FONT}" font-size="14" font-weight="700" fill="{t["fg"]}">{esc(label)}</text>')
        x = 170
        for name, work in items:
            cw = 24 + len(name) * 7.2 + (12 if work else 0)
            fill = (f'fill="{t["work"]}" fill-opacity=".10" stroke="{t["work"]}" stroke-opacity=".45"' if work
                    else f'fill="{t["soft"]}" stroke="{t["line"]}"')
            dot = f'<circle cx="{x + 13}" cy="{y + chip_h / 2}" r="3.2" fill="{t["work"]}"/>' if work else ""
            parts.append(f'<g class="rise" style="animation-delay:{.1 + k * .025:.3f}s">'
                         f'<rect x="{x + .5}" y="{y + .5}" width="{cw - 1:.1f}" height="{chip_h - 1}" rx="8" {fill}/>{dot}'
                         f'<text x="{x + (24 if work else 12)}" y="{y + 19.5}" font-family="{FONT}" font-size="13" '
                         f'fill="{t["fg"]}">{esc(name)}</text></g>')
            x += cw + 8
            k += 1
    body = f"<defs>{accent(t)}</defs>{RISE}{heading(t, 'stack', 'Tech stack')}{card(t, 0, top, w, ch, 'c')}{''.join(parts)}"
    title = "Tech stack. " + " ".join(f"{label}: {', '.join(n + (' (work)' if wk else '') for n, wk in items)}."
                                      for label, items in STACK)
    return svg(w, h, title, body)


# ---------------------------------------------------------------- exploring

EXPLORING = [("Advanced Apache Camel", "EIPs, error handling", "deepening", "a1"),
             ("Event-driven Kafka", "retries, dead letters", "building", "a2"),
             ("Data pipelines", "Airbyte, dbt, Snowflake", "building", "a2"),
             ("AI agents", "Claude API, MCP, RAG", "learning", "a3"),
             ("Full-stack apps", "React, Next.js, TypeScript", "learning", "a3")]


def exploring(t: dict) -> str:
    w, top, ch = 1000, 46, 150
    h = top + ch + 1
    ly = top + 36
    stops = []
    for i, (title, desc, status, key) in enumerate(EXPLORING):
        cx, c = 100 + i * 200, t[key]
        pw = len(status) * 7 + 20
        stops.append(
            f'<g class="rise" style="animation-delay:{.1 + i * .1:.1f}s">'
            f'<circle cx="{cx}" cy="{ly}" r="10" fill="{t["bg"]}" stroke="{c}" stroke-width="2"/><circle cx="{cx}" cy="{ly}" r="4" fill="{c}"/>'
            f'<text x="{cx}" y="{ly + 36}" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="700" fill="{t["fg"]}">{esc(title)}</text>'
            f'<text x="{cx}" y="{ly + 56}" text-anchor="middle" font-family="{FONT}" font-size="12.5" fill="{t["mut"]}">{esc(desc)}</text>'
            f'<rect x="{cx - pw / 2}" y="{ly + 68}" width="{pw}" height="20" rx="10" fill="none" stroke="{c}"/>'
            f'<text x="{cx}" y="{ly + 82}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{c}">{status}</text></g>')
    road = (f'<linearGradient id="road" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["a1"]}"/>'
            f'<stop offset=".5" stop-color="{t["a2"]}"/><stop offset="1" stop-color="{t["a3"]}"/></linearGradient>')
    body = (f"<defs>{accent(t)}{road}</defs>{RISE}{heading(t, 'explore', 'What I’m exploring')}{card(t, 0, top, w, ch, 'c', edge=False)}"
            f'<rect x="100" y="{ly - 1}" width="800" height="2" fill="url(#road)" opacity=".4"/>{"".join(stops)}')
    return svg(w, h, "What I'm exploring: " + "; ".join(f"{a} ({b}), {s}" for a, b, s, _ in EXPLORING), body)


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
    year = dt.date.today().year
    commits = f"{d['commits_year']:,}"
    rows = languages(d)
    bx, bw, by = 274, 700, top + 24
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
    updated = dt.date.fromisoformat(d.get("updated", dt.date.today().isoformat())).strftime("%b %Y")
    body = f"""<defs>{accent(t)}<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4"/></clipPath></defs>{RISE}
  {heading(t, 'glance', 'GitHub at a glance', f'all repos, private included · {updated}')}{card(t, 0, top, w, ch, 'c', edge=False)}
  <text x="26" y="{top + 50}" font-family="{FONT}" font-size="28" font-weight="800" letter-spacing="-.5" fill="{t["fg"]}">{commits}</text>
  <text x="{34 + len(commits) * 16}" y="{top + 49}" font-family="{FONT}" font-size="13" fill="{t["mut"]}">commits in {year}</text>
  <line x1="250" y1="{top + 18}" x2="250" y2="{top + ch - 18}" stroke="{t["line"]}"/>
  <rect x="{bx}" y="{by}" width="{bw}" height="8" rx="4" fill="{t["soft"]}"/>
  <g clip-path="url(#bar)">{''.join(segs)}</g>
  {''.join(legend)}"""
    return svg(w, h, f"GitHub at a glance: {commits} commits in {year}; languages " +
               ", ".join(f"{n} {s * 100:.1f}%" for n, s, _ in rows), body)


# ---------------------------------------------------------------- certifications

CERTS = [("AWS", "a1", ["Certified Cloud Practitioner"]),
         ("CONFLUENT", "a2", ["Fundamentals for Apache Kafka"]),
         ("IBM", "a3", ["webMethods Integration, B2B &", "API Gateway · basic courses"])]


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
        parts.append(f'<g class="rise" style="animation-delay:{.1 + i * .1:.1f}s">{card(t, x, top, cw, ch, f"c{i}", edge=False, rx=12)}'
                     f'<rect clip-path="url(#c{i})" x="{x:.1f}" y="{top}" width="3.5" height="{ch}" fill="{t[key]}"/>'
                     f'<text x="{x + 24:.1f}" y="{top + 30}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="1.5" '
                     f'fill="{t["a2"]}">{issuer}</text>{text}</g>')
    body = f"<defs>{accent(t)}</defs>{RISE}{heading(t, 'cert', 'Certifications')}{''.join(parts)}"
    return svg(w, h, "Certifications: AWS Certified Cloud Practitioner; Confluent Fundamentals for Apache Kafka; "
                     "IBM webMethods Integration, B2B and API Gateway (basic courses)", body)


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
  <text x="30" y="54" font-family="{FONT}" font-size="27" font-weight="800" letter-spacing="-.5" fill="{t["fg"]}">Let’s build something reliable.</text>
  <text x="31" y="83" font-family="{FONT}" font-size="15" fill="{t["mut"]}">Open to Backend, Integration, Test Automation and Cloud roles.</text>
  <rect x="{w - 276}" y="37" width="246" height="44" rx="10" fill="url(#btn)"/>
  <text x="{w - 254}" y="64" font-family="{FONT}" font-size="15" font-weight="700" fill="#ffffff">Message me on LinkedIn</text>
  <text class="nudge" x="{w - 62}" y="64" font-family="{FONT}" font-size="16" font-weight="700" fill="#ffffff">→</text>"""
    return svg(w, h, "Let's build something reliable. Open to Backend, Integration, Test Automation and Cloud roles. "
                     "Message me on LinkedIn.", body)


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
        write(f"{key}/email.svg", email_tile(t))
        write(f"{key}/proof.svg", proof(t))
        write(f"{key}/projects-heading.svg", projects_heading(t))
        for opt in OPTIONS:
            write(f"{key}/opt-{opt}.svg", option_tile(t, opt))
        for p in PROJECTS:
            write(f"{key}/row-{p['name']}.svg", project_row(t, p["name"]))
            write(f"{key}/goal-{p['name']}.svg", goal_card(t, p["goal"]))
        write(f"{key}/tech.svg", tech(t))
        write(f"{key}/exploring.svg", exploring(t))
        write(f"{key}/glance.svg", glance(t, d))
        write(f"{key}/certs.svg", certs(t))
        write(f"{key}/cta.svg", cta(t))
    update_readme()
    print(f"repos={d['repos']} commits={d['commits']} commits_year={d['commits_year']} "
          f"languages={len(d['languages'])}")


if __name__ == "__main__":
    main()
