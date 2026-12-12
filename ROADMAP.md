# Learning Roadmap: Sunil994923 (GitHub profile)

This repository is the **GitHub profile page**: GitHub shows its `README.md` at the top of the profile. It isn't an application, but it has one small, interesting piece of engineering: **a Python script that draws every card on the profile as an SVG image, in a light and a dark version, and rewrites part of the README.**

Estimated time: 2–3 days at 1 hour a day.

---

## 0. The big picture

```
Sunil994923/
├── README.md               ← what GitHub displays. Mostly <picture> tags pointing at SVG files
├── assets/
│   ├── hero.svg, linkedin.svg        ← theme-neutral (same in light and dark mode)
│   ├── light/*.svg                   ← cards for visitors using GitHub's light theme
│   └── dark/*.svg                    ← the same cards for dark theme
└── scripts/
    ├── build_cards.py      ← GENERATES all the SVGs (standard library only, no pip install)
    ├── icons.json          ← brand icon shapes (simple-icons, CC0 licence)
    └── stats-cache.json    ← last fetched GitHub totals, for offline rebuilds
```

### How it works, end to end

```mermaid
flowchart TB
    API[["GitHub GraphQL API"]] -->|"GH_TOKEN"| COL["collect() + graphql()<br/>totals: repos · commits · languages"]
    COL --> CACHE[("scripts/stats-cache.json")]
    CACHE -->|"--static-only (offline)"| MAIN
    COL --> MAIN
    DATA["Data in build_cards.py<br/>THEMES · PROJECTS · OPTIONS<br/>+ scripts/icons.json"] --> MAIN
    MAIN["main(): for each theme (light, dark)<br/>hero · email_tile · proof · project_row · goal_card<br/>tech · exploring · glance · certs · cta"] --> WR["write()"]
    WR --> SVG[("assets/hero.svg · linkedin.svg<br/>assets/light/*.svg · assets/dark/*.svg")]
    MAIN --> UR["update_readme()<br/>rewrites projects:start … projects:end"]
    UR --> RD["README.md<br/>picture + source prefers-color-scheme"]
    SVG --> RD
    RD --> V([Visitor's browser picks<br/>light or dark SVG])
```

> **Viewing the diagrams:** the `mermaid` blocks render as pictures on GitHub. In VS Code, install the *Markdown Preview Mermaid Support* extension, then open the preview with `Ctrl+Shift+V`.


**Key idea:** GitHub doesn't allow JavaScript or custom CSS in READMEs. So animations and theming are done **inside SVG images** (SVG can contain CSS animations), and `<picture>` with `prefers-color-scheme` swaps light/dark. The featured projects use `<details>` tags so they expand on click (Codebase / Architecture / Main goal).

---

## Stage 1: Read the output first (1 hour)

**Open these files, in this order:**
1. `README.md`: find the `<picture>` pattern, the `<!-- projects:start -->` marker and the `<details>` blocks.
2. `assets/hero.svg`: open it in VS Code as **text**. Find the `<style>` block and the `@keyframes` animation.
3. `assets/light/proof.svg` vs `assets/dark/proof.svg`: same layout, different colours.

**Milestone:**
- [ ] I can explain how the profile follows the visitor's light/dark theme without JavaScript.

## Stage 2: Read the generator (1 day)

**Open `scripts/build_cards.py` and read in this order:**
1. The docstring at the top: lists every generated file and both run modes.
2. `main()` (near the bottom): the whole build in 20 lines.
3. The data the cards are drawn from: `EXCLUDED_LANGUAGES` and `THEMES` (colour palettes) near the top; `PROJECTS` (featured projects and their goal text) and `OPTIONS` further down, just above the project-card functions.
4. Small helpers: `esc()` (escape text for XML), `svg()` (wraps content in an `<svg>` root), `card()`, `heading()`, `icon_box()`, `glyph()` (draws an icon from `icons.json`).
5. One card end to end: `proof()`, then `glance()` and `languages()` (how the language percentages are computed).
6. `collect()` + `graphql()`: one GraphQL query fetches repo count, commit totals and languages.
7. `projects_markdown()` + `update_readme()`: how the README block is regenerated.

## Stage 3: Hands-on (1 day)

```powershell
cd Sunil994923
python scripts/build_cards.py --static-only          # offline: uses stats-cache.json
git status                                            # see which SVGs changed
```
- Change one colour in the dark theme, rebuild, open the SVG in a browser.
- Edit one project's goal text in `PROJECTS`, rebuild, and check both the goal SVGs and the README block.
- With a token: `$env:GH_TOKEN="<token>"; python scripts/build_cards.py` refreshes the live totals. Never commit the token.

**Milestone:**
- [ ] I can rebuild the profile and explain the pipeline: data → SVG functions → files → README.
- [ ] I can say why only **totals** are published from private repositories (no private names or details leak).

## Interview angle

"My profile is generated: a dependency-free Python script pulls stats from the GitHub GraphQL API, renders themed, animated SVG cards, and rewrites part of the README. It works around GitHub's no-JavaScript limit with SVG CSS animations and `prefers-color-scheme`."
