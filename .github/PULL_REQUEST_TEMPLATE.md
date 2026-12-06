## Summary

Describe the catalog entries, crawler improvements, UI enhancements, or documentation updates included in this PR.

## Checklist

- [ ] `python3 -m unittest discover -s scripts/tests -v` passes
- [ ] `python3 scripts/verify_catalog.py` passes
- [ ] `python3 scripts/verify_methodology.py` passes
- [ ] `python3 scripts/gen_visuals.py` produces deterministic valid SVGs
- [ ] `node scripts/check_math.mjs README.md README.zh-CN.md docs/METHODOLOGY_AND_ARCHITECTURE.md docs/METHODOLOGY_AND_ARCHITECTURE.zh-CN.md` passes
- [ ] `npm run build` and `node scripts/verify_frontend.mjs` pass
