# Roadmap: Sunil994923

My GitHub profile page. A script draws the cards on it.

## Steps

1. **Start here: [README.md](README.md)**: what visitors see
2. **[scripts/build_cards.py](scripts/build_cards.py)**: builds every card in a light and a dark version (standard library only)
3. **[assets](assets/)**: the generated images
4. **[.github/workflows/refresh-cards.yml](.github/workflows/refresh-cards.yml)**: rebuilds the cards every Monday

## Rebuild locally

```bash
python scripts/build_cards.py --static-only        # no API calls; uses scripts/stats-cache.json
GH_TOKEN=<token> python scripts/build_cards.py     # also refreshes "GitHub at a glance"
```

Set `PROFILE_EMAIL` to draw the email tile and fill the contact block in the README. For the weekly
workflow, add it as a repository variable (Settings → Secrets and variables → Actions → Variables).
