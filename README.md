# OpenChemIndex · 开源化学工具全景图谱

> Exhaustive, weekly-updated directory of open-source chemistry, cheminformatics, quantum chemistry, spectroscopy, materials, electrochemistry, chemical engineering, and lab-automation repositories on GitHub.

🌐 **Live Atlas**: [https://felixjiashengfu.github.io/open-chem-index/](https://felixjiashengfu.github.io/open-chem-index/)

---

## Why OpenChemIndex?

Most GitHub topic searches miss specialized scientific tools that lack `chemistry` topic tags or have fewer stars — for example [`nmrtist/plotium`](https://github.com/nmrtist/plotium) (Rust desktop app for NMR, MS, XRD & electrophysiology figure preparation) or [`rohankishore/Plotium`](https://github.com/rohankishore/Plotium) (chemical periodic trends plotter).

OpenChemIndex solves this with a **7-Channel Discovery Engine** and a **14-Domain Disambiguating Taxonomy**:

1. **Curated Seeds (`data/seeds.json`)** — Landmark & niche tools guaranteed across all 14 domains.
2. **Awesome Lists** — Automatically parses 30+ curated chemistry, cheminformatics, quantum chemistry, spectroscopy, materials, and AI4Science lists.
3. **130+ Chemistry Organizations & Research Groups** — Direct org/lab repository indexing + automatic discovery of prolific chemistry owners.
4. **Scientific & Package Registries** — JOSS (Journal of Open Source Software), `crates.io` (Rust), and `npm` (JavaScript/TypeScript).
5. **160+ Sharded GitHub Topics** — Automatic star-range & year-range sharding to bypass GitHub's 1,000-result search cap.
6. **Deep README Precision Scan** — 55+ domain-specific README queries (`DOSY NMR`, `Bruker`, `JCAMP-DX`, `mzML`, `Rietveld`, `cyclic voltammetry`, `Peng-Robinson`, `CDXML`, etc.) catching zero-topic repositories.
7. **Batched GraphQL Hydration & Weekly Diffing** — Tracks weekly star velocity (`stars_delta`), new releases, and newly emerging repositories.

## Automated Weekly Updates

Every **Monday at 03:00 UTC**, `.github/workflows/weekly-sync.yml` runs automatically on GitHub Actions:
- Executes `python scripts/crawl_github_chem.py --mode weekly`
- Runs `python scripts/verify_catalog.py` quality gate
- Commits updated `public/data/` & `data/state/`
- Rebuilds and deploys to GitHub Pages

## Local Development

```bash
# 1. Run taxonomy unit tests
python -m unittest discover -s scripts/tests -v

# 2. Run full or weekly crawl (requires GITHUB_TOKEN or `gh auth login`)
python scripts/crawl_github_chem.py --mode full
python scripts/verify_catalog.py

# 3. Start frontend dev server
npm install
npm run dev
```

## Contributing

Missing a chemistry library or lab tool? [Submit a repository](https://github.com/FelixJiashengFu/open-chem-index/issues/new?template=submit-repo.yml) via our GitHub Issue template.
