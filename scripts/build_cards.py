"""Build the animated, glass-style SVG cards used by the profile README.

Reads aggregate numbers from the GitHub GraphQL API (private repositories
included, when the token can see them) and writes:

    assets/hero.svg        header card
    assets/stats.svg       commits / repositories / languages
    assets/languages.svg   language breakdown

Only totals are published: no repository names, paths or descriptions.

Usage:  GH_TOKEN=<token> python scripts/build_cards.py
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


# ---------------------------------------------------------------- hero

def hero() -> str:
    uid, w, h = "hero", 1000, 290
    chips = ["Apache Camel", "Kafka", "webMethods", "Python", "Snowflake", "AWS"]
    x, chip_svg = 56, []
    for i, label in enumerate(chips):
        cw = 30 + len(label) * 7.4
        chip_svg.append(
            f'<g class="rise" style="animation-delay:{0.9 + i * 0.08:.2f}s">'
            f'<rect x="{x}" y="196" width="{cw:.0f}" height="30" rx="15" fill="#fff" fill-opacity=".08" '
            f'stroke="#fff" stroke-opacity=".18"/>'
            f'<text x="{x + cw / 2:.0f}" y="216" text-anchor="middle" font-family="{FONT}" font-size="13" '
            f'fill="#E2E8F0">{esc(label)}</text></g>'
        )
        x += cw + 10

    # integration flow on the right: REST -> Kafka -> Camel -> Snowflake
    nodes = [("REST", 690, 70), ("Kafka", 880, 110), ("Camel", 700, 190), ("Snowflake", 885, 235)]
    links = [(0, 1), (1, 2), (2, 3)]
    paths = []
    for n, (a, b) in enumerate(links):
        (_, x1, y1), (_, x2, y2) = nodes[a], nodes[b]
        d = f"M{x1},{y1} C{(x1 + x2) / 2},{y1} {(x1 + x2) / 2},{y2} {x2},{y2}"
        paths.append(
            f'<path d="{d}" fill="none" stroke="#67E8F9" stroke-opacity=".25" stroke-width="2"/>'
            f'<path class="flow" d="{d}" fill="none" stroke="url(#{uid}-text)" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-dasharray="6 14" style="animation-delay:{-n * 0.6}s"/>'
            f'<circle r="4" fill="#F0ABFC"><animateMotion dur="3.2s" begin="-{n * 0.8}s" '
            f'repeatCount="indefinite" path="{d}"/></circle>'
        )
    node_svg = []
    for i, (label, nx, ny) in enumerate(nodes):
        nw = 26 + len(label) * 8
        node_svg.append(
            f'<g class="rise" style="animation-delay:{0.4 + i * 0.15:.2f}s">'
            f'<circle class="pulse" cx="{nx}" cy="{ny}" r="18" fill="none" stroke="#67E8F9" stroke-opacity=".5" '
            f'style="animation-delay:{-i * 0.7:.1f}s"/>'
            f'<rect x="{nx - nw / 2:.0f}" y="{ny - 15}" width="{nw:.0f}" height="30" rx="10" fill="#0F172A" '
            f'fill-opacity=".75" stroke="url(#{uid}-edge)"/>'
            f'<text x="{nx}" y="{ny + 5}" text-anchor="middle" font-family="{MONO}" font-size="13" '
            f'fill="#E0F2FE">{esc(label)}</text></g>'
        )

    body = defs_common(uid) + f"""
  <style>
    .flow {{ animation: dash 1.6s linear infinite; }}
    .pulse {{ animation: pulse 2.8s ease-out infinite; transform-box: fill-box; transform-origin: center; }}
    .dot {{ animation: blink 1.8s ease-in-out infinite; }}
    @keyframes dash  {{ to {{ stroke-dashoffset: -40; }} }}
    @keyframes pulse {{ 0% {{ transform: scale(.7); opacity: .9; }} 100% {{ transform: scale(1.9); opacity: 0; }} }}
    @keyframes blink {{ 50% {{ opacity: .35; }} }}
  </style>""" + backdrop(uid, w, h, [(130, 40, 120, "#4F46E5"), (560, 300, 140, "#0891B2"),
                                    (930, 30, 110, "#C026D3"), (330, 170, 90, "#2563EB")]) + f"""
  {glass(uid, 24, 24, w - 48, h - 48, rx=22)}
  <g class="rise" style="animation-delay:.1s">
    <circle class="dot" cx="64" cy="66" r="5" fill="#4ADE80"/>
    <text x="78" y="71" font-family="{FONT}" font-size="14" fill="#BBF7D0">Open to Backend · Integration · Cloud roles</text>
  </g>
  <text class="rise" style="animation-delay:.25s" x="56" y="128" font-family="{FONT}" font-size="50" font-weight="800"
        fill="url(#{uid}-text)" letter-spacing="-.5">Sunil Kumar</text>
  <text class="rise" style="animation-delay:.45s" x="58" y="160" font-family="{FONT}" font-size="19" font-weight="600"
        fill="#F1F5F9">Backend · Integration · Data Engineer</text>
  <text class="rise" style="animation-delay:.6s" x="58" y="184" font-family="{FONT}" font-size="14"
        fill="#94A3B8">Reliable APIs, event-driven integrations and data pipelines that never lose a message</text>
  {''.join(chip_svg)}
  <g>{''.join(paths)}{''.join(node_svg)}</g>"""
    return svg(w, h, "Sunil Kumar, Backend, Integration and Data Engineer", body)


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


# ---------------------------------------------------------------- main

def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "hero.svg").write_text(hero(), encoding="utf-8", newline="\n")
    if "--hero-only" in sys.argv:
        return
    d = collect()
    (ASSETS / "stats.svg").write_text(stats(d), encoding="utf-8", newline="\n")
    (ASSETS / "languages.svg").write_text(languages(d), encoding="utf-8", newline="\n")
    print(f"repos={d['repos']} commits={d['commits']} commits_year={d['commits_year']} "
          f"languages={len(d['languages'])}")


if __name__ == "__main__":
    main()
